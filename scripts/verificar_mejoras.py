"""Prueba pública con registros sintéticos en una sesión NUEVA y aislada.

API_URL y API_KEY por entorno. --fase antes crea datos; reiniciar Flask;
--fase despues recupera y verifica. Estado privado fuera del repositorio.
No lee ni modifica sesiones experimentales existentes.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import time
from datetime import datetime, timezone
import uuid
import requests
from openpyxl import load_workbook


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--fase',choices=['antes','despues'],required=True)
    p.add_argument('--estado',required=True)
    p.add_argument('--reporte',required=True)
    p.add_argument('--imagen')
    args=p.parse_args()
    url=os.environ['API_URL'].rstrip('/')
    h={'Authorization':'Bearer '+os.environ['API_KEY']}
    resultados=[]
    def call(method,path,expected=200,**kwargs):
        inicio=time.perf_counter()
        r=requests.request(method,url+path,headers=h,timeout=(10,120),**kwargs)
        assert r.status_code==expected, (path,r.status_code,r.text[:200])
        resultados.append({'ruta':path,'metodo':method,'http':r.status_code,
                           'latencia_ms':round((time.perf_counter()-inicio)*1000,2)})
        return r
    def say(text,ident=None):
        if ident: h['Idempotency-Key']=ident
        else: h.pop('Idempotency-Key',None)
        return call('POST','/chat',json={'texto':text}).json()
    privado=Path(args.estado)
    if args.fase=='antes':
        assert not privado.exists(), 'Usa un archivo de estado nuevo para no sustituir otra prueba.'
        sid=call('POST','/sessions',201).json()['session_id'];h['X-Session-ID']=sid
        for tipo,especie,unidad,parametro,unidad_m,nums in [
            ('microalgal','Arthrospira maxima','QA-COLUMNA','proteína','mg/mL',['1.2','1.4']),
            ('vegetal','jitomate','QA-MACETA','altura','cm',['10','12'])]:
            for t in ['nuevo','01/12/2026',tipo,especie,unidad,'1','control','QA-01','Validación automática']:
                say(t)
            for t in [parametro,'resultado',unidad_m,'2']+nums+(['extracto'] if tipo=='microalgal' else [])+['01/12/2026']:
                say(t)
            say('guardar datos');op=uuid.uuid4().hex;guardado=say('sí',op)
            assert guardado['estado']['captura']=='inicio' and not guardado['estado']['esperando_imagen']
            assert 'guardado correctamente' in guardado['respuesta'] and 'imagen' not in guardado['respuesta']
            assert say('sí',op)==guardado
        if args.imagen:
            say('muestra M0002');say('analizar imagen')
            with open(args.imagen,'rb') as f:
                pred=call('POST','/images',files={'imagen':('hoja.jpg',f,'image/jpeg')}).json()
            assert pred['estado']['confirmacion_visual']
            assert pred['prediccion']['modelo_sha256']=='6cc600d308165321f50cd98e8c96190521e6c5dae28dec646afc242e1e881f73'
            say('sí')
        h.pop('Idempotency-Key',None)
        antes=call('GET','/records').json()
        assert len(antes['muestras'])==2
        assert antes['muestras'][0]['mediciones']['proteína']['valores']==[1.2,1.4]
        assert antes['muestras'][1]['mediciones']['altura']['valores']==[10,12]
        privado.write_text(json.dumps({'sid':sid,'registros':antes},ensure_ascii=False),encoding='utf-8');privado.chmod(0o600)
    else:
        datos=json.loads(privado.read_text());sid=datos['sid'];antes=datos['registros']
        response=call('POST','/sessions/recover',json={'clave':sid}).json()
        assert response['session_id']==sid
        h['X-Session-ID']=sid
        assert call('GET','/records').json()==antes
    r=call('GET','/export.xlsx')
    excel=Path(args.reporte).with_suffix('.xlsx');excel.write_bytes(r.content)
    wb=load_workbook(io.BytesIO(r.content));assert wb.sheetnames==['Microalgal','Vegetal','Análisis visual']
    for nombre,registro in zip(wb.sheetnames,antes['muestras']):
        filas=list(wb[nombre].values);columnas=filas[0];contenido=[dict(zip(columnas,f)) for f in filas[1:]]
        assert {f['parametro'] for f in contenido}==set(registro['mediciones'])
        assert {f['id'] for f in contenido}=={registro['id']}
        for variable,medicion in registro['mediciones'].items():
            filas_m=[f for f in contenido if f['parametro']==variable]
            assert [f['valor'] for f in filas_m if f['valor'] is not None]==medicion['valores']
            assert filas_m[0]['medicion_unidad']==(medicion['unidad'] or None)
            assert filas_m[0]['medicion_fecha_analisis']==(medicion['fecha_analisis'] or None)
    assert wb['Análisis visual'].max_row-1==len(antes['clasificaciones'])
    reporte={'fecha_utc':datetime.now(timezone.utc).isoformat(),'fase':args.fase,'url':url,
             'correcto':True,'datos':'sintéticos; sesión aislada','muestras':2,
             'clasificaciones_reales':len(antes['clasificaciones']),
             'hojas_excel':wb.sheetnames,'filas_por_hoja':{s:wb[s].max_row-1 for s in wb.sheetnames},
             'sha256_excel':hashlib.sha256(r.content).hexdigest(),'operaciones':resultados}
    Path(args.reporte).write_text(json.dumps(reporte,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in reporte.items() if k!='operaciones'},ensure_ascii=False))

if __name__=='__main__':main()
