"""Datos sintéticos aislados: reinicio, recuperación, duplicados y Excel completo."""
import io
import json
from concurrent.futures import ThreadPoolExecutor
from openpyxl import load_workbook
from test_api import VisualPrueba, headers, say, sample, png
import joblib
from api import create_app, ROOT, csid


def crear(tmp_path):
    return create_app(joblib.load(ROOT/'models/modelo_intenciones_v2.joblib'), VisualPrueba(), tmp_path, 'clave-prueba')


def capturar(c,h,tipo,unidad):
    especie='Arthrospira maxima' if tipo=='microalgal' else 'jitomate'
    for t in ['nuevo','01/12/2026',tipo,especie,unidad,'1','control','M-01','Prueba']:
        respuesta=say(c,h,t)
    assert respuesta['estado']['captura']=='menu'
    if tipo=='microalgal':
        # Conserva validaciones y protocolo del motor anterior.
        for t in ['proteína','resultado','mg/mL','2','1.2','1.4','extracto','01/12/2026']:
            respuesta=say(c,h,t)
    else:
        for t in ['altura','resultado','cm','2','10','12','01/12/2026']:
            respuesta=say(c,h,t)
    return respuesta


def guardar(c,h):
    say(c,h,'guardar datos')
    return say(c,h,'sí')


def test_cierre_de_ambos_registros_y_reinicio(tmp_path):
    c=crear(tmp_path).test_client(); h=headers(c)
    capturar(c,h,'microalgal','TEST-COLUMNA')
    mensaje=guardar(c,h)
    assert mensaje['estado']['captura']=='inicio', mensaje
    assert 'guardado correctamente' in mensaje['respuesta']
    assert 'M0001' in mensaje['respuesta']
    assert 'subir' not in mensaje['respuesta'] and 'imagen' not in mensaje['respuesta']
    assert not mensaje['estado']['esperando_imagen']
    capturar(c,h,'vegetal','TEST-MACETA'); mensaje=guardar(c,h)
    assert 'M0002' in mensaje['respuesta'] and not mensaje['estado']['esperando_imagen']
    antes=c.get('/records',headers=h).json
    micro=antes['muestras'][0]['mediciones']['proteína']
    assert micro['valores']==[1.2,1.4] and micro['unidad']=='mg/mL'
    assert antes['muestras'][1]['mediciones']['altura']['valores']==[10,12]
    respaldo=tmp_path/csid(h['X-Session-ID'])/'respaldo.json'
    bytes_antes=respaldo.read_bytes()
    nuevo=crear(tmp_path).test_client()  # pérdida total del registro en memoria
    assert nuevo.get('/records',headers=h).json==antes
    assert respaldo.read_bytes()==bytes_antes  # recuperación no modifica el archivo real
    recuperado=nuevo.post('/sessions/recover',headers={'Authorization':'Bearer clave-prueba'},json={'clave':h['X-Session-ID']})
    assert recuperado.status_code==200 and recuperado.json['session_id']==h['X-Session-ID']
    assert nuevo.get('/records',headers=headers(nuevo)).json['muestras']==[]
    assert nuevo.post('/sessions/recover',headers=h,json={'clave':'invalida'}).status_code==404


def test_excel_preserva_tres_hojas_y_todos_los_campos(tmp_path):
    c=crear(tmp_path).test_client();h=headers(c)
    capturar(c,h,'microalgal','TEST-COLUMNA');guardar(c,h)
    capturar(c,h,'vegetal','TEST-MACETA');guardar(c,h)
    say(c,h,'muestra M0002');say(c,h,'analizar imagen')
    c.post('/images',headers=h,data={'imagen':(png(),'prueba.png')});say(c,h,'sí')
    registros=c.get('/records',headers=h).json
    r=c.get('/export.xlsx',headers=h);assert r.status_code==200
    wb=load_workbook(io.BytesIO(r.data))
    assert wb.sheetnames==['Microalgal','Vegetal','Análisis visual']
    for nombre,registro in zip(wb.sheetnames,registros['muestras']):
        filas=list(wb[nombre].values);cols=filas[0];datos=[dict(zip(cols,fila)) for fila in filas[1:]]
        assert len({f['id'] for f in datos})==1
        assert {f['parametro'] for f in datos}==set(registro['mediciones'])
        for k,v in registro.items():
            if k=='mediciones':continue
            esperado=json.dumps(v,ensure_ascii=False,sort_keys=True) if isinstance(v,(dict,list)) else v
            assert datos[0][k]==(esperado if esperado!='' else None)
        for nombre_parametro,m in registro['mediciones'].items():
            fs=[f for f in datos if f['parametro']==nombre_parametro]
            assert [f['valor'] for f in fs if f['valor'] is not None]==m['valores']
            for k,v in m.items():
                if k=='valores':continue
                esperado=json.dumps(v,ensure_ascii=False,sort_keys=True) if isinstance(v,(dict,list)) else v
                assert fs[0]['medicion_'+k]==(esperado if esperado!='' else None)
    vis=list(wb['Análisis visual'].values)
    assert len(vis)==2
    assert dict(zip(vis[0],vis[1]))['modelo_sha256']=='simulado'
    import zipfile
    z=zipfile.ZipFile(io.BytesIO(c.get('/export',headers=h).data))
    assert 'cultivos_integral.xlsx' in z.namelist()
    assert not any('operaciones/' in n or 'sesion.json'==n for n in z.namelist())


def test_operacion_repetida_no_avanza_ni_duplica_tras_reinicio(tmp_path):
    app=crear(tmp_path);c=app.test_client();h=headers(c)
    capturar(c,h,'microalgal','TEST-COLUMNA');say(c,h,'guardar datos')
    hid=dict(h,**{'Idempotency-Key':'prueba-repeticion-0001'})
    r=c.post('/chat',headers=hid,json={'texto':'sí'})
    assert r.status_code==200
    assert c.post('/chat',headers=hid,json={'texto':'sí'}).json==r.json
    assert c.post('/chat',headers=hid,json={'texto':'nuevo'}).status_code==409
    reinicio=crear(tmp_path).test_client()
    assert reinicio.post('/chat',headers=hid,json={'texto':'sí'}).json==r.json
    assert len(reinicio.get('/records',headers=h).json['muestras'])==1
    # Dos reintentos simultáneos no crean dos registros.
    with ThreadPoolExecutor(2) as pool:
        resultados=list(pool.map(lambda _: app.test_client().post('/chat',headers=hid,json={'texto':'sí'}).status_code,range(2)))
    assert resultados==[200,200]


def test_registro_duplicado_no_sobrescribe(tmp_path):
    c=crear(tmp_path).test_client();h=headers(c)
    capturar(c,h,'microalgal','TEST-COLUMNA');guardar(c,h)
    original=c.get('/records',headers=h).json
    # Capturar igual identificación, sin tocar el registro anterior.
    for t in ['nuevo','01/12/2026','microalgal','Arthrospira maxima','TEST-COLUMNA','1','control','M-01','Prueba']:
        say(c,h,t)
    mensaje=guardar(c,h)
    assert 'Ya existe' in mensaje['respuesta']
    assert c.get('/records',headers=h).json==original
