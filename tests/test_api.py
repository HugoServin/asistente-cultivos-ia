import io, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import joblib,pytest
from PIL import Image
from api import create_app,ROOT

class VisualPrueba:
    """Doble de prueba: no evalúa exactitud de ResNet50."""
    def predecir(self,ruta):
        return {'clase':'Tomato___healthy','categoria':'Hoja sana','puntuacion_softmax':.8,
                'probabilidades':{'Hoja sana':.8,'Tizón temprano':.1,'Tizón tardío':.1},'modelo_sha256':'simulado'}

@pytest.fixture
def api(tmp_path):
    model=joblib.load(ROOT/'models/modelo_intenciones_v2.joblib')
    app=create_app(model,VisualPrueba(),tmp_path,'clave-prueba')
    return app.test_client()

def headers(api):
    h={'Authorization':'Bearer clave-prueba'}
    r=api.post('/sessions',headers=h);assert r.status_code==201
    return dict(h,**{'X-Session-ID':r.json['session_id']})

def say(api,h,text):
    r=api.post('/chat',headers=h,json={'texto':text});assert r.status_code==200,r.json
    return r.json

def sample(api,h):
    for text in ['nuevo','01/12/2026','analizar imagen','jitomate','maceta 1','1','control','M-01','Prueba']:
        last=say(api,h,text)
    assert 'Revisa si los datos' in last['respuesta']
    assert 'altura' not in last['respuesta']
    return say(api,h,'guardar')

def png():
    stream=io.BytesIO();Image.new('RGB',(40,40),'green').save(stream,format='PNG');stream.seek(0);return stream

def test_auth(api):
    assert api.get('/health').status_code==200
    assert api.post('/sessions').status_code==401
    assert api.get('/metrics').status_code==401

def test_unknown_session(api):
    assert api.get('/state',headers={'Authorization':'Bearer clave-prueba','X-Session-ID':'../../otro'}).status_code==410

@pytest.mark.parametrize('payload',[{}, {'texto':''},{'texto':15},{'texto':'x'*2001},[]])
def test_invalid_message(api,payload):
    assert api.post('/chat',headers=headers(api),json=payload).status_code==400

def test_image_requires_saved_sample(api):
    assert api.post('/images',headers=headers(api),data={'imagen':(png(),'a.png')}).status_code==409

def test_flow_and_isolation(api):
    a,b=headers(api),headers(api)
    saved=sample(api,a);assert saved['estado']['esperando_imagen']
    assert saved['estado']['muestra']=='M0001'
    assert api.get('/records',headers=b).json['muestras']==[]
    r=api.post('/images',headers=a,data={'imagen':(png(),'a.png')})
    assert r.status_code==200
    assert r.json['estado']['confirmacion_visual']
    assert api.get('/records',headers=a).json['clasificaciones']==[]
    say(api,a,'sí')
    assert len(api.get('/records',headers=a).json['clasificaciones'])==1
    assert api.get('/records',headers=b).json['clasificaciones']==[]
    export=api.get('/export',headers=a)
    assert export.status_code==200 and export.data[:2]==b'PK'

def test_reject_image(api):
    h=headers(api);sample(api,h)
    api.post('/images',headers=h,data={'imagen':(png(),'a.png')})
    say(api,h,'no')
    assert api.get('/records',headers=h).json['clasificaciones']==[]

def test_corrupt_image_and_recovery(api):
    h=headers(api);sample(api,h)
    r=api.post('/images',headers=h,data={'imagen':(io.BytesIO(b'no imagen'),'a.png')})
    assert r.status_code==422
    assert api.get('/state',headers=h).json['estado']['esperando_imagen']
    assert api.post('/images',headers=h,data={'imagen':(png(),'a.png')}).status_code==200

def test_missing_file(api):
    h=headers(api);sample(api,h)
    assert api.post('/images',headers=h).status_code==400

def test_empty_export(api):
    assert api.get('/export',headers=headers(api)).status_code==409

def test_oversize(api):
    h=headers(api);sample(api,h)
    r=api.post('/images',headers=h,data={'imagen':(io.BytesIO(b'0'*(11*1024*1024)),'x.png')})
    assert r.status_code==413

def test_free_text_confirmation(api):
    h=headers(api)
    r=say(api,h,'quiero empezar un registro de cultivo')
    assert r['estado']['confirmacion_intencion']
    say(api,h,'no')
    assert api.get('/state',headers=h).json['estado']['captura']=='inicio'

def test_image_review_correction(api):
    h=headers(api)
    for text in ['nuevo','01/12/2026','analizar imagen','jitomate','maceta 1','1','control','M-01','Prueba']:say(api,h,text)
    say(api,h,'corregir')
    for text in ['01/12/2026','jitomate','maceta corregida','2','control','M-02','Prueba']:last=say(api,h,text)
    assert 'maceta corregida' in last['respuesta'] and 'Revisa' in last['respuesta']
    assert 'altura' not in last['respuesta']
