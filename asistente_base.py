"""Asistente experimental basado en reglas. Python >=3.10; NLTK."""
import copy
import csv
import json
import math
import re
import unicodedata
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from nltk.tokenize import RegexpTokenizer

ZONA = ZoneInfo('America/Mexico_City')
TOKENIZADOR = RegexpTokenizer(r'\w+')

def normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto.lower().strip())
                   if unicodedata.category(c) != 'Mn')

def intencion(texto):
    frase = ' '.join(TOKENIZADOR.tokenize(normalizar(texto)))
    if frase in {'termine', 'ya termine', 'fin de la captura', 'fin de captura',
                 'guardar datos', 'guardar', 'guarda', 'confirmar'}:
        return 'guardar'
    tokens = set(frase.split())
    reglas = [
        ('ayuda', {'ayuda', 'instrucciones'}),
        ('cancelar', {'cancelar', 'cancela'}),
        ('salir', {'salir', 'adios', 'terminar'}),
        ('resumen', {'resumen', 'revisar', 'muestrame'}),
        ('pendientes', {'pendientes'}),
        ('buscar', {'buscar', 'completar', 'abrir'}),
        ('nuevo', {'nuevo', 'registrar', 'iniciar'}),
        ('cultivos', {'cultivos', 'especies'}),
        ('saludo', {'hola', 'buenas'}),
    ]
    return next((nombre for nombre, palabras in reglas if tokens & palabras), 'desconocida')

CONCENTRACIONES = ['µg/mL', 'mg/mL', '%']
FICHAS = {
    'microalgal': {
        'especies': ['Arthrospira maxima'],
        'variables': {v: CONCENTRACIONES[:] for v in [
            'proteína', 'lípidos', 'carbohidratos', 'pigmentos',
            'peso seco', 'peso húmedo', 'nitrato residual', 'amonio']}
    },
    'vegetal': {
        'especies': ['Brócoli'],
        'variables': {
            'altura': ['cm', 'mm'], 'número de hojas': ['conteo'],
            'longitud de raíz': ['cm', 'mm'], 'peso fresco': ['g', 'mg'],
            'peso seco': ['g', 'mg'], 'pigmentos': CONCENTRACIONES[:],
            'área foliar': ['cm²', 'mm²'], 'diámetro del tallo': ['mm', 'cm'],
            'volumen radicular': ['mL', 'cm³']}
    }
}

def numero(texto):
    if not re.fullmatch(r'\d+(?:[.,]\d+)?', texto.strip()):
        raise ValueError('Ingresa un número no negativo, sin unidad ni separador de miles.')
    valor = float(texto.replace(',', '.'))
    if not math.isfinite(valor):
        raise ValueError('El número debe ser finito.')
    return valor

