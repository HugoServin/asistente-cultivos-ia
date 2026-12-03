"""Integra modelos congelados con el asistente original, sin reentrenarlos."""
import json,uuid,hashlib,shutil,re
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from asistente import Asistente
from asistente_base import normalizar

COMANDOS={'saludar':'hola','ayuda':'ayuda','consultar_cultivos':'cultivos',
 'iniciar_registro':'nuevo','buscar_evaluacion':'buscar','consultar_pendientes':'pendientes',
 'resumen':'resumen','corregir_identificacion':'corregir datos','corregir_medicion':'corregir medicion',
 'fecha_analisis':'fecha analisis','recuperar_captura':'recuperar captura','exportar':'descargar excel',
 'guardar':'guardar datos','cancelar':'cancelar','salir':'salir','analizar_imagen':'analizar imagen'}

class ClasificadorVisual:
    def __init__(self,ruta='resnet50_cultivos.keras',config='config_modelo.json'):
        import tensorflow as tf
        self.config=json.loads(Path(config).read_text())
        self.huella=hashlib.sha256(Path(ruta).read_bytes()).hexdigest()
        if self.huella!=self.config['modelo_sha256']:raise ValueError('El modelo no coincide con su configuración.')
        self.modelo=tf.keras.models.load_model(ruta,compile=False)
        if self.modelo.output_shape[-1]!=len(self.config['clases']):raise ValueError('Clases incompatibles.')
    def predecir(self,ruta):
        import tensorflow as tf
        im=tf.io.decode_image(tf.io.read_file(str(ruta)),channels=3,expand_animations=False)
        x=tf.image.resize(tf.cast(im,tf.float32),[224,224])[None,...]
        x=tf.keras.applications.resnet50.preprocess_input(x)
        p=self.modelo(x,training=False).numpy()[0];i=int(np.argmax(p))
        return dict(clase=self.config['clases'][i],categoria=self.config['nombres'][i],
                    puntuacion_softmax=float(p[i]),probabilidades={n:float(v) for n,v in zip(self.config['nombres'],p)},modelo_sha256=self.huella)

