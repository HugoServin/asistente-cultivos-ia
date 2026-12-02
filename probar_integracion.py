from pathlib import Path
from datetime import datetime
import tempfile,json,uuid,urllib.request
import pandas as pd
from multimodal import AsistenteMultimodal
from asistente_base import ZONA

def crear_muestra(bot,especie='jitomate'):
    for t in ['nuevo','01/11/2026','vegetal',especie,'DEMO-'+uuid.uuid4().hex[:6],'1','control','M-DEMO','Prueba sintética','guardar datos','sí']:
        bot.responder(t)
    assert bot.base.estado=='inicio' and bot.base.registros
    return bot.base.ultimo_registro_id

def pruebas_funcionales(texto):
    # Doble de prueba explícito: verifica el flujo, NO el desempeño de ResNet50.
    class VisualSimulado:
        def predecir(self,ruta):
            return {'clase':'Tomato___healthy','categoria':'Hoja sana','puntuacion_softmax':.8,
                    'probabilidades':{'Hoja sana':.8,'Tizón temprano':.1,'Tizón tardío':.1},'modelo_sha256':'SIMULADO_SOLO_PRUEBA'}
    resultados=[]
    reloj=lambda:datetime(2026,11,15,12,tzinfo=ZONA)
    def caso(nombre,funcion):
        with tempfile.TemporaryDirectory() as d:
            b=AsistenteMultimodal(texto,VisualSimulado(),d,reloj)
            try:funcion(b);ok=True;detalle='Comprobaciones satisfechas'
            except Exception as e:ok=False;detalle=repr(e)
            resultados.append(dict(caso=nombre,aprobado=ok,detalle=detalle,tipo='funcional_visual_simulado'))
    def sin_muestra(b):
        b.responder('analizar imagen');assert not b.esperando_imagen
    caso('Imagen requiere muestra seleccionada',sin_muestra)
    def especie(b):
        rid=crear_muestra(b,'brócoli');b.seleccionar_muestra(rid);assert b.muestra_id is None
    caso('Registro de brócoli no se usa como jitomate',especie)
    def negacion(b):
        b.responder('no quiero salir');assert not b.base.cerrado and b.pendiente is None
    caso('Negación no ejecuta salida',negacion)
    def desconocido(b):
        b.responder('zxqvjjkk');assert b.pendiente is None
    caso('Vocabulario desconocido solicita aclaración',desconocido)
    def confirmacion(b):
        b.responder('Deseo guardar los valores de este borrador');assert b.pendiente is not None
        b.responder('no');assert not b.base.registros and b.pendiente is None
    caso('Predicción textual requiere confirmación',confirmacion)
    def numeros(b):
        for t in ['nuevo','01/11/2026','vegetal','jitomate','U1','1','control','M1','Prueba','altura','resultado','cm','2','abc']:
            b.responder(t)
        assert b.base.estado=='valor' and b.base.medicion['valores']==[]
        b.responder('2,5');assert b.base.medicion['valores']==[2.5]
    caso('Número inválido no avanza; coma decimal se conserva',numeros)
    def preparar(b):
        rid=crear_muestra(b);b.seleccionar_muestra(rid);b.responder('analizar imagen')
        from PIL import Image
        p=b.carpeta/'prueba.png';Image.new('RGB',(32,32),'green').save(p)
        b.recibir_imagen(p);return rid
    def rechazar(b):
        preparar(b);b.responder('no');assert not b.registros_visuales
    caso('Rechazo de asociación no guarda predicción',rechazar)
    def asociar(b):
        rid=preparar(b);assert not b.registros_visuales
        b.responder('sí');assert len(b.registros_visuales)==1 and b.registros_visuales[0]['muestra_id']==rid
        otro=AsistenteMultimodal(texto,VisualSimulado(),b.carpeta,reloj)
        assert len(otro.registros_visuales)==1 and rid in otro.base.registros
        assert (b.carpeta/otro.registros_visuales[0]['archivo_imagen']).is_file()
    caso('Asociación confirmada y recuperación persistente',asociar)
    def invalida(b):
        rid=crear_muestra(b);b.seleccionar_muestra(rid);b.responder('analizar imagen')
        p=b.carpeta/'no_imagen.txt';p.write_text('texto')
        try:b.recibir_imagen(p)
        except Exception:pass
        assert b.esperando_imagen and not b.registros_visuales
    caso('Archivo inválido no se registra',invalida)
    def abierta(b):
        rid=crear_muestra(b);b.responder('nuevo');b.seleccionar_muestra(rid);assert b.muestra_id is None
    caso('No selecciona imagen durante una captura abierta',abierta)
    out=Path('evidencia_integracion');out.mkdir(exist_ok=True)
    pd.DataFrame(resultados).to_csv(out/'pruebas_funcionales.csv',index=False)
    print(pd.DataFrame(resultados).to_string(index=False))
    assert all(r['aprobado'] for r in resultados),'Revisar pruebas fallidas'
    return resultados

def demo_real(texto,visual):
    # Tres imágenes ya pertenecientes a prueba; demostración de integración,
    # NO prueba independiente adicional ni reestimación de métricas.
    out=Path('evidencia_integracion');out.mkdir(exist_ok=True)
    raiz=out/('demo_'+uuid.uuid4().hex[:8]);raiz.mkdir()
    b=AsistenteMultimodal(texto,visual,raiz)
    rid=crear_muestra(b);b.seleccionar_muestra(rid)
    resultados=[]
    for i,item in enumerate(json.loads(Path('demo_imagenes.json').read_text())):
        imagen=raiz/f'demo_fuente_{i}.jpg'
        with urllib.request.urlopen(item['url'],timeout=60) as r:imagen.write_bytes(r.read())
        solicitud='Quiero que el modelo visual examine una imagen'
        respuesta=b.responder(solicitud)
        assert b.pendiente=='analizar imagen',respuesta
        b.responder('sí');assert b.esperando_imagen
        respuesta=b.recibir_imagen(imagen);print(respuesta)
        b.responder('sí')
        registro=b.registros_visuales[-1]
        resultados.append(dict(archivo=item['archivo'],real=item['clase'],prediccion=registro['clase'],
            muestra_id=rid,asociado=True,respuesta=respuesta,tipo='modelos_reales_demostracion_no_evaluacion_independiente'))
    pd.DataFrame(resultados).to_csv(out/'demo_modelos_reales.csv',index=False)
    assert len(b.registros_visuales)==3
    print('Tres recorridos texto → imagen → comunicación → asociación completados.')
    return b
