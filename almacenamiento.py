"""Persistencia local recuperable y Excel integral; conserva el formato del Avance 2.

DATA_DIR debe residir en /workspaces en Codespaces. La clave opaca se guarda
solo en el navegador/descarga del usuario; el servidor usa su hash como carpeta.
"""
import io
import json
import re
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

TOKEN = re.compile(r'[A-Za-z0-9_-]{43}')

def clave_valida(value):
    return isinstance(value, str) and TOKEN.fullmatch(value) is not None

def sesion_existente(carpeta):
    return (carpeta / 'sesion.json').is_file() or (carpeta / 'respaldo.json').is_file()

def marcar_sesion(carpeta):
    path = carpeta / 'sesion.json'
    if not path.exists():
        path.write_text('{"version": 1, "almacenamiento": "directorio_persistente"}', encoding='utf-8')
        path.chmod(0o600)

def valor_excel(value):
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return value

def excel_integral(bot):
    """Una fila por resultado técnico; también incluye parámetros sin resultado.

    Columnas dinámicas conservan metadatos y extensiones del protocolo. No se
    promedian ni convierten unidades. JSON anidado se conserva como texto.
    """
    bot.actualizar_ids()
    hojas = {'Microalgal': [], 'Vegetal': [], 'Análisis visual': []}
    for rid, registro in bot.base.registros.items():
        meta = {k: v for k, v in registro.items() if k != 'mediciones'}
        meta['id_corto'] = bot.ids_cortos[rid]
        for variable, medicion in registro['mediciones'].items():
            for i in range(max(medicion.get('esperadas', 0), len(medicion.get('valores', [])), 1)):
                fila = dict(meta, parametro=variable,
                            repeticion_tecnica=i+1 if medicion.get('esperadas') else None,
                            valor=medicion['valores'][i] if i < len(medicion['valores']) else None)
                # Prefijo evita colisiones: unidad experimental != unidad de medición.
                fila.update({'medicion_' + k: v for k, v in medicion.items() if k != 'valores'})
                hojas['Microalgal' if registro['tipo'] == 'microalgal' else 'Vegetal'].append(fila)
    for registro in bot.registros_visuales:
        fila = dict(registro, id_corto=bot.ids_cortos.get(registro.get('muestra_id'), ''))
        hojas['Análisis visual'].append(fila)
    principales = ['id_corto', 'id', 'tipo', 'especie', 'unidad', 'ciclo', 'tratamiento',
                   'muestreo', 'fecha_muestreo', 'responsable', 'parametro', 'repeticion_tecnica',
                   'valor', 'medicion_unidad', 'medicion_estado', 'medicion_contexto', 'medicion_fecha_analisis']
    visuales = ['id_corto', 'id', 'muestra_id', 'especie', 'muestra', 'categoria',
                'puntuacion_softmax', 'fecha_clasificacion', 'modelo_sha256', 'imagen_sha256']
    libro = Workbook(); libro.remove(libro.active)
    for nombre, filas in hojas.items():
        hoja = libro.create_sheet(nombre)
        columnas = list(visuales if nombre == 'Análisis visual' else principales)
        columnas += sorted({k for fila in filas for k in fila} - set(columnas))
        hoja.append(columnas)
        for fila in filas:
            valores = [valor_excel(fila.get(k)) for k in columnas]
            if any(isinstance(v, str) and len(v) > 32767 for v in valores):
                raise ValueError('Un campo supera el límite de Excel. Usa el respaldo JSON para conservarlo completo.')
            hoja.append(valores)
        for fila in hoja:
            for celda in fila:
                if isinstance(celda.value, str):
                    # Evita fórmulas, conservando literalmente la entrada del usuario.
                    celda.data_type = 's'
                    if len(celda.value) > 32767:
                        raise ValueError('Un campo supera el límite de Excel. Descarga el respaldo JSON para conservarlo completo.')
        for celda in hoja[1]:
            celda.font = Font(bold=True, color='FFFFFF')
            celda.fill = PatternFill('solid', fgColor='174E45')
        hoja.freeze_panes = 'A2'; hoja.auto_filter.ref = hoja.dimensions
        for i, nombre_columna in enumerate(columnas, 1):
            hoja.column_dimensions[get_column_letter(i)].width = min(36, max(18, len(nombre_columna)+2))
    salida = io.BytesIO(); libro.save(salida); salida.seek(0)
    return salida
