"""Pruebas de conversación de la versión 0.3; datos sintéticos."""
import copy
import json
import tempfile
from datetime import datetime
from pathlib import Path
from asistente import Asistente, ZONA

RELOJ = lambda: datetime(2026,10,24,12,0,tzinfo=ZONA)

def ejecutar_pruebas():
    aprobadas=[]
    def hablar(bot, entradas):
        respuestas=[]
        for e in entradas:
            r=bot.responder(e)
            print('Usuario:',e,'\nAsistente:',r)
            assert 'Valor anterior:' not in r
            assert 'Observaciones' not in r
            respuestas.append(r)
        return respuestas
    def caso(nombre):
        print('\nESCENARIO:',nombre)
    def ok(nombre):
        aprobadas.append(nombre)
        print('APROBADO:',nombre)
    def nuevo(bot,tipo='microalgal',unidad='FBR-01',ciclo='1',muestra='M-01'):
        hablar(bot,['nuevo','20/10/2026',tipo,'A. maxima' if tipo=='microalgal' else 'brócoli',
                    unidad,ciclo,'control',muestra,'Hugo'])
        assert bot.estado=='menu',bot.estado
        assert 'observaciones' not in bot.borrador
    def abrir(bot,unidad='FBR-01',seleccion='1'):
        hablar(bot,['buscar','20/10/2026',unidad,seleccion])
        assert bot.estado=='menu'
    with tempfile.TemporaryDirectory() as tmp:
        b=Asistente(Path(tmp)/'principal',RELOJ)
        caso('01 Ayuda, desconocido y especies')
        r=hablar(b,['hola','ayuda','cultivos','comprar coche'])
        assert 'No reconocí' in r[-1]
        ok('01 ayuda')
        caso('02 Serie de tres y retorno a parámetro')
        nuevo(b)
        hablar(b,['proteína','resultado','mg/mL','3','2.5','2,6'])
        assert b.estado=='valor' and len(b.medicion['valores'])==2
        r=hablar(b,['2.4','por mL de cultivo','hoy'])
        assert 'otro parámetro' in r[-1] and b.estado=='otro_parametro'
        hablar(b,['sí'])
        assert b.estado=='menu' and b.borrador['ciclo']=='1'
        assert b.borrador['mediciones']['proteína']['valores']==[2.5,2.6,2.4]
        ok('02 series y otro parámetro')
        caso('03 Segunda variable, no y tabla final')
        hablar(b,['peso seco','resultado','mg/mL','2','1.2','1.4','por mL de cultivo','hoy','no'])
        assert b.estado=='confirmar_guardado'
        tabla=b.resumen()
        assert '| proteína | 3 de 3 | 2.4 |' in tabla
        assert 'carbohidratos' in tabla and 'Sin ingresar' in tabla
        hablar(b,['sí']); rid=next(iter(b.registros))
        assert len(b.registros)==1
        ok('03 cierre por no y tabla')
        caso('04 Número de mediciones inválido y texto en resultado')
        abrir(b)
        hablar(b,['lípidos','resultado','mg/mL'])
        for texto in ['cero','0','-1','2.5','NaN']:
            hablar(b,[texto]); assert b.estado=='cantidad'
        hablar(b,['2'])
        for texto in ['hola','dos','2 mg/mL','','-4','NaN','quiero guardar algo']:
            hablar(b,[texto]); assert b.estado=='valor' and b.medicion['valores']==[]
        hablar(b,['15','16','m/m sobre biomasa seca','hoy'])
        assert b.estado=='otro_parametro'
        ok('04 validación de número y valor')
        caso('05 Serie parcial y cierre conservando lo capturado')
        hablar(b,['sí','carbohidratos','resultado','mg/mL','3','4.1','terminé'])
        assert b.estado=='confirmar_parcial'
        r=hablar(b,['pendiente'])[-1]
        assert '| carbohidratos | 2 de 3 | Sin ingresar |' in r
        hablar(b,['sí'])
        m=b.registros[rid]['mediciones']['carbohidratos']
        assert m['valores']==[4.1] and m['esperadas']==3 and m['estado']=='pendiente de resultado'
        ok('05 guardado parcial')
        caso('06 Reinicio y continuación desde medición dos')
        b=Asistente(Path(tmp)/'principal',RELOJ)
        abrir(b)
        r=hablar(b,['carbohidratos','continuar'])[-1]
        assert '2 de 3' in r
        hablar(b,['4.2','4.3','por mL de cultivo','hoy','no','sí'])
        assert b.registros[rid]['mediciones']['carbohidratos']['valores']==[4.1,4.2,4.3]
        ok('06 reanudación persistente')
        caso('07 Cierre parcial cancelado vuelve al valor pendiente')
        abrir(b)
        hablar(b,['amonio','resultado','ug/mL','2','1','fin de la captura','continuar'])
        assert b.estado=='valor' and b.medicion['valores']==[1]
        hablar(b,['0','sí','como ion por mL de cultivo','hoy','guardar datos','sí'])
        assert b.registros[rid]['mediciones']['amonio']['valores']==[1,0]
        ok('07 continuar y cero real')
        caso('08 Cero no confirmado no avanza ni elimina valores')
        abrir(b)
        hablar(b,['nitrato residual','resultado','mg/mL','2','5','0','no'])
        assert b.estado=='valor' and b.medicion['valores']==[5]
        hablar(b,['6','como N por mL de cultivo','hoy','no','sí'])
        ok('08 cero rechazado')
        caso('09 No medido y cancelación sin cambios')
        abrir(b); anterior=copy.deepcopy(b.registros)
        hablar(b,['pigmentos','no medido'])
        assert b.estado=='otro_parametro'
        hablar(b,['no','no','cancelar','sí'])
        assert b.registros==anterior
        ok('09 no medido y cancelación')
        caso('10 Ciclos distintos no se confunden; duplicado se bloquea')
        nuevo(b,ciclo='2'); hablar(b,['terminé','sí'])
        assert len(b.registros)==2
        nuevo(b,ciclo='2'); hablar(b,['guardar datos','sí'])
        assert b.estado=='menu' and len(b.registros)==2
        hablar(b,['cancelar','sí'])
        ok('10 identidad por ciclo')
        caso('11 Muestras distintas en el mismo ciclo')
        nuevo(b,ciclo='2',muestra='M-02'); hablar(b,['fin de la captura','sí'])
        assert len(b.registros)==3
        hablar(b,['buscar','20/10/2026','FBR-01'])
        assert len(b.candidatos)==3
        hablar(b,['3','cancelar','sí'])
        ok('11 identidad por muestra')
        caso('12 Vegetal: conteo entero y nueve parámetros')
        nuevo(b,'vegetal','MAC-01')
        hablar(b,['número de hojas','resultado','conteo','2','2.5'])
        assert b.estado=='valor' and b.medicion['valores']==[]
        hablar(b,['8','9','hoy','sí','área foliar','resultado','cm2','1','120','total por planta','hoy','no'])
        assert len(b.borrador['mediciones'])==9
        hablar(b,['sí'])
        ok('12 vegetal')
        caso('13 Fechas y ciclo inválidos')
        hablar(b,['nuevo','25/10/2026']); assert b.estado=='fecha'
        hablar(b,['31/02/2026','24/10/2026']); assert b.estado=='fecha'
        hablar(b,['hoy','microalgal','A. maxima','FBR-01','0']); assert b.estado=='ciclo'
        hablar(b,['guardar datos']); assert b.estado=='ciclo'
        hablar(b,['cancelar','sí']); ok('13 fechas e identificación')
        caso('14 Corrección de serie conserva historial')
        abrir(b)
        hablar(b,['proteína','resultado','mg/mL','1','3','por mL de cultivo','hoy','no','sí'])
        assert b.historial[-1]['antes']['mediciones']['proteína']['valores']==[2.5,2.6,2.4]
        assert b.registros[rid]['mediciones']['proteína']['valores']==[3]
        ok('14 historial')
        caso('15 CSV y JSON conservan todas las repeticiones')
        csv=b.exportar_csv(); otro=Asistente(Path(tmp)/'otro',RELOJ)
        print(otro.importar_csv(csv)); assert otro.registros==b.registros
        n=len(otro.historial); otro.importar_csv(csv); assert len(otro.historial)==n
        otro.importar(b.archivo); assert otro.historial==b.historial
        abrir(otro); hablar(otro,['resumen','cancelar','sí']); ok('15 persistencia')
        caso('16 Migración de respaldo anterior sin inventar ciclos')
        legacy=copy.deepcopy(b.registros[rid]); legacy.pop('ciclo'); legacy.pop('repeticion_legacy',None); legacy['repeticion']='7'
        for m in legacy['mediciones'].values():
            valores=m.pop('valores'); m.pop('esperadas'); m['valor']=valores[0] if valores else None
        archivo=Path(tmp)/'viejo.json'; archivo.write_text(json.dumps({'version':1,'registros':{rid:legacy},'historial':[]}))
        viejo=Asistente(Path(tmp)/'viejo',RELOJ); viejo.importar(archivo)
        assert viejo.registros[rid]['ciclo']=='' and viejo.registros[rid]['repeticion_legacy']=='7'
        abrir(viejo); hablar(viejo,['guardar datos']); assert viejo.estado=='menu'
        hablar(viejo,['corregir datos','ciclo','3','guardar datos','sí'])
        assert viejo.registros[rid]['ciclo']=='3'
        ok('16 migración')
        caso('17 Cierre antes de declarar cantidad y continuación')
        abrir(b); hablar(b,['pigmentos','resultado','mg/mL','terminé','pendiente','sí'])
        abrir(b); hablar(b,['pigmentos','continuar']); assert b.estado=='cantidad'
        hablar(b,['1','0.2','clorofila a por mL de extracto','hoy','no','sí'])
        ok('17 pendiente sin cantidad')
        caso('18 CSV de una serie parcial conserva faltantes')
        abrir(b); hablar(b,['lípidos','resultado','mg/mL','3','12','guardar datos','pendiente','sí'])
        parcial=Asistente(Path(tmp)/'parcial',RELOJ); parcial.importar_csv(b.exportar_csv())
        assert parcial.registros==b.registros
        assert parcial.registros[rid]['mediciones']['lípidos']['valores']==[12]
        ok('18 CSV parcial')
        caso('19 Otra especie microalgal y recuperación JSON/CSV')
        libre=Asistente(Path(tmp)/'libre',RELOJ)
        mensajes=hablar(libre,['nuevo','20/10/2026','microalgal'])
        assert 'Por ahora trabajamos con Arthrospira maxima, pero puedes ingresar otra especie' in mensajes[-1]
        hablar(libre,['Chlorella vulgaris','FBR-99','1','control','M-01','Hugo',
            'proteína','resultado','mg/mL','2','1.2','1.3','por mL de cultivo','hoy','no','sí'])
        nuevo_id=next(iter(libre.registros))
        assert libre.registros[nuevo_id]['especie']=='Chlorella vulgaris'
        assert libre.excel_reciente and libre.excel_reciente.exists()
        recuperado=Asistente(Path(tmp)/'libre',RELOJ)
        assert recuperado.registros==libre.registros
        destino=Asistente(Path(tmp)/'destino',RELOJ)
        destino.importar_csv(libre.exportar_csv())
        assert destino.registros==libre.registros
        ok('19 especie libre y persistencia')
        caso('20 Excel: valores, repeticiones, faltantes y metadatos')
        from openpyxl import load_workbook
        excel=load_workbook(libre.excel_reciente)
        ws=excel['Resultados']
        assert ws['B4'].value=='Chlorella vulgaris'
        assert ws['B6'].value=='1' and ws['B7'].value=='M-01'
        assert ws['C12'].value==1.2 and ws['C12'].data_type=='n'
        assert ws['B13'].value=='2 de 2' and ws['C13'].value==1.3
        assert ws['C14'].value=='Sin ingresar'
        assert ws['G12'].value.date().isoformat()=='2026-10-24'
        assert len(ws.tables)==1 and ws.freeze_panes=='C12'
        assert ws.max_row==20
        excel.close()
        texto=hablar(libre,['descargar excel'])[-1]
        assert 'Excel generado' in texto and libre.excel_reciente.exists()
        ok('20 tabla Excel completa')
        caso('21 Excel de serie parcial y cero numérico')
        exportado=b.exportar_excel(rid)
        wb=load_workbook(exportado); ws=wb['Resultados']
        filas=list(ws.iter_rows(min_row=12,values_only=True))
        lipidos=[r for r in filas if r[0]=='lípidos']
        assert len(lipidos)==3 and lipidos[0][2]==12 and lipidos[1][2]=='Sin ingresar'
        amonio=[r for r in filas if r[0]=='amonio']
        assert amonio[1][2]==0
        assert all(r[4]=='pendiente de resultado' for r in lipidos)
        wb.close()
        ok('21 Excel parcial y cero')
    print(f'RESUMEN: {len(aprobadas)}/{len(aprobadas)} escenarios aprobados.')
    return aprobadas

if __name__=='__main__':
    ejecutar_pruebas()
