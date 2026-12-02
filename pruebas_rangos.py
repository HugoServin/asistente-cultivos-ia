from asistente import Asistente, REFERENCIAS, ZONA
from datetime import datetime
from pathlib import Path
import tempfile,json
RELOJ=lambda:datetime(2026,11,9,12,tzinfo=ZONA)
def evaluar(destino='resultados_rangos.json'):
    resultados=[]
    def hablar(b,entradas,log):
        for e in entradas:
            r=b.responder(e);log.append({'entrada':e,'respuesta':r,'estado':b.estado})
    def preparar(b,clave,log,especie='A. maxima',unidad=None,base='seca'):
        v='pigmentos' if clave in ['clorofila a','carotenoides totales','c-ficocianina'] else clave
        u=unidad or REFERENCIAS[clave][2]
        hablar(b,['nuevo','01/11/2026','microalgal',especie,'FBR-01','1','control','M-01','Hugo',v,'resultado',u],log)
        if b.estado=='base_referencia':hablar(b,[base],log)
        if b.estado=='pigmento_referencia':hablar(b,[clave],log)
        hablar(b,['2'],log);assert b.estado=='valor'
    def caso(nombre,fn):
        log=[]
        with tempfile.TemporaryDirectory() as t:
            b=Asistente(t,RELOJ)
            try:fn(b,log);estado='APROBADO'
            except Exception as e:estado='FALLIDO';log.append({'error':repr(e)})
        resultados.append({'caso':nombre,'estado':estado,'conversacion':log})
    for clave,(lo,hi,_,_) in REFERENCIAS.items():
        def extremos(b,l,clave=clave,lo=lo,hi=hi):
            preparar(b,clave,l);hablar(b,[str(lo),str(hi)],l)
            assert b.medicion['valores']==[lo,hi] and b.estado=='analisis'
        caso(clave+': extremos inclusivos',extremos)
        for valor,tipo in [(lo/2,'inferior'),(hi+1,'superior')]:
            def fuera(b,l,clave=clave,valor=valor):
                preparar(b,clave,l);hablar(b,[str(valor)],l)
                assert b.estado=='confirmar_rango' and b.medicion['valores']==[]
                hablar(b,['texto cualquiera'],l);assert b.estado=='confirmar_rango'
                hablar(b,['confirmar'],l)
                assert b.medicion['valores']==[valor] and b.estado=='valor' and len(b.medicion['alertas'])==1
            caso(clave+': '+tipo+' requiere confirmar',fuera)
    def corregir(b,l):
        preparar(b,'proteína',l);hablar(b,['80','corregir','65'],l)
        assert b.medicion['valores']==[65] and not b.medicion.get('alertas')
    caso('Corregir valor antes de ingresarlo',corregir)
    def reinicio(b,l):
        preparar(b,'proteína',l);hablar(b,['80'],l)
        otro=Asistente(b.carpeta,RELOJ);hablar(otro,['recuperar captura','confirmar'],l)
        assert otro.medicion['valores']==[80] and otro.medicion['alertas']
    caso('Recuperar confirmación pendiente',reinicio)
    def otra(b,l):
        preparar(b,'proteína',l,especie='Chlorella vulgaris');hablar(b,['80'],l)
        assert b.medicion['valores']==[80] and b.estado=='valor'
    caso('No aplicar a otra especie',otra)
    def unidad(b,l):
        preparar(b,'proteína',l,unidad='mg/mL');hablar(b,['80'],l)
        assert b.medicion['valores']==[80] and b.estado=='valor'
    caso('No comparar concentración con porcentaje seco',unidad)
    def base(b,l):
        preparar(b,'proteína',l,base='humeda');hablar(b,['80'],l)
        assert b.medicion['valores']==[80]
    caso('No aplicar a biomasa húmeda',base)
    def individual(b,l):
        preparar(b,'proteína',l);hablar(b,['65','66','02/11/2026','si','corregir medicion','proteína','1','80'],l)
        assert b.estado=='confirmar_rango' and b.borrador['mediciones']['proteína']['valores']==[65,66]
        hablar(b,['confirmar','Verificado en bitácora','si','guardar datos','si'],l)
        m=next(iter(b.registros.values()))['mediciones']['proteína']
        assert m['valores']==[80,66] and m['alertas'][0]['posicion']==1
        nuevo=Asistente(b.carpeta,RELOJ);assert nuevo.registros==b.registros
        assert b.exportar_excel().exists()
    caso('Corrección individual, guardado, JSON y Excel',individual)
    for v in ['nitrato residual','amonio']:
        def sin_limite(b,l,v=v):
            preparar(b,v,l,unidad='mg/L');hablar(b,['999'],l)
            assert b.medicion['valores']==[999]
        caso(v+': sin límite inventado',sin_limite)
    def directo(b,l):
        preparar(b,'proteína',l);hablar(b,['80','65'],l)
        assert b.medicion['valores']==[65] and b.estado=='valor'
        assert not b.medicion.get('alertas') and not hasattr(b,'rango_pendiente')
        hablar(b,['66'],l);assert b.medicion['valores']==[65,66] and b.estado=='analisis'
    caso('Sustituir directamente fuera por dentro del rango',directo)
    def fuera_nuevo(b,l):
        preparar(b,'proteína',l);hablar(b,['80','90','confirmar'],l)
        assert b.medicion['valores']==[90] and b.medicion['alertas'][0]['valor']==90
    caso('Nueva cifra fuera de rango sustituye pendiente',fuera_nuevo)
    def invalido(b,l):
        preparar(b,'proteína',l);hablar(b,['80','NaN','-1','confirmar'],l)
        assert b.medicion['valores']==[80]
    caso('Entrada inválida no borra el pendiente',invalido)
    def individual_directo(b,l):
        preparar(b,'proteína',l);hablar(b,['65','66','02/11/2026','si','corregir medicion','proteína','1','80','64'],l)
        assert b.estado=='corregir_motivo' and b.valor_correccion==64
        assert not b.borrador['mediciones']['proteína'].get('alertas')
    caso('Corrección individual acepta sustitución directa',individual_directo)
    Path(destino).write_text(json.dumps(resultados,ensure_ascii=False,indent=2))
    aprobadas=sum(r['estado']=='APROBADO' for r in resultados)
    print(f'{aprobadas}/{len(resultados)} pruebas de rangos aprobadas (ejecución local).')
    for r in resultados:
        if r['estado']=='FALLIDO':print(r)
    assert aprobadas==len(resultados)
    return resultados
if __name__=='__main__':evaluar()
