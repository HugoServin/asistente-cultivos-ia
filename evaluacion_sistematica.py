"""Pruebas sistemáticas; resultados observados y conversaciones completas."""
import csv,json,tempfile,platform
from pathlib import Path
from datetime import datetime
from asistente import Asistente,ZONA
R=lambda:datetime(2026,11,8,12,tzinfo=ZONA)
def evaluar(destino='resultados_pruebas'):
 out=Path(destino);out.mkdir(exist_ok=True,parents=True);tabla=[];logs=[]
 def h(b,entradas):
  resp=[]
  for e in entradas:
   r=b.responder(e);logs.append({'entrada':e,'respuesta':r,'estado':b.estado});resp.append(r)
  return resp
 def nuevo(b):
  h(b,['nuevo','01/11/2026','microalgal','A. maxima','FBR-01','2','control','M-01','Hugo']);assert b.estado=='menu'
 def preparar(b):nuevo(b);h(b,['proteína','resultado','mg/mL'])
 def guardar(b,fecha='02/11/2026'):
  preparar(b);h(b,['3','2.5','2.6','2.4','por mL de cultivo',fecha,'no','sí']);assert len(b.registros)==1;return next(iter(b.registros))
 def abrir(b):h(b,['buscar','01/11/2026','FBR-01','1'])
 def prueba(nombre,entrada,esperado,fn,reglas=None):
  caso=f'P{len(tabla)+1:02d}';logs.append({'caso':caso,'nombre':nombre})
  with tempfile.TemporaryDirectory() as t:
   b=Asistente(t,R,protocolos=reglas)
   try:bien,observado=fn(b)
   except Exception as e:bien=False;observado=f'{type(e).__name__}: {e}'
  tabla.append({'Caso':caso,'Escenario':nombre,'Entrada':entrada,'Resultado esperado':esperado,'Resultado obtenido':str(observado),'Estado':'APROBADO' if bien else 'FALLIDO'})
 def fecha(b,e):
  h(b,['nuevo']);r=h(b,[e])[-1];return b.estado=='fecha',r
 for e,n in [('09/11/2026','Fecha futura'),('31/02/2026','Fecha inexistente'),('08/11/2026','Fecha actual manual')]:
  prueba(n,e,'Rechaza la entrada y mantiene la solicitud de fecha.',lambda b,e=e:fecha(b,e))
 def hoy(b):
  h(b,['nuevo','hoy']);v=b.borrador['fecha_muestreo'];return v=='2026-11-08',v
 prueba('Fecha automática','nuevo; hoy','Asigna 2026-11-08 en Ciudad de México.',hoy)
 def invalido(b,e):
  preparar(b);h(b,['3']);r=h(b,[e])[-1];return b.estado=='valor' and not b.medicion['valores'],r+'; valores='+str(b.medicion['valores'])
 for e,n in [('dos','Texto'),('-1','Negativo'),('NaN','No finito'),('2 mg/mL','Unidad junto al número')]:
  prueba('Resultado '+n,e,'Rechaza sin avanzar la serie ni incorporar valor.',lambda b,e=e:invalido(b,e))
 def coma(b):
  preparar(b);h(b,['3','2,5']);return b.medicion['valores']==[2.5] and b.estado=='valor',b.medicion['valores']
 prueba('Coma decimal','2,5','Acepta 2.5 y continúa con medición 2 de 3.',coma)
 def unidad(b):
  nuevo(b);r=h(b,['proteína','resultado','cm'])[-1];return b.estado=='unidad_medicion',r
 prueba('Unidad incompatible','proteína; resultado; cm','Rechaza longitud como unidad de concentración.',unidad)
 def cantidad(b):
  preparar(b);r=h(b,['0'])[-1];return b.estado=='cantidad',r
 prueba('Cantidad inválida','0 mediciones','Exige entero positivo.',cantidad)
 def incompleto(b):
  r=h(b,['nuevo','guardar datos'])[-1];return b.estado=='fecha' and not b.registros,r
 prueba('Identificación incompleta','nuevo; guardar datos','No guarda sin identificación.',incompleto)
 def parcial(b):
  preparar(b);h(b,['3','2.5','terminé','pendiente','sí']);m=next(iter(b.registros.values()))['mediciones']['proteína']
  return m['valores']==[2.5] and m['esperadas']==3 and m['estado']=='pendiente de resultado','Valores='+str(m['valores'])+'; esperadas='+str(m['esperadas'])+'; '+m['estado']
 prueba('Guardado incompleto','3; 2.5; terminé; pendiente; sí','Conserva un valor y dos posiciones pendientes.',parcial)
 def reinicio(b):
  preparar(b);h(b,['3','2.5']);otro=Asistente(b.carpeta,R);r=h(otro,['recuperar captura'])[-1]
  return otro.estado=='valor' and otro.medicion['valores']==[2.5],r+'; valores='+str(otro.medicion['valores'])
 prueba('Interrupción del proceso','Capturar 2.5; reiniciar; recuperar captura','Recupera el borrador desde la segunda medición.',reinicio)
 def conflicto(b):
  guardar(b);abrir(b);h(b,['proteína','resultado','mg/mL','2','9'])
  otro=Asistente(b.carpeta,R);otro.registros[next(iter(otro.registros))]['tratamiento']='cambio externo';otro.persistir(otro.registros,otro.historial)
  nuevo=Asistente(b.carpeta,R);r=h(nuevo,['recuperar captura'])[-1];return nuevo.borrador is None and 'cambió' in r,r
 prueba('Conflicto de recuperación','Modificar base después del checkpoint; recuperar captura','Bloquea recuperación sobre base distinta.',conflicto)
 def anterior(b):
  rid=guardar(b);abrir(b);v=b.borrador['mediciones']['proteína']['valores'];return b.borrador['id']==rid and b.borrador['ciclo']=='2' and v==[2.5,2.6,2.4],'Mismo ID; ciclo 2; muestra M-01; '+str(v)
 prueba('Evaluación anterior','buscar; 01/11/2026; FBR-01; 1','Recupera identidad y serie original.',anterior)
 def corregir(b):
  rid=guardar(b);abrir(b);ids=b.borrador['mediciones']['proteína']['medicion_ids'][:]
  h(b,['corregir medicion','proteína','2','2.9','Error de transcripción','sí','guardar datos','sí'])
  m=b.registros[rid]['mediciones']['proteína'];e=b.registros[rid]['correcciones'][-1]
  ok=m['valores']==[2.5,2.9,2.4] and m['medicion_ids']==ids and e['antes']==2.6 and b.historial[-1]['antes']['mediciones']['proteína']['valores']==[2.5,2.6,2.4]
  return ok,'Valores='+str(m['valores'])+'; IDs conservados='+str(m['medicion_ids']==ids)+'; motivo='+e['motivo']
 prueba('Corrección individual','Medición 2: 2.9; motivo; sí; guardar datos; sí','Solo cambia segundo valor y conserva IDs e historial.',corregir)
 def indice(b):
  guardar(b);abrir(b);r=h(b,['corregir medicion','proteína','4'])[-1];return b.estado=='corregir_indice',r
 prueba('Índice inexistente','Medición 4 de una serie de 3','Rechaza la posición.',indice)
 def motivo(b):
  guardar(b);abrir(b);r=h(b,['corregir medicion','proteína','2','2.9',''])[-1];return b.estado=='corregir_motivo',r
 prueba('Motivo obligatorio','Corrección 2; 2.9; motivo vacío','Solicita motivo antes de aplicar.',motivo)
 def cancelar(b):
  guardar(b);abrir(b);h(b,['corregir medicion','proteína','2','9','Prueba','no']);v=b.borrador['mediciones']['proteína']['valores'];return v==[2.5,2.6,2.4],v
 prueba('Corrección descartada','Confirmar corrección: no','Conserva todos los resultados.',cancelar)
 def falta_fecha(b):
  rid=guardar(b,'sin dato');m=b.registros[rid]['mediciones']['proteína'];r=b.resumen(b.registros[rid])
  return m['fecha_analisis_estado']=='pendiente' and 'trazabilidad temporal' in r,'Fecha vacía, marcada pendiente y advertencia visible.'
 prueba('Fecha de análisis faltante','sin dato; guardar','Identifica trazabilidad temporal incompleta; no inventa fecha.',falta_fecha)
 def completar(b):
  rid=guardar(b,'sin dato');abrir(b);h(b,['fecha analisis','proteína','03/11/2026','guardar datos','sí']);m=b.registros[rid]['mediciones']['proteína']
  return m['fecha_analisis']=='2026-11-03' and m['fecha_analisis_estado']=='informada',m['fecha_analisis']+'; '+m['fecha_analisis_estado']
 prueba('Completar fecha del análisis','fecha analisis; proteína; 03/11/2026; guardar','Vincula fecha a la misma serie.',completar)
 def vinculos(b):
  rid=guardar(b);filas=[f for f in b.filas_trazables(rid) if f['parametro']=='proteína']
  ok=len({f['medicion_id'] for f in filas})==3 and len({f['analisis_id'] for f in filas})==1 and all(f['muestra_id']==rid and f['ciclo']=='2' and f['tratamiento']=='control' and f['unidad_experimental']=='FBR-01' and f['fecha_analisis']=='2026-11-02' for f in filas)
  return ok,'3 IDs únicos; mismo análisis y muestra; FBR-01/ciclo 2/control/02-11-2026.'
 prueba('Trazabilidad','Exportar serie de tres','Cada valor tiene ID y vínculo a muestra, ciclo, tratamiento, unidad y fecha.',vinculos)
 regla={'proteína':{'unidad':'mg/mL','minimo':1,'maximo':3,'accion':'rechazar','fuente':'PROTOCOLO SINTÉTICO DE PRUEBA; no usar en laboratorio','version':'test-1'}}
 def limite(b,e):
  preparar(b);r=h(b,['1',e])[-1];return b.estado=='valor' and not b.medicion['valores'],r
 for e,n in [('4','Máximo'),('0.5','Mínimo')]:
  prueba(n+' de protocolo',e+' mg/mL; regla sintética [1,3]','Bloquea según regla configurada.',lambda b,e=e:limite(b,e),regla)
 def borde(b):
  preparar(b);h(b,['2','1','3']);return b.medicion['valores']==[1,3],b.medicion['valores']
 prueba('Límites inclusivos','1 y 3; regla sintética [1,3]','Acepta ambos extremos.',borde,regla)
 suave=json.loads(json.dumps(regla));suave['proteína']['accion']='advertir'
 def alerta(b):
  preparar(b);h(b,['1','4']);estado=b.estado;h(b,['conservar','por mL de cultivo','02/11/2026','no','sí']);m=next(iter(b.registros.values()))['mediciones']['proteína']
  return estado=='confirmar_rango' and m['valores']==[4] and len(m['alertas'])==1,'Valor 4 conservado con alerta y decisión explícita.'
 prueba('Alerta revisable','4; conservar; regla sintética de advertencia [1,3]','Solicita decisión y conserva valor con alerta.',alerta,suave)
 def sin_limite(b):
  preparar(b);h(b,['1','400']);return b.medicion['valores']==[400],'400 aceptado sin máximo configurado; no certifica validez científica.'
 prueba('Sin máximo inventado','400 sin protocolo','Valida formato sin inventar límites biológicos.',sin_limite)
 def unidad_regla(b):
  nuevo(b);r=h(b,['proteína','resultado','g/L'])[-1];return b.estado=='unidad_medicion',r
 prueba('Unidad del protocolo','g/L cuando protocolo requiere mg/mL','Rechaza unidad sin convertirla implícitamente.',unidad_regla,regla)
 def excel(b):
  from openpyxl import load_workbook
  guardar(b);wb=load_workbook(b.excel_reciente);ws=wb['Trazabilidad'];cab=[c.value for c in ws[1]];n=ws.max_row;wb.close()
  return 'medicion_id' in cab and 'fecha_analisis_estado' in cab and n>3,'Hoja Trazabilidad: IDs, estado de fecha y '+str(n-1)+' filas.'
 prueba('Excel trazable','Guardar y abrir Excel','Incluye tabla final y vínculos explícitos.',excel)
 with (out/'tabla_pruebas.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(tabla[0]));w.writeheader();w.writerows(tabla)
 (out/'tabla_pruebas.json').write_text(json.dumps(tabla,ensure_ascii=False,indent=2))
 (out/'conversaciones.json').write_text(json.dumps(logs,ensure_ascii=False,indent=2))
 resumen={'aprobadas':sum(r['Estado']=='APROBADO' for r in tabla),'total':len(tabla),'python':platform.python_version(),'reloj_pruebas':R().isoformat(),'entorno':'Local; datos sintéticos; no Colab'}
 (out/'resumen.json').write_text(json.dumps(resumen,ensure_ascii=False,indent=2));print(resumen)
 for r in tabla:
  if r['Estado']=='FALLIDO':print(r)
 return tabla
if __name__=='__main__':
 r=evaluar()
 if any(x['Estado']=='FALLIDO' for x in r):raise SystemExit(1)
