"""Interfaz Streamlit. Toda inferencia y modificación pasa por Flask."""
import os
import requests
import streamlit as st

st.set_page_config(page_title='Asistente de cultivos', page_icon='🌱', layout='wide')
st.title('Asistente de cultivos')
st.caption('Seguimiento experimental · Datos, conversación e imágenes')

def config(name, default=''):
    try: return st.secrets.get(name, os.environ.get(name,default))
    except FileNotFoundError: return os.environ.get(name,default)

url=config('API_URL','http://127.0.0.1:5000').rstrip('/')
key=config('API_KEY')
if not key:
    st.error('Falta configurar la conexión con el servidor.'); st.stop()

def call(method,path,**kwargs):
    headers={'Authorization':'Bearer '+key}
    if 'sid' in st.session_state: headers['X-Session-ID']=st.session_state.sid
    try:
        r=requests.request(method,url+path,headers=headers,timeout=(5,90),**kwargs)
        if not r.ok:
            try: message=r.json().get('error','No se pudo completar la operación.')
            except ValueError: message='El servicio no devolvió una respuesta válida.'
            st.error(message)
            if r.status_code==410:
                st.warning('La sesión terminó. Puedes iniciar otra con el botón de la barra lateral.')
            return None
        return r
    except requests.Timeout:
        st.error('La respuesta está tardando demasiado. Consulta el estado antes de repetir una operación de guardado.')
    except requests.RequestException:
        st.error('No hay conexión con el servicio. Intenta de nuevo cuando esté disponible.')
    return None

def accept(data,user=None):
    if user: st.session_state.messages.append(('user',user))
    respuesta=data['respuesta'].replace(
        'Escribe subir en el recuadro «Tú:» y presiona Enter para cargar la imagen y analizarla.',
        'Selecciona la fotografía en el control de carga y pulsa «Analizar imagen».')
    respuesta=respuesta.replace('recuadro «Tú:»','campo «Escribe tu respuesta o solicitud»')
    st.session_state.messages.append(('assistant',respuesta))
    st.session_state.status=data['estado']
    st.session_state.prediction=data.get('prediccion')
    st.session_state.pop('backup',None)

with st.sidebar:
    st.header('Tu sesión')
    st.caption('Esta demostración usa datos de prueba. Descarga tu respaldo antes de cerrar la sesión.')
    if st.button('Iniciar nueva sesión'):
        for k in ['sid','messages','status','prediction','backup']: st.session_state.pop(k,None)
        st.rerun()
    st.info('El análisis visual distingue hoja sana, tizón temprano y tizón tardío de jitomate. No confirma diagnósticos ni evalúa bioestimulantes.')

if 'sid' not in st.session_state:
    r=call('POST','/sessions')
    if r is None: st.stop()
    data=r.json();st.session_state.sid=data['session_id'];st.session_state.messages=[]
    accept(data)

chat,records,about=st.tabs(['Conversación y análisis','Mis registros','Cómo funciona'])
with chat:
    st.write('Registra una muestra o consulta información mediante el chat. Para imágenes: **nuevo → fecha → analizar imagen**.')
    c1,c2,c3=st.columns(3)
    for col,label,command in [(c1,'Nuevo registro','nuevo'),(c2,'Ver muestras','muestras'),(c3,'Ayuda','ayuda')]:
        if col.button(label):
            r=call('POST','/chat',json={'texto':command})
            if r is not None: accept(r.json(),command);st.rerun()
    for role,text in st.session_state.messages:
        with st.chat_message(role): st.write(text)
    status=st.session_state.status
    if status.get('esperando_imagen'):
        st.info('Muestra guardada. Selecciona la fotografía para analizarla.')
        with st.form('upload',clear_on_submit=True):
            upload=st.file_uploader('Hoja de jitomate',type=['jpg','jpeg','png','webp'])
            submit=st.form_submit_button('Analizar imagen')
        if submit:
            if upload is None: st.warning('Selecciona una imagen primero.')
            else:
                with st.spinner('Analizando imagen…'):
                    r=call('POST','/images',files={'imagen':(upload.name,upload.getvalue(),upload.type)})
                if r is not None: accept(r.json(),'Imagen enviada');st.rerun()
    if st.session_state.get('prediction'):
        pred=st.session_state.prediction
        st.write('**Categoría propuesta:**',pred['categoria'])
        st.bar_chart(pred['probabilidades'])
        st.caption('Las puntuaciones softmax no equivalen a certeza diagnóstica. Confirma o descarta la asociación en el chat.')
    if text:=st.chat_input('Escribe tu respuesta o solicitud'):
        r=call('POST','/chat',json={'texto':text})
        if r is not None: accept(r.json(),text);st.rerun()
    if st.button('Actualizar estado del servidor'):
        r=call('GET','/state')
        if r is not None:
            data=r.json();st.session_state.status=data['estado'];st.session_state.prediction=data.get('prediccion');st.rerun()
    st.caption('Estado de captura: '+st.session_state.status['captura'])
with records:
    if st.button('Consultar mis registros'):
        r=call('GET','/records')
        if r is not None:
            data=r.json()
            muestras=data['muestras']
            st.write('Muestras')
            st.dataframe([{campo:r.get(campo,'') for campo in
                ['id_corto','especie','unidad','ciclo','tratamiento','muestreo','fecha_muestreo','responsable']}
                for r in muestras],column_config={'id_corto':'ID','unidad':'Unidad','muestreo':'Muestra'})
            ids={r['id']:r['id_corto'] for r in muestras}
            st.write('Clasificaciones confirmadas')
            st.dataframe([{'ID':ids.get(r['muestra_id'],''),**{campo:r.get(campo,'') for campo in
                ['muestra','categoria','puntuacion_softmax','fecha_clasificacion']}}
                for r in data['clasificaciones']])
    if st.button('Preparar respaldo'):
        r=call('GET','/export')
        if r is not None: st.session_state.backup=r.content
    if 'backup' in st.session_state:
        st.download_button('Descargar respaldo ZIP',st.session_state.backup,'respaldo_cultivos.zip','application/zip')
with about:
    st.markdown('''El **chatbot** reconoce intenciones mediante TF-IDF y SVM. El **agente reactivo con estado** coordina la captura y las confirmaciones. **ResNet50** propone una de tres categorías visuales.

Las solicitudes libres requieren confirmación. Los comandos exactos y los campos de captura siguen las reglas del diálogo. Los resultados visuales se vinculan con una muestra solo cuando lo confirmas.

La API Flask procesa las operaciones y mantiene separados los registros de cada sesión. Esta versión de demostración requiere un servidor activo; las sesiones en curso no se recuperan automáticamente tras reiniciarlo.''')