class AsistenteMultimodal:
    VERSION_DIALOGO='registro-persistente-4'
    def __init__(self,modelo_texto,visual,carpeta='datos_integrados',reloj=None):
        self.base=Asistente(carpeta,reloj=reloj)
        self.texto=modelo_texto;self.visual=visual
        self.carpeta=Path(carpeta);self.ruta_visual=self.carpeta/'registros_visuales.json'
        self.registros_visuales=json.loads(self.ruta_visual.read_text()) if self.ruta_visual.exists() else []
        self.muestra_id=None;self.pendiente=None;self.esperando_imagen=False;self.visual_pendiente=None
        self.eventos=[]
        self.flujo_imagen=False
        self.ultimo_excel=None  # Último archivo exportado, incluso después de nuevas preguntas
        self.ruta_ids=self.carpeta/'ids_cortos.json'
        self.ids_cortos=json.loads(self.ruta_ids.read_text()) if self.ruta_ids.exists() else {}
        self.actualizar_ids()
    def actualizar_ids(self):
        cambio=False
        for rid in self.base.registros:
            if rid not in self.ids_cortos:
                usados=set(self.ids_cortos.values());numero=1
                while f'M{numero:04d}' in usados:numero+=1
                self.ids_cortos[rid]=f'M{numero:04d}';cambio=True
        if cambio:
            tmp=self.ruta_ids.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.ids_cortos,indent=2));tmp.replace(self.ruta_ids)
    def mostrar_ids(self,texto):
        self.actualizar_ids()
        for rid,corto in self.ids_cortos.items():texto=texto.replace(rid,corto)
        return texto
    def evento(self,tipo,**datos):
        e=dict(fecha=self.base.ahora().isoformat(),tipo=tipo,**datos);self.eventos.append(e)
        with (self.carpeta/'conversacion.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(e,ensure_ascii=False)+'\n')
    def seleccionar_muestra(self,identificador):
        self.actualizar_ids()
        identificador=next((rid for rid,corto in self.ids_cortos.items() if corto==identificador.strip().upper()),identificador.strip())
        if self.base.borrador:return 'Guarda o cancela la captura abierta antes de seleccionar una muestra visual.'
        if self.esperando_imagen or self.visual_pendiente:return 'Resuelve primero el análisis visual pendiente.'
        r=self.base.registros.get(identificador)
        if not r:return 'Identificador no encontrado. Escribe muestras.'
        if r['tipo']!='vegetal' or normalizar(r['especie']) not in {'jitomate','tomate','solanum lycopersicum'}:
            return 'El modelo visual solo admite registros de jitomate/tomate. No se cambió la selección.'
        self.muestra_id=identificador
        mensaje=f"Muestra visual seleccionada: {r['muestreo']} | unidad {r['unidad']} | ID {self.ids_cortos[identificador]}."
        if self.flujo_imagen:
            self.flujo_imagen=False
            mensaje+='\n'+self.ejecutar('analizar imagen')
        return mensaje
    def ejecutar(self,comando):
        if comando=='analizar imagen':
            if self.base.borrador:
                r=self.base.borrador
                if self.base.estado in {'menu','otro_parametro'} and r.get('tipo')=='vegetal' and normalizar(r.get('especie','')) in {'jitomate','tomate','solanum lycopersicum'}:
                    self.flujo_imagen=True
                    self.base.responder('guardar datos')
                    return self.revisar_identificacion()
                return 'Completa la identificación de una muestra vegetal de jitomate antes de analizar la imagen.'
            if self.muestra_id not in self.base.registros:return 'Selecciona una muestra guardada: escribe muestras y luego muestra ID.'
            self.esperando_imagen=True
            return 'Carga una fotografía de una hoja de jitomate con subir. La predicción todavía no se asociará al registro.'
        if comando=='descargar excel':
            if not self.base.registros and not self.registros_visuales:
                return 'Todavía no hay registros guardados.'
            from almacenamiento import excel_integral
            ruta=self.carpeta/'cultivos_integral.xlsx'
            ruta.write_bytes(excel_integral(self).getvalue())
            self.base.excel_reciente=ruta
            return 'Excel integral preparado: Microalgal, Vegetal y Análisis visual. Descárgalo en Mis registros.'
        if comando=='ayuda':
            return ('Opciones: nuevo, buscar, pendientes, cultivos, resumen, corregir datos, corregir medicion, '
              'fecha analisis, guardar datos, cancelar, recuperar captura, descargar excel y salir. '
              'Visual: muestras, muestra ID, analizar imagen y subir. Las solicitudes libres se confirman antes de ejecutarse. '
              'Durante la captura responde al campo solicitado; usa los comandos exactos para controlar el flujo.')
        return self.base.responder(comando)
    def responder(self,texto):
        self.evento('entrada_texto',texto=texto,estado_base=self.base.estado)
        anterior=self.base.estado
        respuesta=self._responder(texto.strip())
        if anterior=='fecha' and self.base.estado=='tipo':
            if self.flujo_imagen:
                self.base.responder('vegetal')
                respuesta='¿Cuál es la especie?'
            else:
                respuesta='¿Qué deseas registrar? Escribe microalgal, vegetal o analizar imagen.'
        if anterior=='tipo' and self.base.estado=='especie':
            respuesta=('Ruta: analizar imagen.\n' if self.flujo_imagen else '')+'¿Cuál es la especie?'
        if self.flujo_imagen and anterior=='responsable' and self.base.estado=='menu':
            self.base.responder('guardar datos')
            respuesta=self.revisar_identificacion()
        if anterior=='confirmar_guardado' and self.base.estado=='inicio' and self.base.borrador is None:
            self.actualizar_ids()
            rid=getattr(self.base,'ultimo_registro_id',None)
            if rid in self.ids_cortos:
                if self.flujo_imagen:
                    self.muestra_id=rid;self.flujo_imagen=False;self.esperando_imagen=True
                    respuesta=('Datos guardados. ID: '+self.ids_cortos[rid]+'.\n'
                        'Escribe subir en el recuadro «Tú:» y presiona Enter para cargar la imagen y analizarla.\n'
                        'Para seleccionar esta muestra en otra ocasión, copia y pega: muestra '+self.ids_cortos[rid])
                else:
                    respuesta=('Registro guardado correctamente. ID de la muestra: '+self.ids_cortos[rid]+'.\n\n'
                        'Puedes registrar otra muestra (nuevo), consultar registros (muestras), '
                        'descargar excel o regresar al menú principal (menu principal).')
                    self.muestra_id=None;self.esperando_imagen=False
        respuesta=self.mostrar_ids(respuesta)
        self.evento('respuesta',texto=respuesta)
        return respuesta
    def revisar_identificacion(self):
        r=self.base.borrador
        campos=[('Fecha de muestreo','fecha_muestreo'),('Especie','especie'),
                ('Unidad experimental','unidad'),('Ciclo','ciclo'),('Tratamiento','tratamiento'),
                ('Muestra','muestreo'),('Responsable','responsable')]
        return ('Revisa si los datos son correctos:\n'+
                '\n'.join(f'{nombre}: {r.get(clave, "")}' for nombre,clave in campos)+
                '\n\nEscribe guardar para guardar los datos y proceder a subir la imagen, '
                'o corregir para regresar a la captura de datos.')
    def _responder(self,texto):
        n=normalizar(texto)
        if self.flujo_imagen and self.base.estado=='confirmar_guardado':
            if n in {'guardar','guardar datos','si'}:
                return self.base.responder('sí')
            if n in {'corregir','corregir datos','no'}:
                self.base.estado='fecha';self.base.checkpoint()
                return 'Vamos a capturar nuevamente los datos. Fecha de muestreo: escribe hoy o DD/MM/AAAA.'
            if n not in {'cancelar','salir'}:return self.revisar_identificacion()
        if self.base.estado=='tipo' and n=='analizar imagen':
            self.flujo_imagen=True
            self.base.responder('vegetal')
            return '¿Cuál es la especie?'
        if self.flujo_imagen and self.base.estado=='especie' and n not in {'jitomate','tomate','solanum lycopersicum','cancelar','salir','ayuda','resumen'}:
            return 'Para analizar imágenes, ingresa jitomate, tomate o Solanum lycopersicum. Para registrar otra especie, cancela y elige vegetal.'
        if self.base.estado=='confirmar_cancelacion' and n=='si':self.flujo_imagen=False
        if self.visual_pendiente is not None:
            if n in {'no','cancelar'}:
                Path(self.visual_pendiente['ruta_temporal']).unlink(missing_ok=True)
                self.visual_pendiente=None
                return 'Predicción descartada; no se asoció a la muestra.'
            if n not in {'si'}:return '¿Asociar esta predicción a la muestra seleccionada? Responde sí o no.'
            v=dict(self.visual_pendiente);temporal=Path(v.pop('ruta_temporal'))
            destino=self.carpeta/'imagenes'/f"{v['id']}.png";destino.parent.mkdir(exist_ok=True)
            shutil.copy2(temporal,destino);v['archivo_imagen']=str(destino.relative_to(self.carpeta))
            nueva=self.registros_visuales+[v]
            tmp=self.ruta_visual.with_suffix('.tmp');tmp.write_text(json.dumps(nueva,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(self.ruta_visual)
            self.registros_visuales=nueva;self.visual_pendiente=None;temporal.unlink(missing_ok=True)
            self.exportar_visual();self.evento('asociacion_confirmada',registro_visual_id=v['id'],muestra_id=v['muestra_id'])
            return 'Predicción asociada a la muestra y guardada con identificación del modelo. Es una predicción, no un diagnóstico confirmado.'
        if self.esperando_imagen:
            if n=='cancelar':self.esperando_imagen=False;return 'Carga de imagen cancelada.'
            return 'Escribe subir para elegir la fotografía o cancelar para regresar.'
        if self.pendiente is not None:
            if n in {'no','cancelar'}:self.pendiente=None;return 'Solicitud descartada; no se ejecutó ninguna acción.'
            if n!='si':return 'Responde sí para ejecutar la solicitud interpretada o no para descartarla.'
            comando=self.pendiente;self.pendiente=None
            return self.ejecutar(comando)
        if n in {'menu principal','menú principal','inicio'}:
            if self.base.borrador:
                return 'Guarda o cancela la captura abierta antes de volver al menú principal.'
            self.base.estado='inicio';self.base.cerrado=False;self.muestra_id=None
            return 'Menú principal: microalgal, vegetal o analizar imagen. Para registrar datos escribe nuevo.'
        if n=='muestras':
            self.actualizar_ids()
            if not self.base.registros:return 'Todavía no hay muestras guardadas. Escribe nuevo para comenzar.'
            return '\n'.join(f"{self.ids_cortos[k]} | {r['tipo']} | {r['especie']} | {r['unidad']} | muestra {r['muestreo']}" for k,r in self.base.registros.items())
        if n.startswith('muestra '):return self.seleccionar_muestra(texto.split(maxsplit=1)[1])
        if n=='ayuda':return self.ejecutar('ayuda')
        if n in set(COMANDOS.values()):return self.ejecutar(n)
        # Fechas, números, unidades, especies y confirmaciones conservan el motor original.
        if self.base.estado not in {'inicio','menu'}:return self.base.responder(texto)
        if self.base.estado=='menu':
            variables={normalizar(v) for v in self.base.borrador['mediciones']}
            if n in variables:return self.base.responder(texto)
        if not n or self.texto.named_steps['vector'].transform([texto]).nnz==0:
            return 'No identifiqué la solicitud. Escribe ayuda o un comando exacto.'
        if re.search(r'\b(no|nunca|tampoco)\b',n):
            return 'La solicitud contiene una negación. Para evitar una acción equivocada, usa ayuda o un comando explícito.'
        etiqueta=str(self.texto.predict([texto])[0]);self.evento('intencion_modelo',intencion=etiqueta)
        if etiqueta not in COMANDOS:return 'Intención no admitida; escribe ayuda.'
        self.pendiente=COMANDOS[etiqueta]
        return f'Interpreté: {etiqueta}. ¿Quieres ejecutar «{self.pendiente}»? Sí/no.'
    def recibir_imagen(self,ruta):
        if not self.esperando_imagen:raise ValueError('Solicita analizar imagen y selecciona una muestra primero.')
        r=self.base.registros.get(self.muestra_id)
        if not r:raise ValueError('La muestra seleccionada no está disponible.')
        # Validar y conservar copia normalizada para la predicción y la asociación.
        tmp=self.carpeta/'imagen_pendiente.png'
        with Image.open(ruta) as im:
            im.load();im.convert('RGB').save(tmp)
        pred=self.visual.predecir(tmp)
        v=dict(id=str(uuid.uuid4()),muestra_id=self.muestra_id,especie=r['especie'],
          unidad_experimental=r['unidad'],ciclo=r['ciclo'],muestra=r['muestreo'],tratamiento=r['tratamiento'],
          fecha_muestreo=r['fecha_muestreo'],fecha_clasificacion=self.base.ahora().isoformat(),
          origen='prediccion_modelo_no_diagnostico',imagen_sha256=hashlib.sha256(tmp.read_bytes()).hexdigest(),
          ruta_temporal=str(tmp),**pred)
        self.visual_pendiente=v;self.esperando_imagen=False
        self.evento('clasificacion_imagen',**{k:v[k] for k in ['categoria','puntuacion_softmax','muestra_id','modelo_sha256']})
        respuesta=(f"Categoría predicha: {pred['categoria']}. Puntuación softmax: {pred['puntuacion_softmax']:.1%} "
          f"(no es certeza diagnóstica). Muestra: {r['muestreo']}, unidad {r['unidad']}. "
          'El modelo solo distingue tres categorías de hojas de jitomate. ¿Asociar esta predicción? Sí/no.')
        self.evento('respuesta_visual',texto=respuesta)
        return respuesta
    def exportar_visual(self):
        filas=[]
        for v in self.registros_visuales:
            fila=dict(v);fila['probabilidades']=json.dumps(fila['probabilidades'],ensure_ascii=False);filas.append(fila)
        df=pd.DataFrame(filas)
        df.to_csv(self.carpeta/'clasificaciones_visuales.csv',index=False,encoding='utf-8-sig')
        df.to_excel(self.carpeta/'clasificaciones_visuales.xlsx',index=False)
    def conversar_colab(self):
        from google.colab import files
        print(self.ejecutar('ayuda'));self.base.cerrado=False
        while not self.base.cerrado:
            texto=input('Tú: ')
            if normalizar(texto)=='subir' and self.esperando_imagen:
                subidos=files.upload()
                if len(subidos)!=1:print('Selecciona exactamente una imagen. Vuelve a escribir subir.');continue
                try:respuesta=self.recibir_imagen(next(iter(subidos)))
                except Exception as e:respuesta=f'No se pudo analizar la imagen: {e}. Intenta subir otra imagen o cancela.'
            else:respuesta=self.responder(texto)
            print('Asistente:',respuesta)
            # No llamar a files.download() dentro del bucle con input():
            # Colab puede quedar detenido mientras el chatbot espera otra entrada.
            if self.base.excel_reciente is not None:
                ruta_excel=Path(self.base.excel_reciente)
                if ruta_excel.is_file():
                    self.ultimo_excel=ruta_excel
                    print('Excel guardado correctamente en:', ruta_excel)
                    print('Para descargarlo: escribe salir y ejecuta la celda «Descargar Excel» de abajo;')
                    print('también puedes usar el panel Archivos de Google Colab.')
                else:
                    print('No se encontró el Excel generado:', ruta_excel)
                self.base.excel_reciente=None
