"""Smoke test de Streamlit contra API real en memoria; visión simulada."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import joblib
import requests
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from api import create_app,ROOT

class Visual:
    def predecir(self,path): raise AssertionError('No se usa visión en este smoke test')

def test_interfaz_inicia_y_captura(tmp_path,monkeypatch):
    monkeypatch.setenv('API_KEY','prueba')
    c=create_app(joblib.load(ROOT/'models/modelo_intenciones_v2.joblib'),Visual(),tmp_path,'prueba').test_client()
    def request(method,url,headers=None,timeout=None,**kw):
        from urllib.parse import urlparse
        response=c.open(urlparse(url).path,method=method,headers=headers,json=kw.get('json'))
        r=requests.Response();r.status_code=response.status_code;r._content=response.data
        r.headers.update(response.headers);return r
    with patch('requests.request',side_effect=request):
        at=AppTest.from_file(str(ROOT/'app.py')).run(timeout=20)
        assert not at.exception
        at.chat_input[0].set_value('nuevo').run()
        assert not at.exception
        assert at.session_state['status']['captura']=='fecha'

def test_interfaz_recupera_registros_en_otra_sesion(tmp_path,monkeypatch):
    monkeypatch.setenv('API_KEY','prueba')
    c=create_app(joblib.load(ROOT/'models/modelo_intenciones_v2.joblib'),Visual(),tmp_path,'prueba').test_client()
    def request(method,url,headers=None,timeout=None,**kw):
        from urllib.parse import urlparse
        response=c.open(urlparse(url).path,method=method,headers=headers,json=kw.get('json'))
        r=requests.Response();r.status_code=response.status_code;r._content=response.data
        r.headers.update(response.headers);return r
    with patch('requests.request',side_effect=request):
        primero=AppTest.from_file(str(ROOT/'app.py')).run(timeout=20)
        sid=primero.session_state['sid']
        segundo=AppTest.from_file(str(ROOT/'app.py')).run(timeout=20)
        assert segundo.session_state['sid']!=sid
        segundo.text_input[0].set_value(sid)
        next(b for b in segundo.button if b.label=='Recuperar mis registros').click().run()
        assert not segundo.exception
        assert segundo.session_state['sid']==sid
        assert 'Registros recuperados' in segundo.session_state['messages'][-1][1]
