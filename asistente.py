"""Versión 0.7.1. Trazabilidad, protocolos, corrección y recuperación local."""
import copy, csv, hashlib, json, math, uuid, zipfile
from pathlib import Path
from asistente_base import Asistente as Base, FICHAS, ZONA, normalizar, numero, conversar

# Rangos biológicos superiores deliberadamente sin definir.
for v in ['proteína','lípidos','carbohidratos','pigmentos','peso seco','peso húmedo','nitrato residual','amonio']:
    for u in ['mg/L','g/L']:
        if u not in FICHAS['microalgal']['variables'][v]:
            FICHAS['microalgal']['variables'][v].append(u)

# Referencias descriptivas; nunca se interpretan como límites de toxicidad.
REFERENCIAS = {
    'proteína': (50.63, 73.53, '%', 'Milia et al. (2022), tabla 2; doi:10.3390/foods11030399'),
    'carbohidratos': (21.35, 42.36, '%', 'Milia et al. (2022), tabla 3; doi:10.3390/foods11030399'),
    'lípidos': (3.38, 9.36, '%', 'Milia et al. (2022), tabla 1; doi:10.3390/foods11030399'),
    'clorofila a': (4.78, 5.90, 'mg/g biomasa seca', 'Ryu et al. (2026), figura 3b; doi:10.1007/s10811-026-03824-w'),
    'carotenoides totales': (1.51, 1.90, 'mg/g biomasa seca', 'Ryu et al. (2026), figura 3b; doi:10.1007/s10811-026-03824-w'),
    'c-ficocianina': (43.68, 67.65, 'mg/g biomasa seca', 'Ryu et al. (2026), figura 3c; doi:10.1007/s10811-026-03824-w'),
}
if 'mg/g biomasa seca' not in FICHAS['microalgal']['variables']['pigmentos']:
    FICHAS['microalgal']['variables']['pigmentos'].append('mg/g biomasa seca')