class Asistente:
    def __init__(self, carpeta='datos_cultivos', reloj=None):
        self.carpeta = Path(carpeta)
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.archivo = self.carpeta / 'respaldo.json'
        self.reloj = reloj or (lambda: datetime.now(ZONA))
        self.registros = {}
        self.historial = []
        self.estado = 'inicio'
        self.borrador = None
        self.cerrado = False
        self.excel_reciente = None
        if self.archivo.exists():
            self.importar(self.archivo)

    def ahora(self):
        return self.reloj().astimezone(ZONA)

    def fecha(self, texto, anterior=False):
        try:
            fecha = datetime.strptime(texto.strip(), '%d/%m/%Y').date()
        except ValueError:
            raise ValueError('Fecha inválida. Usa DD/MM/AAAA.')
        if fecha > self.ahora().date():
            raise ValueError('No se permiten fechas futuras.')
        if anterior and fecha == self.ahora().date():
            raise ValueError('Esa fecha es hoy. Escribe hoy para asignarla automáticamente.')
        return fecha.isoformat()

    def resumen(self, registro=None):
        r = registro if registro is not None else self.borrador
        if not r:
            return 'No hay una captura abierta.'
        def celda(valor):
            return str(valor).replace('|', '\\|').replace('\n', ' ').replace('\r', ' ')
        etiquetas = {'fecha_muestreo':'Fecha de muestreo', 'especie':'Especie', 'unidad':'Unidad',
                     'ciclo':'Ciclo', 'tratamiento':'Tratamiento', 'muestreo':'Muestra',
                     'responsable':'Responsable'}
        encabezado = '\n\n'.join(f"**{etiquetas[k]}:** {celda(r.get(k) or 'Pendiente')}" for k in
            ['fecha_muestreo','especie','unidad','ciclo','tratamiento','muestreo','responsable'])
        filas = ['| Parámetro | Medición técnica | Valor | Unidad | Estado | Contexto | Fecha de análisis |',
                 '|---|---|---:|---|---|---|---|']
        for variable, m in r['mediciones'].items():
            for i in range(max(m['esperadas'], 1)):
                valor = f"{m['valores'][i]:g}" if i < len(m['valores']) else 'Sin ingresar'
                indice = f"{i+1} de {m['esperadas']}" if m['esperadas'] else 'Por definir'
                filas.append('| ' + ' | '.join(celda(v) for v in [variable,indice,valor,m['unidad'] or '—',
                    m['estado'],m['contexto'] or '—',m['fecha_analisis'] or '—']) + ' |')
        return encabezado + '\n\n' + '\n'.join(filas)

    def cerrar_captura(self):
        if not self.borrador:
            return 'No hay una captura abierta para guardar.'
        requeridos = ['fecha_muestreo','tipo','especie','unidad','tratamiento','ciclo',
                      'muestreo','responsable']
        if any(not self.borrador.get(k) for k in requeridos):
            return 'Completa los datos de identificación solicitados antes de cerrar la captura.'
        if self.estado in {'unidad_medicion','cantidad','valor','cero','contexto','analisis'}:
            self.estado_antes_parcial = self.estado
            self.estado = 'confirmar_parcial'
        if self.estado == 'confirmar_parcial':
            faltan = max(self.medicion['esperadas'] - len(self.medicion['valores']), 0)
            return (f"Análisis incompleto: {self.variable}. Capturadas: {len(self.medicion['valores'])}; faltan: {faltan}. "
                    'También puede faltar contexto o fecha del análisis. Escribe continuar para retomarlo '
                    'o pendiente para conservar lo capturado y pasar al cierre.')
        if self.estado != 'confirmar_guardado':
            self.estado_antes_guardar = self.estado
        self.estado = 'confirmar_guardado'
        return self.resumen() + '\n\n¿Confirmas guardar? Sí/no. Los campos sin resultado conservarán su estado.'

    def preguntar_valor(self):
        self.estado = 'valor'
        return (f"Ingresa la medición {len(self.medicion['valores'])+1} de {self.medicion['esperadas']} "
                f"de {self.variable} en {self.medicion['unidad']} (solo número):")

    def aceptar_valor(self, valor):
        self.medicion['valores'].append(valor)
        if len(self.medicion['valores']) < self.medicion['esperadas']:
            return self.preguntar_valor()
        return self.pedir_contexto()

    def otro_parametro(self):
        self.estado = 'otro_parametro'
        return '¿Deseas ingresar resultados de otro parámetro de esta muestra? Sí/no.'

    def menu(self):
        return ('Escribe una variable para capturar o corregir su resultado: '
                + ', '.join(FICHAS[self.borrador['tipo']]['variables'])
                + '. También: resumen, corregir datos, guardar o cancelar.')

    def lista(self):
        return '\n'.join(f"{r['id']} | {r['fecha_muestreo']} | {r['unidad']} | ciclo {r['ciclo'] or 'por definir'} | muestra {r['muestreo']}"
                         for r in self.registros.values()) or 'No hay registros guardados.'

    def responder(self, texto):
        self.excel_reciente = None
        try:
            return self._responder(texto.strip())
        except ValueError as error:
            return str(error)

    def _responder(self, texto):
        n = normalizar(texto)
        if n in {'descargar excel', 'exportar excel'}:
            if self.borrador:
                return 'Guarda o cancela primero la captura abierta para descargar su tabla final.'
            self.excel_reciente = self.exportar_excel()
            return 'Excel generado con la tabla de la última evaluación guardada.'
        intent = intencion(texto)
        if self.estado == 'confirmar_cancelacion':
            if n == 'si':
                self.borrador = None
                self.estado = 'inicio'
                return 'Captura descartada. Los registros guardados se conservan.'
            if n == 'no':
                self.estado = self.estado_previo
                return 'Continuamos la captura. Repite tu respuesta pendiente.'
            return 'Responde sí o no.'
        if intent == 'guardar':
            return self.cerrar_captura()
        if self.estado in {'valor','cantidad'}:
            # Aquí el texto libre nunca se interpreta como una intención.
            # Solo se permiten comandos exactos de control, aparte del cierre.
            controles = {'ayuda','cancelar','cancela','resumen','revisar','salir'}
            if n not in controles:
                numero(texto)  # Rechaza letras, frases, unidades y vacíos antes del enrutamiento.
                intent = 'desconocida'
        if intent == 'ayuda':
            return ('Comandos: nuevo, buscar, pendientes, cultivos, resumen, guardar, cancelar, salir. '
                    'Para cerrar la captura: terminé, fin de la captura o guardar datos. '
                    'Durante la captura responde al campo solicitado. En el menú, escribe una variable '
                    'o corregir datos. Se admiten coma y punto decimal. Sin sensores ni predicciones.')
        if intent == 'saludo':
            return 'Hola. Escribe nuevo para capturar o buscar para completar una evaluación.'
        if intent == 'cultivos':
            return 'Configurados: ' + '; '.join(k + ': ' + ', '.join(v['especies']) for k,v in FICHAS.items())
        if intent == 'cancelar':
            if not self.borrador:
                return 'No hay captura abierta.'
            self.estado_previo = self.estado
            self.estado = 'confirmar_cancelacion'
            return '¿Confirmas descartar los cambios sin guardar? Sí/no.'
        if intent == 'salir':
            if self.borrador:
                return 'Hay cambios sin guardar. Continúa, guarda desde el menú o cancela antes de salir.'
            self.cerrado = True
            return 'Sesión terminada. Descarga tu respaldo antes de cerrar Colab.'
        if intent == 'resumen':
            return self.resumen()
        if self.estado == 'inicio':
            if intent == 'nuevo':
                self.borrador = {'id': str(uuid.uuid4()), 'mediciones': {}}
                self.estado = 'fecha'
                return '¿Las mediciones son de hoy o de una fecha anterior? Escribe hoy o DD/MM/AAAA.'
            if intent == 'buscar':
                self.estado = 'buscar_fecha'
                return 'Fecha del muestreo que buscas (DD/MM/AAAA):'
            if intent == 'pendientes':
                return '\n'.join(f"{r['id']} | {r['unidad']} | ciclo {r['ciclo'] or 'por definir'} | muestra {r['muestreo']} | {r['fecha_muestreo']}: " + ', '.join(
                    v for v,m in r['mediciones'].items() if m['estado'] == 'pendiente de resultado')
                    for r in self.registros.values() if any(m['estado'] == 'pendiente de resultado'
                        for m in r['mediciones'].values())) or 'No hay resultados pendientes.'
            return 'No reconocí la solicitud. Escribe nuevo, buscar, pendientes o ayuda.'
        if self.estado == 'buscar_fecha':
            self.fecha_buscada = self.fecha(texto)
            self.estado = 'buscar_unidad'
            return 'Identificador de la unidad experimental:'
        if self.estado == 'buscar_unidad':
            self.candidatos = [r for r in self.registros.values()
                if r['fecha_muestreo'] == self.fecha_buscada and normalizar(r['unidad']) == n]
            if not self.candidatos:
                self.estado = 'inicio'
                return 'No encontré esa evaluación. Escribe buscar para intentar de nuevo.'
            self.estado = 'seleccionar_registro'
            return '\n'.join(f"{i+1}. {r['especie']} | ciclo {r['ciclo'] or 'por definir'} | muestra {r['muestreo']} | {r['id']}"
                             for i,r in enumerate(self.candidatos)) + '\nSelecciona el número de evaluación:'
        if self.estado == 'seleccionar_registro':
            if not texto.isdigit() or not 1 <= int(texto) <= len(self.candidatos):
                return 'Selecciona uno de los números mostrados.'
            self.borrador = copy.deepcopy(self.candidatos[int(texto)-1])
            self.estado = 'menu'
            return 'Evaluación abierta. ' + self.menu()
        if self.estado == 'fecha':
            self.borrador['fecha_muestreo'] = self.ahora().date().isoformat() if n == 'hoy' else self.fecha(texto, True)
            self.estado = 'tipo'
            return 'Tipo: microalgal o vegetal.'
        if self.estado == 'tipo':
            if n not in FICHAS:
                return 'Selecciona microalgal o vegetal.'
            self.borrador['tipo'] = n
            self.estado = 'especie'
            if n == 'microalgal':
                return 'Por ahora trabajamos con Arthrospira maxima, pero puedes ingresar otra especie. ¿Cuál es la especie?'
            return 'Por ahora trabajamos con brócoli, pero puedes ingresar otro cultivo. ¿Cuál es la especie?'
        if self.estado == 'especie':
            if n in ['a. maxima', 'a maxima']:
                n = 'arthrospira maxima'
            if not texto or len(texto)>120 or not any(c.isalpha() for c in texto) or any(ord(c)<32 for c in texto):
                return 'Ingresa un nombre de especie válido (de 1 a 120 caracteres).'
            conocidas = FICHAS[self.borrador['tipo']]['especies'] + [r['especie'] for r in self.registros.values() if r['tipo']==self.borrador['tipo']]
            especie = next((e for e in conocidas if normalizar(e) == n), texto.strip())
            self.borrador['especie'] = especie
            self.borrador['mediciones'] = {v: {'estado':'pendiente de resultado', 'valores':[], 'esperadas':0,
                'unidad':'', 'contexto':'', 'fecha_analisis':''} for v in FICHAS[self.borrador['tipo']]['variables']}
            self.estado = 'unidad'
            return 'Identificador de unidad experimental (ejemplo FBR-01 o M-01):'
        if self.estado == 'unidad':
            if not texto:
                return 'El identificador es obligatorio.'
            self.borrador['unidad'] = texto
            previos = [r for r in self.registros.values() if normalizar(r['unidad']) == n]
            if previos:
                ultimo = previos[-1]
                if (ultimo['especie'], ultimo['tipo']) != (self.borrador['especie'], self.borrador['tipo']):
                    return 'Ese identificador pertenece a otra especie. Usa un identificador diferente.'
            self.estado = 'ciclo'
            return 'Ciclo del cultivo o ensayo (entero mayor que cero):'
        if self.estado in ['tratamiento','ciclo','muestreo','responsable']:
            campo = self.estado
            if not texto:
                return 'Este campo es obligatorio. Escribe un valor.'
            if campo == 'ciclo' and (not texto.isascii() or not texto.isdigit() or int(texto) < 1):
                return 'El ciclo debe ser un entero mayor que cero.'
            self.borrador[campo] = str(int(texto)) if campo == 'ciclo' else texto
            siguiente = {'ciclo':('tratamiento','Tratamiento de este ciclo:'),
                'tratamiento':('muestreo','Identificador de muestra (ejemplo M-01):'),
                'muestreo':('responsable','Responsable de la captura:'),
                'responsable':('menu','')}
            self.estado, mensaje = siguiente[campo]
            return mensaje or self.menu()
        if self.estado == 'corregir_campo':
            campos = ['fecha_muestreo','unidad','tratamiento','ciclo','muestreo','responsable']
            if n not in campos:
                return 'Escribe uno de estos campos: ' + ', '.join(campos)
            self.campo = n
            self.estado = 'corregir_valor'
            return 'Nuevo valor (fecha: hoy o DD/MM/AAAA):'
        if self.estado == 'corregir_valor':
            if not texto:
                return 'El valor no puede estar vacío.'
            valor = texto
            if self.campo == 'fecha_muestreo':
                valor = self.ahora().date().isoformat() if n == 'hoy' else self.fecha(texto, True)
            if self.campo == 'ciclo' and (not texto.isdigit() or int(texto) < 1):
                return 'El ciclo debe ser un entero mayor que cero.'
            self.borrador[self.campo] = str(int(valor)) if self.campo == 'ciclo' else valor
            self.estado = 'menu'
            return 'Campo actualizado en el borrador. ' + self.menu()
        if self.estado == 'menu':
            if n == 'corregir datos':
                self.estado = 'corregir_campo'
                return 'Campo: fecha_muestreo, unidad, tratamiento, ciclo, muestreo (muestra), responsable.'
            variable = next((v for v in self.borrador['mediciones'] if normalizar(v) == n), None)
            if not variable:
                return self.menu()
            self.variable = variable
            self.estado = 'estado_medicion'
            return ('Escribe continuar para completar un análisis pendiente, resultado para una nueva serie '
                    '(reemplaza la anterior al guardar), pendiente o no medido.')
        if self.estado == 'otro_parametro':
            if n == 'si':
                self.estado = 'menu'
                return self.menu()
            if n == 'no':
                return self.cerrar_captura()
            return 'Responde sí para otro parámetro o no para cerrar la captura.'
        if self.estado == 'confirmar_parcial':
            if n == 'continuar':
                self.estado = self.estado_antes_parcial
                return self.preguntar_valor() if self.estado == 'valor' else 'Continúa con la respuesta pendiente.'
            if n == 'pendiente':
                self.medicion['estado'] = 'pendiente de resultado'
                self.borrador['mediciones'][self.variable] = copy.deepcopy(self.medicion)
                self.estado = 'menu'
                return self.cerrar_captura()
            return 'Escribe continuar o pendiente.'
        if self.estado == 'confirmar_guardado':
            if n == 'no':
                self.estado = getattr(self, 'estado_antes_guardar', 'menu')
                return self.menu() if self.estado == 'menu' else 'Continuamos donde estabas. Ingresa la respuesta pendiente o escribe cancelar.'
            if n != 'si':
                return 'Responde sí o no.'
            return self.guardar()
        if self.estado == 'estado_medicion':
            if n == 'continuar':
                self.medicion = copy.deepcopy(self.borrador['mediciones'][self.variable])
                if self.medicion['estado'] == 'registrado':
                    return 'La serie ya está completa. Escribe resultado para reemplazarla o terminé para revisar.'
                if not self.medicion['unidad']:
                    self.estado = 'unidad_medicion'
                    return 'Unidad: ' + ', '.join(FICHAS[self.borrador['tipo']]['variables'][self.variable])
                if not self.medicion['esperadas']:
                    self.estado = 'cantidad'
                    return '¿Cuántas mediciones técnicas ingresarás? Entero mayor que cero.'
                if len(self.medicion['valores']) < self.medicion['esperadas']:
                    return self.preguntar_valor()
                return self.pedir_contexto()
            if n in ['pendiente', 'no medido']:
                if self.borrador['mediciones'][self.variable]['valores']:
                    return 'Existen valores. Usa continuar para completar o resultado para reemplazar la serie.'
                self.borrador['mediciones'][self.variable] = {'estado': 'pendiente de resultado' if n=='pendiente' else n,
                    'valores':[],'esperadas':0,'unidad':'','contexto':'','fecha_analisis':''}
                return self.otro_parametro()
            if n != 'resultado':
                return 'Escribe resultado, continuar, pendiente o no medido.'
            self.medicion = {'estado':'pendiente de resultado','valores':[],'esperadas':0,'unidad':'','contexto':'','fecha_analisis':''}
            self.estado = 'unidad_medicion'
            return 'Unidad: ' + ', '.join(FICHAS[self.borrador['tipo']]['variables'][self.variable])
        if self.estado == 'unidad_medicion':
            canon = lambda s: normalizar(s).replace('µ','u').replace('μ','u').replace('²','2').replace('³','3')
            unidad = next((u for u in FICHAS[self.borrador['tipo']]['variables'][self.variable] if canon(u)==canon(texto)), None)
            if not unidad:
                return 'Unidad no válida. Opciones: ' + ', '.join(FICHAS[self.borrador['tipo']]['variables'][self.variable])
            self.medicion['unidad'] = unidad
            self.estado = 'cantidad'
            return '¿Cuántas mediciones técnicas ingresarás? Entero mayor que cero.'
        if self.estado == 'cantidad':
            if not texto.isascii() or not texto.isdigit() or int(texto) < 1:
                return 'El número de mediciones debe ser un entero mayor que cero.'
            self.medicion['esperadas'] = int(texto)
            return self.preguntar_valor()
        if self.estado == 'valor':
            valor = numero(texto)
            if self.variable == 'número de hojas' and not valor.is_integer():
                return 'El número de hojas debe ser entero.'
            if valor == 0:
                self.estado = 'cero'
                return '¿El cero es un resultado real? Sí/no.'
            return self.aceptar_valor(valor)
        if self.estado == 'cero':
            if n == 'si':
                return self.aceptar_valor(0.0)
            if n == 'no':
                return self.preguntar_valor()
            return 'Responde sí o no.'
        if self.estado == 'contexto':
            if not texto or n in ['no se','ninguno','ninguna']:
                return 'Especifica el contexto solicitado; no puede quedar vacío.'
            self.medicion['contexto'] = texto
            self.estado = 'analisis'
            return 'Fecha del análisis: DD/MM/AAAA, hoy o sin dato.'
        if self.estado == 'analisis':
            fecha = '' if n=='sin dato' else (self.ahora().date().isoformat() if n=='hoy' else self.fecha(texto))
            if fecha and fecha < self.borrador['fecha_muestreo']:
                return 'La fecha del análisis no puede preceder al muestreo.'
            self.medicion['fecha_analisis'] = fecha
            self.medicion['estado'] = 'registrado'
            self.borrador['mediciones'][self.variable] = copy.deepcopy(self.medicion)
            return 'Serie agregada al borrador. ' + self.otro_parametro()
        return 'No reconocí esa respuesta. Escribe ayuda.'

    def pedir_contexto(self):
        requisitos = []
        if self.medicion['unidad'] == '%':
            requisitos.append('base del porcentaje: m/m sobre biomasa seca, m/m sobre biomasa húmeda, m/v u otra base explícita')
        if self.variable == 'pigmentos':
            requisitos.append('pigmento medido y medio de referencia (por ejemplo extracto)')
        if self.borrador['tipo'] == 'vegetal' and self.variable in ['peso fresco','peso seco','pigmentos']:
            requisitos.append('órgano o tejido evaluado')
        if self.variable == 'área foliar':
            requisitos.append('área de una hoja o total por planta')
        if self.borrador['tipo'] == 'microalgal' and self.medicion['unidad'] != '%':
            requisitos.append('medio de referencia: cultivo, suspensión o extracto; para nitrato/amonio indica si se expresa como ion o como N')
        if requisitos:
            self.estado = 'contexto'
            return 'Especifica en una respuesta: ' + '; '.join(requisitos) + '.'
        self.estado = 'analisis'
        return 'Fecha del análisis: DD/MM/AAAA, hoy o sin dato.'

    def guardar(self):
        r = copy.deepcopy(self.borrador)
        r.setdefault('repeticion_legacy', '')
        for m in r['mediciones'].values():
            if m['fecha_analisis'] and m['fecha_analisis'] < r['fecha_muestreo']:
                self.estado = 'menu'
                return 'La fecha de muestreo corregida supera la fecha de algún análisis. Corrige las fechas antes de guardar.'
        for previo in self.registros.values():
            if previo['id'] != r['id'] and normalizar(previo['unidad']) == normalizar(r['unidad']) and previo['especie'] != r['especie']:
                self.estado = 'menu'
                return 'La unidad pertenece a otra especie. Corrige su identificador.'
        clave = lambda x: (normalizar(x['unidad']),x['ciclo'],x['fecha_muestreo'],normalizar(x['muestreo']))
        for previo in self.registros.values():
            if previo['id'] != r['id'] and clave(previo) == clave(r):
                self.estado = 'menu'
                return ('Ya existe esa unidad, ciclo, fecha y muestra. Cancela este borrador y usa buscar para completarlo, '
                        'o corrige el identificador de muestreo si es otra medición. No se sobrescribió nada.')
        anterior = copy.deepcopy(self.registros.get(r['id']))
        r['creado_en'] = anterior['creado_en'] if anterior else self.ahora().isoformat()
        r['actualizado_en'] = self.ahora().isoformat()
        nuevos = copy.deepcopy(self.registros)
        nuevos[r['id']] = r
        historial = self.historial + [{'fecha':self.ahora().isoformat(), 'id':r['id'],
                                      'antes':anterior, 'despues':copy.deepcopy(r)}]
        self.persistir(nuevos, historial)
        self.registros, self.historial = nuevos, historial
        self.ultimo_registro_id = r['id']
        self.borrador = None
        self.estado = 'inicio'
        try:
            self.excel_reciente = self.exportar_excel(r['id'])
            aviso = 'Excel generado para descargar.'
        except (ImportError, OSError) as error:
            aviso = f'Los datos están guardados, pero no se pudo generar Excel: {error}. Puedes reintentar con descargar excel.'
        return f"Registro guardado: {r['id']}. {aviso} Descarga el respaldo al terminar la sesión.\n\n" + self.resumen(r)

    def exportar_excel(self, registro_id=None):
        """Genera el XLSX de una evaluación guardada para descargar desde Colab."""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.worksheet.table import Table, TableStyleInfo
        if not self.registros:
            raise ValueError('No hay evaluaciones guardadas para exportar.')
        if registro_id is None:
            registro_id = getattr(self,'ultimo_registro_id',None)
            if registro_id not in self.registros:
                registro_id = max(reversed(self.registros), key=lambda k:self.registros[k]['actualizado_en'])
        r = self.registros[registro_id]
        wb = Workbook()
        ws = wb.active
        ws.title = 'Resultados'
        def escribir(fila, columna, valor):
            c = ws.cell(fila, columna, valor)
            if isinstance(valor, str):
                c.data_type = 's'  # El texto del usuario nunca se interpreta como fórmula.
            return c
        ws.merge_cells('A1:G1')
        escribir(1,1,'Resultados del cultivo')
        ws['A1'].font = Font(size=18, bold=True, color='FFFFFF')
        ws['A1'].fill = PatternFill('solid',fgColor='174E45')
        ws.row_dimensions[1].height = 32
        metadatos = [('Fecha de muestreo',r['fecha_muestreo']),('Especie',r['especie']),
                    ('Unidad',r['unidad']),('Ciclo',r['ciclo']),('Muestra',r['muestreo']),
                    ('Tratamiento',r['tratamiento']),('Responsable',r['responsable'])]
        for fila,(label,valor) in enumerate(metadatos,3):
            escribir(fila,1,label).font = Font(bold=True,color='174E45')
            ws.merge_cells(start_row=fila,start_column=2,end_row=fila,end_column=7)
            celda=escribir(fila,2,datetime.fromisoformat(valor) if fila==3 else valor)
            if fila==3:
                celda.number_format='dd/mm/yyyy'
            celda.alignment=Alignment(wrap_text=True,vertical='center')
            ws.row_dimensions[fila].height=30
        cabeceras=['Parámetro','Medición técnica','Valor','Unidad','Estado','Contexto','Fecha de análisis']
        for col,valor in enumerate(cabeceras,1):
            escribir(11,col,valor)
        fila=12
        for variable,m in r['mediciones'].items():
            for i in range(max(m['esperadas'],1)):
                valor=m['valores'][i] if i<len(m['valores']) else 'Sin ingresar'
                indice=f"{i+1} de {m['esperadas']}" if m['esperadas'] else 'Por definir'
                fecha=datetime.fromisoformat(m['fecha_analisis']) if m['fecha_analisis'] else '—'
                datos=[variable,indice,valor,m['unidad'] or '—',m['estado'],m['contexto'] or '—',fecha]
                for col,dato in enumerate(datos,1):
                    escribir(fila,col,dato).alignment=Alignment(wrap_text=True,vertical='top')
                ws.cell(fila,3).number_format='0.###############'
                ws.cell(fila,7).number_format='dd/mm/yyyy'
                ws.row_dimensions[fila].height=max(32,15*((len(m['contexto'])//44)+1))
                fila+=1
        tabla=Table(displayName='ResultadosCultivo',ref=f'A11:G{fila-1}')
        tabla.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True)
        ws.add_table(tabla)
        for col,ancho in zip('ABCDEFG',[24,20,18,14,30,48,23]):
            ws.column_dimensions[col].width=ancho
        ws.row_dimensions[11].height=30
        ws.freeze_panes='C12'
        ws.sheet_view.showGridLines=False
        ws.print_title_rows='11:11'
        ws.print_options.horizontalCentered=True
        ws.page_setup.orientation='landscape'
        ws.page_setup.paperSize=ws.PAPERSIZE_A3
        ws.page_setup.fitToWidth=1
        ws.page_setup.fitToHeight=0
        ws.print_area=f'A1:G{fila-1}'
        ruta=self.carpeta / f"resultados_{r['fecha_muestreo']}_{r['id']}.xlsx"
        temporal=ruta.with_suffix('.tmp.xlsx')
        wb.save(temporal)
        temporal.replace(ruta)
        return ruta

    def persistir(self, registros, historial):
        temporal = self.archivo.with_suffix('.tmp')
        temporal.write_text(json.dumps({'version':2,'registros':registros,'historial':historial},
                                      ensure_ascii=False, indent=2), encoding='utf-8')
        temporal.replace(self.archivo)

    def exportar_csv(self):
        ruta = self.carpeta / 'mediciones.csv'
        meta = ['id','fecha_muestreo','tipo','especie','unidad','ciclo','tratamiento','muestreo',
                'responsable','creado_en','actualizado_en','repeticion_legacy']
        campos = meta + ['variable','estado','esperadas','repeticion_tecnica','valor',
                         'unidad_medicion','contexto','fecha_analisis']
        with ruta.open('w', newline='', encoding='utf-8-sig') as archivo:
            writer = csv.DictWriter(archivo, fieldnames=campos)
            writer.writeheader()
            for r in self.registros.values():
                for variable,m in r['mediciones'].items():
                    for i in range(max(m['esperadas'], 1)):
                        fila = {k:r.get(k,'') for k in meta}
                        fila.update(variable=variable, estado=m['estado'], esperadas=m['esperadas'],
                            repeticion_tecnica=i+1 if m['esperadas'] else '',
                            valor=m['valores'][i] if i<len(m['valores']) else '',
                            unidad_medicion=m['unidad'],contexto=m['contexto'],fecha_analisis=m['fecha_analisis'])
                        writer.writerow(fila)
        return ruta

    @staticmethod
    def migrar_registro(r):
        r = copy.deepcopy(r)
        r.setdefault('ciclo', '')  # Nunca reinterpretar repetición antigua como ciclo.
        r.setdefault('repeticion_legacy', r.pop('repeticion', ''))
        for m in r['mediciones'].values():
            if 'valores' not in m:
                valor = m.pop('valor', None)
                m['valores'] = [] if valor is None else [valor]
                m['esperadas'] = len(m['valores'])
        return r

    def importar(self, ruta):
        """Restauración completa, con migración explícita del esquema antiguo."""
        if self.borrador:
            raise ValueError('Guarda o cancela la captura antes de importar.')
        datos = json.loads(Path(ruta).read_text(encoding='utf-8'))
        if datos.get('version') not in [1,2] or not isinstance(datos.get('registros'),dict) or not isinstance(datos.get('historial'),list):
            raise ValueError('Respaldo incompatible.')
        registros = {key:self.migrar_registro(r) for key,r in datos['registros'].items()}
        claves = set()
        for key,r in registros.items():
            if r.get('id')!=key or r.get('tipo') not in FICHAS or not isinstance(r.get('especie'),str) or not r['especie'].strip():
                raise ValueError('Registro incompatible.')
            for campo in ['fecha_muestreo','unidad','tratamiento','ciclo','muestreo','responsable','creado_en','actualizado_en']:
                if campo not in r:
                    raise ValueError('Respaldo incompleto: falta '+campo)
            if r['ciclo'] and (not str(r['ciclo']).isascii() or not str(r['ciclo']).isdigit() or int(r['ciclo'])<1):
                raise ValueError('Ciclo inválido.')
            r['ciclo'] = str(int(r['ciclo'])) if r['ciclo'] else ''
            clave = (normalizar(r['unidad']),r['ciclo'],r['fecha_muestreo'],normalizar(r['muestreo']))
            if clave in claves:
                raise ValueError('Evaluaciones duplicadas.')
            claves.add(clave)
            if set(r.get('mediciones',{})) != set(FICHAS[r['tipo']]['variables']):
                raise ValueError('Ficha incompatible.')
            for variable,m in r['mediciones'].items():
                if m.get('estado') not in ['registrado','pendiente de resultado','no medido']:
                    raise ValueError('Estado inválido.')
                if type(m.get('esperadas')) is not int or m['esperadas']<0 or not isinstance(m.get('valores'),list) or len(m['valores'])>m['esperadas']:
                    raise ValueError('Cantidad de mediciones incompatible.')
                for valor in m['valores']:
                    if type(valor) not in [int,float] or not math.isfinite(valor) or valor<0:
                        raise ValueError('Resultado numérico inválido.')
                    if variable=='número de hojas' and not float(valor).is_integer():
                        raise ValueError('Conteo no entero.')
                if m['estado']=='registrado' and (not m['esperadas'] or len(m['valores'])!=m['esperadas']):
                    raise ValueError('Una serie registrada debe estar completa.')
                if m['estado']=='no medido' and (m['valores'] or m['esperadas']):
                    raise ValueError('No medido no puede contener una serie.')
                if (m['unidad'] or m['valores']) and m['unidad'] not in FICHAS[r['tipo']]['variables'][variable]:
                    raise ValueError('Unidad incompatible.')
        # Leer la carpeta actual no reescribe registros experimentales existentes.
        if Path(ruta).resolve() != self.archivo.resolve():
            self.persistir(registros, datos['historial'])
        self.registros,self.historial = registros,datos['historial']

    def importar_csv(self, ruta):
        if self.borrador:
            raise ValueError('Guarda o cancela la captura antes de importar.')
        nuevos = {}
        con_indices = {}
        with Path(ruta).open(encoding='utf-8-sig',newline='') as archivo:
            reader = csv.DictReader(archivo)
            antiguo = 'esperadas' not in (reader.fieldnames or [])
            for fila in reader:
                rid = fila['id']
                meta = {k:fila[k] for k in ['id','fecha_muestreo','tipo','especie','unidad','tratamiento',
                    'muestreo','responsable','creado_en','actualizado_en']}
                meta['ciclo'] = fila.get('ciclo','')
                meta['repeticion_legacy'] = fila.get('repeticion_legacy',fila.get('repeticion',''))
                if rid not in nuevos:
                    nuevos[rid] = dict(meta,mediciones={})
                elif any(nuevos[rid][k]!=v for k,v in meta.items()):
                    raise ValueError('Metadatos inconsistentes.')
                variable = fila['variable']
                esperado = (1 if fila['valor'] else 0) if antiguo else int(fila['esperadas'])
                m = {'estado':fila['estado'],'esperadas':esperado,'valores':[],
                     'unidad':fila['unidad_medicion'],'contexto':fila['contexto'],'fecha_analisis':fila['fecha_analisis']}
                clave = (rid,variable)
                if variable not in nuevos[rid]['mediciones']:
                    nuevos[rid]['mediciones'][variable] = m
                    con_indices[clave] = {}
                elif nuevos[rid]['mediciones'][variable]!=m:
                    raise ValueError('Metadatos del análisis inconsistentes.')
                indice = (1 if esperado else 0) if antiguo else int(fila['repeticion_tecnica'] or 0)
                if indice in con_indices[clave]:
                    raise ValueError('Repetición técnica duplicada.')
                con_indices[clave][indice] = numero(fila['valor']) if fila['valor'] else None
        if not nuevos:
            raise ValueError('CSV vacío.')
        for (rid,var),indices in con_indices.items():
            m=nuevos[rid]['mediciones'][var]
            if set(indices)!= (set(range(1,m['esperadas']+1)) if m['esperadas'] else {0}):
                raise ValueError('Faltan filas o hay índices inválidos en el CSV.')
            faltante=False
            for i in sorted(indices):
                if indices[i] is None:
                    faltante=True
                elif faltante:
                    raise ValueError('La serie contiene un hueco intermedio.')
                else:
                    m['valores'].append(indices[i])
        combinados=copy.deepcopy(self.registros)
        historial=copy.deepcopy(self.historial)
        for rid,r in nuevos.items():
            r = self.migrar_registro(r)
            if rid in combinados:
                if combinados[rid]!=r:
                    raise ValueError('Conflicto: ID con datos diferentes. No se importó nada.')
                continue
            combinados[rid]=r
            historial.append({'fecha':self.ahora().isoformat(),'id':rid,'antes':None,'despues':copy.deepcopy(r),
                              'origen':'importación CSV; historial previo no incluido'})
        import tempfile
        with tempfile.TemporaryDirectory() as temporal:
            respaldo=Path(temporal)/'validar.json'
            respaldo.write_text(json.dumps({'version':2,'registros':combinados,'historial':historial}),encoding='utf-8')
            self.importar(respaldo)
        return 'CSV importado. Los registros antiguos requieren definir su ciclo antes de guardar cambios.'

def conversar(bot):
    print('Asistente: Hola. Escribe nuevo, buscar o ayuda.')
    while not bot.cerrado:
        entrada = input('Usuario: ')
        respuesta = bot.responder(entrada)
        try:
            from IPython import get_ipython
            from IPython.display import display, Markdown
            if get_ipython() is not None and '| Parámetro |' in respuesta:
                display(Markdown(respuesta))
            else:
                print('Asistente:', respuesta)
        except ImportError:
            print('Asistente:', respuesta)
        if bot.excel_reciente:
            try:
                from google.colab import files
                files.download(str(bot.excel_reciente))
            except ImportError:
                print('Excel disponible:', bot.excel_reciente.resolve())
            except Exception as error:
                print('Excel generado. La descarga no se inició:',error,
                      'Puedes reintentar con descargar excel o usar el panel de archivos de Colab.')