class Asistente(Base):
    def __init__(self, carpeta='datos_cultivos', reloj=None, protocolos=None):
        self.protocolos = copy.deepcopy(protocolos or {})
        for variable, regla in self.protocolos.items():
            if not regla.get('fuente') or not regla.get('version') or not regla.get('unidad'):
                raise ValueError('Cada regla necesita fuente, versión y unidad.')
            if regla.get('accion','advertir') not in ['advertir','rechazar']:
                raise ValueError('Acción de protocolo inválida.')
            for k in ['minimo','maximo']:
                if regla.get(k) is not None and (type(regla[k]) not in [float,int] or not math.isfinite(regla[k])):
                    raise ValueError('Límite de protocolo inválido.')
            if regla.get('minimo') is not None and regla.get('maximo') is not None and regla['minimo']>regla['maximo']:
                raise ValueError('Límites invertidos.')
        super().__init__(carpeta,reloj)
        self.ruta_borrador=self.carpeta/'borrador_sesion.json'
        self._avisos_persistencia=[]

    @staticmethod
    def enlazar(r):
        """IDs estables por evento de muestreo, análisis y posición técnica."""
        r.setdefault('muestra_id',r['id'])
        for variable,m in r['mediciones'].items():
            m.setdefault('analisis_id',str(uuid.uuid5(uuid.NAMESPACE_URL,r['id']+'/'+variable)))
            ids=m.setdefault('medicion_ids',[])
            for i in range(len(ids),len(m['valores'])):
                ids.append(str(uuid.uuid5(uuid.NAMESPACE_URL,m['analisis_id']+'/'+str(i+1))))
            del ids[len(m['valores']):]
            m['fecha_analisis_estado']='informada' if m['fecha_analisis'] else 'pendiente'
            m.setdefault('regla_protocolo',None)
            m.setdefault('alertas',[])
        return r

    @staticmethod
    def migrar_registro(r):
        return Asistente.enlazar(Base.migrar_registro(r))

    def resumen(self,registro=None):
        r=registro if registro is not None else self.borrador
        texto=super().resumen(registro)
        if r:
            self.enlazar(r)
            faltan=[v for v,m in r['mediciones'].items() if m['valores'] and not m['fecha_analisis']]
            if faltan:
                texto+='\n\nFecha de análisis pendiente: '+', '.join(faltan)+'. La trazabilidad temporal de esos análisis está incompleta.'
        return texto

    def guardar(self):
        self.enlazar(self.borrador)
        return super().guardar()

    def responder(self,texto):
        self.excel_reciente=None
        try:
            respuesta=self._procesar(texto.strip())
        except ValueError as e:
            respuesta=str(e)
        # Checkpoint solo local. No implica persistencia entre reinicios de Colab.
        if normalizar(texto) not in ['recuperar captura'] or self.borrador:
            try:
                self.checkpoint()
            except OSError:
                respuesta+='\nNo se pudo guardar el borrador local. Descarga un respaldo antes de cerrar.'
        return respuesta

    def checkpoint(self):
        if not hasattr(self,'ruta_borrador'):
            return
        if self.borrador is None:
            # No borrar un borrador recuperable al consultar ayuda en una sesión recién abierta.
            if getattr(self,'_captura_activa',False):
                self.ruta_borrador.unlink(missing_ok=True)
                self._captura_activa=False
            return
        self._captura_activa=True
        excluidos={'carpeta','archivo','ruta_borrador','reloj','registros','historial','excel_reciente','_avisos_persistencia'}
        estado={k:v for k,v in self.__dict__.items() if k not in excluidos}
        texto=json.dumps({'schema':1,'base':self.huella(),'estado':estado},ensure_ascii=False,indent=2)
        temporal=self.ruta_borrador.with_suffix('.tmp')
        temporal.write_text(texto,encoding='utf-8');temporal.replace(self.ruta_borrador)

    def huella(self):
        return hashlib.sha256(json.dumps(self.registros,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

    def recuperar(self):
        if self.borrador:
            raise ValueError('Ya hay una captura abierta. Guarda o cancela antes de recuperar.')
        if not self.ruta_borrador.exists():
            raise ValueError('No hay un borrador local recuperable.')
        datos=json.loads(self.ruta_borrador.read_text(encoding='utf-8'))
        if datos.get('schema')!=1 or datos.get('base')!=self.huella():
            raise ValueError('El respaldo de registros cambió. No se recuperó el borrador para evitar conflictos.')
        estado=datos['estado']
        if not isinstance(estado,dict) or not isinstance(estado.get('borrador'),dict):
            raise ValueError('Borrador inválido.')
        permitidos={'estado','borrador','cerrado','protocolos','variable','medicion','estado_previo',
                    'estado_antes_guardar','estado_antes_parcial','candidatos','fecha_buscada','campo',
                    'indice_correccion','valor_correccion','motivo_correccion','cero_correccion',
                    'rango_pendiente','_captura_activa','ultimo_registro_id'}
        for k,v in estado.items():
            if k in permitidos:
                setattr(self,k,v)
        self.cerrado=False;self._captura_activa=True
        return 'Captura recuperada en el estado '+self.estado+'. Continúa con la respuesta pendiente o escribe resumen.'

    def regla(self):
        if self.estado.startswith('corregir_'):
            m=self.borrador['mediciones'][self.variable]
        else:
            m=self.medicion
        return m.get('regla_protocolo')

    def verificar(self,valor,unidad,regla):
        if self.variable=='número de hojas' and not valor.is_integer():
            raise ValueError('El número de hojas debe ser entero.')
        if not regla:
            return None
        if unidad!=regla['unidad']:
            raise ValueError('El protocolo requiere '+regla['unidad']+'. No se convierte automáticamente.')
        fuera=((regla.get('minimo') is not None and valor<regla['minimo']) or
               (regla.get('maximo') is not None and valor>regla['maximo']))
        if fuera:
            mensaje=f"Valor fuera del intervalo configurado [{regla.get('minimo')}, {regla.get('maximo')}] {unidad}. Fuente: {regla['fuente']}; versión: {regla['version']}."
            if regla.get('accion','advertir')=='rechazar':
                raise ValueError(mensaje+' El protocolo bloquea esta entrada.')
            return mensaje
        return None

    def es_maxima(self):
        return bool(self.borrador and self.borrador['tipo']=='microalgal' and
            normalizar(self.borrador['especie']).replace('.', '') in
            ['arthrospira maxima','a maxima','limnospira maxima','l maxima','spirulina maxima'])

    def referencia(self,m):
        if not self.es_maxima():return None
        contexto=normalizar(m.get('contexto',''))
        if m['unidad']=='%' and 'biomasa seca' in contexto and ('m/m' in contexto or 'masa/masa' in contexto):
            m.setdefault('base_referencia','biomasa seca')
        clave=m.get('pigmento_referencia','') if self.variable=='pigmentos' else self.variable
        ref=REFERENCIAS.get(clave)
        if not ref or m['unidad']!=ref[2]:return None
        if ref[2]=='%' and m.get('base_referencia')!='biomasa seca':return None
        return {'minimo':ref[0],'maximo':ref[1],'unidad':ref[2],
                'fuente':ref[3],'version':'bibliografia-2026-11-09','accion':'advertir'}

    def aviso_referencia(self,valor,m):
        ref=self.referencia(m)
        if not ref:return None
        m['referencia_bibliografica']=copy.deepcopy(ref)
        aviso=self.verificar(valor,m['unidad'],ref)
        return ('Verifica el dato antes de ingresarlo. '+aviso) if aviso else None

    def _procesar(self,texto,omitir_aviso=False):
        n=normalizar(texto)
        if n in ['cancelar','cancela','salir','ayuda','resumen'] and self.estado.startswith(('corregir_','fecha_analisis_')):
            return super()._responder(texto)
        if n=='fecha analisis':
            if not self.borrador or self.estado not in ['menu','otro_parametro']:
                return 'Abre una evaluación desde el menú de parámetros.'
            self.estado='fecha_analisis_parametro'
            return '¿De qué parámetro deseas completar o corregir la fecha de análisis?'
        if self.estado=='fecha_analisis_parametro':
            v=next((v for v in self.borrador['mediciones'] if normalizar(v)==n),None)
            if not v:return 'Selecciona un parámetro de la ficha.'
            self.variable=v;self.estado='fecha_analisis_valor'
            return 'Fecha de análisis (DD/MM/AAAA o hoy):'
        if self.estado=='fecha_analisis_valor':
            fecha=self.ahora().date().isoformat() if n=='hoy' else self.fecha(texto)
            if fecha<self.borrador['fecha_muestreo']:raise ValueError('El análisis no puede preceder al muestreo.')
            self.borrador['mediciones'][self.variable]['fecha_analisis']=fecha
            self.enlazar(self.borrador);self.estado='menu'
            return 'Fecha actualizada en el borrador. Revisa y guarda. '+self.menu()
        if n=='recuperar captura':
            return self.recuperar()
        if self.estado in ['base_referencia','pigmento_referencia','confirmar_rango'] and n in ['ayuda','resumen','cancelar','cancela','salir']:
            return super()._responder(texto)
        if self.estado=='confirmar_rango':
            if n=='corregir':
                self.estado=self.rango_pendiente['estado']
                del self.rango_pendiente
                return 'Ingresa el valor corregido.'
            if n not in ['conservar','confirmar']:
                try:
                    numero(texto)
                except ValueError:
                    return 'Ingresa un nuevo valor numérico, o escribe confirmar para conservar el dato pendiente o corregir para cambiarlo.'
                self.estado=self.rango_pendiente['estado']
                del self.rango_pendiente
                return self._procesar(texto)
            pendiente=self.rango_pendiente
            del self.rango_pendiente
            self.estado=pendiente['estado']
            destino=self.borrador['mediciones'][self.variable] if self.estado.startswith('corregir_') else self.medicion
            destino.setdefault('alertas',[]).append({'valor':pendiente['valor'],'detalle':pendiente['mensaje'],
                'decision':'verificado y confirmado por el usuario','posicion':self.indice_correccion+1 if self.estado.startswith('corregir_') else len(destino['valores'])+1,'fecha':self.ahora().isoformat()})
            return self._procesar(pendiente['texto'],True)
        if n=='corregir medicion':
            if not self.borrador or self.estado not in ['menu','otro_parametro']:
                return 'Abre primero una evaluación y selecciona corregir medicion desde el menú de parámetros.'
            self.estado='corregir_parametro'
            return '¿De qué parámetro deseas corregir una medición?'
        if self.estado=='corregir_parametro':
            v=next((v for v in self.borrador['mediciones'] if normalizar(v)==n),None)
            if not v or not self.borrador['mediciones'][v]['valores']:
                return 'Selecciona un parámetro con valores capturados.'
            self.variable=v;self.estado='corregir_indice'
            return f"Número de medición técnica que deseas corregir (1 a {len(self.borrador['mediciones'][v]['valores'])}):"
        if self.estado=='corregir_indice':
            m=self.borrador['mediciones'][self.variable]
            if not texto.isascii() or not texto.isdigit() or not 1<=int(texto)<=len(m['valores']):
                return 'Índice de medición inválido. Selecciona una posición existente.'
            self.indice_correccion=int(texto)-1;self.estado='corregir_valor_individual'
            return 'Nuevo resultado numérico en '+m['unidad']+':'
        if self.estado in ['valor','corregir_valor_individual']:
            controles=['ayuda','resumen','cancelar','cancela','salir','terminé','termine','fin de la captura','guardar datos','guardar']
            if n not in controles:
                valor=numero(texto)
                m=self.borrador['mediciones'][self.variable] if self.estado.startswith('corregir_') else self.medicion
                aviso_protocolo=self.verificar(valor,m['unidad'],m.get('regla_protocolo'))
                aviso_bibliografico=self.aviso_referencia(valor,m)
                aviso=' '.join(x for x in [aviso_protocolo,aviso_bibliografico] if x)
                if aviso and not omitir_aviso:
                    self.rango_pendiente={'estado':self.estado,'texto':texto,'valor':valor,'mensaje':aviso}
                    self.estado='confirmar_rango'
                    return aviso+' Escribe confirmar (o conservar) si ya verificaste el dato, o escribe directamente un nuevo valor. También puedes escribir corregir. El valor aún no se registra ni avanza el contador.'
                if self.estado=='corregir_valor_individual':
                    self.valor_correccion=valor
                    self.estado='corregir_cero' if valor==0 else 'corregir_motivo'
                    return '¿El cero es real? Sí/no.' if valor==0 else 'Motivo de la corrección (obligatorio):'
        if self.estado=='corregir_cero':
            if n=='no':
                self.estado='corregir_valor_individual';return 'Ingresa el resultado corregido.'
            if n!='si':return 'Responde sí o no.'
            self.estado='corregir_motivo';return 'Motivo de la corrección (obligatorio):'
        if self.estado=='corregir_motivo':
            if not texto:return 'El motivo es obligatorio.'
            self.motivo_correccion=texto;self.estado='confirmar_correccion'
            return f'¿Aplicar la corrección a la medición {self.indice_correccion+1} de {self.variable}? Sí/no.'
        if self.estado=='confirmar_correccion':
            if n=='no':self.estado='menu';return 'Corrección descartada. '+self.menu()
            if n!='si':return 'Responde sí o no.'
            m=self.borrador['mediciones'][self.variable]
            self.enlazar(self.borrador)
            previo=m['valores'][self.indice_correccion]
            m['valores'][self.indice_correccion]=self.valor_correccion
            self.borrador.setdefault('correcciones',[]).append({'medicion_id':m['medicion_ids'][self.indice_correccion],
                'parametro':self.variable,'indice':self.indice_correccion+1,'antes':previo,'despues':self.valor_correccion,
                'motivo':self.motivo_correccion,'fecha':self.ahora().isoformat(),'responsable':self.borrador['responsable']})
            self.estado='menu'
            return 'Medición corregida en el borrador. Las demás se conservaron. Revisa y guarda para confirmar el registro. '+self.menu()
        if self.estado=='unidad_medicion':
            r=self.medicion.get('regla_protocolo')
            if r and n not in ['cancelar','salir','ayuda','resumen']:
                canon=lambda t:normalizar(t).replace('µ','u').replace('μ','u')
                if canon(texto)!=canon(r['unidad']):
                    return 'Unidad incompatible con el protocolo seleccionado. Usa '+r['unidad']+'.'
        if self.estado=='base_referencia':
            opciones={'seca':'biomasa seca','biomasa seca':'biomasa seca',
                      'humeda':'biomasa húmeda','biomasa humeda':'biomasa húmeda','m/v':'m/v'}
            if n not in opciones:return 'Indica la base: seca, húmeda o m/v.'
            self.medicion['base_referencia']=opciones[n]
            self.medicion['contexto']='m/m sobre '+opciones[n] if opciones[n]!='m/v' else 'm/v'
            self.estado='cantidad'
            aviso='Se verificará el intervalo bibliográfico en % de biomasa seca.' if n in ['seca','biomasa seca'] else 'No hay un intervalo bibliográfico comparable para esta base.'
            return aviso+' ¿Cuántas mediciones técnicas ingresarás? Entero mayor que cero.'
        if self.estado=='pigmento_referencia':
            opciones={'clorofila a':'clorofila a','carotenoides':'carotenoides totales',
                      'carotenoides totales':'carotenoides totales','ficocianina':'c-ficocianina',
                      'c-ficocianina':'c-ficocianina','otro':'otro'}
            if n not in opciones:return 'Selecciona clorofila a, carotenoides totales, C-ficocianina u otro.'
            self.medicion['pigmento_referencia']=opciones[n];self.estado='cantidad'
            aviso='Sin intervalo comparable para otro pigmento.' if n=='otro' else 'Se verificará el intervalo del pigmento seleccionado.'
            return aviso+' ¿Cuántas mediciones técnicas ingresarás? Entero mayor que cero.'
        anterior=self.estado
        respuesta=super()._responder(texto)
        if anterior=='unidad_medicion' and self.estado=='cantidad' and self.es_maxima():
            if self.variable in ['proteína','carbohidratos','lípidos'] and self.medicion['unidad']=='%':
                self.estado='base_referencia'
                return '¿El porcentaje corresponde a biomasa seca, biomasa húmeda o masa/volumen? Escribe seca, húmeda o m/v.'
            if self.variable=='pigmentos' and self.medicion['unidad']=='mg/g biomasa seca':
                self.estado='pigmento_referencia'
                return 'Selecciona clorofila a, carotenoides totales, C-ficocianina u otro.'
            if self.variable in ['proteína','carbohidratos','lípidos','pigmentos']:
                respuesta+=' No hay un intervalo bibliográfico comparable para esta unidad; no se convertirá desde biomasa seca.'
        if anterior=='estado_medicion'  and n=='resultado' and self.estado=='unidad_medicion':
            self.medicion['regla_protocolo']=copy.deepcopy(self.protocolos.get(self.variable))
        if anterior=='contexto' and self.estado=='analisis' and self.medicion['unidad']=='%':
            # Porcentaje m/v puede superar 100; no aplicar un máximo genérico.
            if not any(x in normalizar(texto) for x in ['m/m','m/v','masa/masa','masa/volumen']):
                self.medicion['contexto']='';self.estado='contexto'
                return 'Especifica la base del porcentaje: m/m o m/v, y el material de referencia.'
            if any(x in normalizar(texto) for x in ['m/m','masa/masa']) and any(v>100 for v in self.medicion['valores']):
                self.medicion.setdefault('alertas',[]).append({'detalle':'Porcentaje m/m mayor que 100: revisar base o resultado','fecha':self.ahora().isoformat()})
                respuesta='Alerta: un porcentaje m/m mayor que 100 requiere revisar la base o la medición. El valor se conserva para revisión. '+respuesta
        if self.borrador:
            self.enlazar(self.borrador)
        if n=='ayuda':
            respuesta+=' También: corregir medicion y recuperar captura. La recuperación requiere conservar los archivos locales o descargarlos.'
        return respuesta

    def pedir_contexto(self):
        m=self.medicion
        if m.get('base_referencia') or m.get('pigmento_referencia'):
            m['contexto']=('m/m sobre '+m['base_referencia'] if m.get('base_referencia') in ['biomasa seca','biomasa húmeda']
                else 'm/v' if m.get('base_referencia')=='m/v'
                else m.get('pigmento_referencia','')+' por g de biomasa seca')
            self.estado='analisis'
            return 'Fecha del análisis: DD/MM/AAAA, hoy o sin dato.'
        return super().pedir_contexto()

    def menu(self):
        return super().menu()+' También: corregir medicion o fecha analisis.'

    def filas_trazables(self,registro_id):
        r=self.enlazar(self.registros[registro_id]);filas=[]
        for v,m in r['mediciones'].items():
            for i in range(max(1,m['esperadas'])):
                capturado=i<len(m['valores'])
                filas.append({'evaluacion_id':r['id'],'muestra_id':r['muestra_id'],'analisis_id':m['analisis_id'],
                    'medicion_id':m['medicion_ids'][i] if capturado else '', 'unidad_experimental':r['unidad'],
                    'ciclo':r['ciclo'],'muestra':r['muestreo'],'tratamiento':r['tratamiento'],'especie':r['especie'],
                    'fecha_muestreo':r['fecha_muestreo'],'fecha_analisis':m['fecha_analisis'],
                    'fecha_analisis_estado':m['fecha_analisis_estado'],'parametro':v,
                    'repeticion_tecnica':i+1 if m['esperadas'] else '', 'valor':m['valores'][i] if capturado else '',
                    'unidad_medicion':m['unidad'],'estado':m['estado'],'contexto':m['contexto'],
                    'protocolo':json.dumps(m['regla_protocolo'],ensure_ascii=False),
                    'referencia_bibliografica':json.dumps(m.get('referencia_bibliografica'),ensure_ascii=False),
                    'alertas':json.dumps(m['alertas'],ensure_ascii=False),
                    'independencia_estadistica':'No inferida; depende del diseño experimental'})
        return filas

    def exportar_excel(self,registro_id=None):
        from openpyxl import load_workbook
        from openpyxl.worksheet.table import Table,TableStyleInfo
        if registro_id is None and self.registros:
            registro_id=getattr(self,'ultimo_registro_id',None) or max(reversed(self.registros),key=lambda k:self.registros[k]['actualizado_en'])
        ruta=super().exportar_excel(registro_id)
        wb=load_workbook(ruta);ws=wb.create_sheet('Trazabilidad')
        filas=self.filas_trazables(registro_id)
        ws.append(list(filas[0]))
        for f in filas:
            ws.append(list(f.values()))
            for c in ws[ws.max_row]:
                if isinstance(c.value,str):c.data_type='s'
        from openpyxl.utils import get_column_letter
        tabla=Table(displayName='TrazabilidadMediciones',ref=f'A1:{get_column_letter(ws.max_column)}{ws.max_row}')
        tabla.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True);ws.add_table(tabla)
        ws.freeze_panes='F2'
        for col in range(1,ws.max_column+1):ws.column_dimensions[get_column_letter(col)].width=24 if col>4 else 39
        wb.save(ruta);wb.close()
        return ruta

    def exportar_trazabilidad(self):
        filas=[f for rid in self.registros for f in self.filas_trazables(rid)]
        ruta=self.carpeta/'trazabilidad.csv'
        if not filas:raise ValueError('No hay registros guardados.')
        with ruta.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(filas[0]));w.writeheader();w.writerows(filas)
        return ruta

    def crear_respaldo(self):
        self.checkpoint()
        ruta=self.carpeta/'respaldo_completo.zip'
        with zipfile.ZipFile(ruta,'w',zipfile.ZIP_DEFLATED) as z:
            for nombre in ['respaldo.json','borrador_sesion.json']:
                p=self.carpeta/nombre
                if p.exists():z.write(p,nombre)
        return ruta
