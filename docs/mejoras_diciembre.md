# Actualización de registros y persistencia — diciembre de 2026

## Alcance implementado

- Cierre microalgal y vegetal con mensaje de éxito e identificador, sin solicitud de imagen al terminar los parámetros.
- Recuperación del mismo espacio de registros después de cerrar el navegador o reiniciar la API, mediante clave descargable.
- Excel integral con las hojas Microalgal, Vegetal y Análisis visual; mantiene todas las fichas y sus datos.
- Repetición segura de solicitudes HTTP identificadas, bloqueo por sesión y conservación de la validación de registros duplicados.
- Lectura del respaldo existente sin reescribirlo. Copia de seguridad previa al despliegue, fuera de GitHub.

Archivos de aplicación modificados: `api.py`, `app.py`, `asistente_base.py`, `multimodal.py`. Archivo nuevo: `almacenamiento.py`. Se añadieron pruebas en `tests/test_persistencia.py`, se amplió `tests/test_interfaz.py` y se agregó `scripts/verificar_mejoras.py` para comprobaciones HTTP reproducibles en sesiones sintéticas aisladas.

No se modificaron ni reentrenaron SVM o ResNet50. Los resultados de clasificación del Avance 2 conservan su alcance original y no evalúan ninguna capacidad nueva de reconocimiento de microalgas.

## Pruebas locales y CI

| Conjunto | Resultado observado | Alcance |
|---|---:|---|
| Pytest de API, persistencia e interfaz | 22/22 aprobadas | Visión simulada; SVM real; reinicio de instancia Flask, recuperación, repetición y concurrencia de una misma operación, aislamiento, Excel completo |
| Regresión original | 21/21 aprobadas | Captura, consulta, validaciones y exportación heredada |
| Regresión de rangos | 30/30 aprobadas | Reglas experimentales, corrección de resultados y advertencias |
| Evaluación sistemática | 30/30 aprobadas | Escenarios sintéticos del motor conversacional |

Evidencia local: `pruebas_mejoras.xml`. GitHub Actions de `a5aeb74cd92b3ce003d291d96ebba7bbc12eeb98`: ejecución **47227947289**, conclusión **success**. Estos resultados funcionales no son una nueva accuracy del clasificador ni una evaluación con usuarios externos.

## Despliegue y prueba pública

Backend: commit `97f0d1da8cb716be9a77b40cddbeaa431d7e9622`. Interfaz: `a5aeb74cd92b3ce003d291d96ebba7bbc12eeb98`. Se reutilizan repositorio, Streamlit Community Cloud, Codespaces y Cloudflare; no se contrataron servicios ni se cambió la clave de la API.

La primera ejecución pública terminó el 3 de diciembre a las 23:31:08 UTC (17:31 en Ciudad de México). Creó dos muestras sintéticas y una clasificación con el ResNet50 real. El Excel tuvo 9 filas microalgales, 10 vegetales y 1 visual; las filas adicionales corresponden a réplicas técnicas, no a muestras duplicadas. La huella del modelo coincidió con el artefacto original. Las peticiones de confirmación repetidas conservaron una sola muestra.

La recuperación pública posterior a la interrupción terminó el 4 de diciembre a las 04:53:56 UTC (3 de diciembre, 22:53 en Ciudad de México). Se compararon los registros completos antes y después del reinicio: coincidieron las dos muestras y la clasificación visual. Las 49 operaciones HTTP de ambas fases obtuvieron los códigos esperados. La inferencia de la primera fase tardó 996.28 ms desde el cliente; es una sola observación, no un benchmark.

| Comprobación pública | Resultado | Evidencia |
|---|---|---|
| Registro microalgal y vegetal por API | Dos muestras, series [1.2, 1.4] mg/mL de proteína y [10, 12] cm de altura, cierre sin esperar imagen | `evidencias_web/evidencia_mejoras_publica.json` |
| Clasificación visual real y confirmación | Una asociación, modelo original verificado | Mismo reporte y `registros_recuperados_excel.jpg` |
| Reinicio de servicios durante una pausa real | Recuperación íntegra de registros mediante la clave, sin crear duplicados | Fase `despues` del reporte |
| Conservación de archivos anteriores | 28 archivos comprobados por SHA-256, cero alterados | Sección `integridad_preexistentes` |
| Recuperación en la interfaz | Los registros previos aparecen en una sesión nueva; descarga de clave coincide con la sesión recuperada | `registros_recuperados_excel.jpg` |
| Descarga real de Excel desde Streamlit | Tres hojas, filas 9/10/1, un registro único por hoja, valores y unidades comprobados, sin fórmulas | `excel_descarga_web_verificado.json` |
| Nueva captura microalgal en navegador | QA-WEB-COLUMNA, proteína 1.2 mg/mL, ID M0003 y opciones de continuación sin carga de imagen | `cierre_microalgal_web.jpg` |

La tercera muestra de la prueba de navegador se creó después de verificar y descargar el Excel con las dos muestras iniciales. No se eliminaron los registros sintéticos ni se mezclaron con otros espacios. Las diferencias entre hashes de los archivos XLSX descargados corresponden a generaciones distintas; la validación compara contenido, no bytes de contenedores con metadatos temporales.

## Limitaciones y mejoras pendientes

El clasificador binario de A. maxima y el selector automático con rechazo de imágenes desconocidas no se activaron. No se reunió un dataset positivo suficiente con taxonomía, licencias y grupos independientes verificables. Se conserva la ruta visual validada de jitomate; no se presenta la confianza softmax como detección de dominio. La revisión de fuentes y el plan de evaluación figuran en [viabilidad_arthrospira.md](viabilidad_arthrospira.md).

La persistencia depende de conservar el Codespace y la clave de recuperación. La disponibilidad depende de mantener activos Flask y el túnel. El reinicio de los servicios puede requerir actualizar la URL temporal. El respaldo ZIP es necesario frente a eliminación del entorno. La protección contra repeticiones no sustituye una base de datos transaccional para mayor concurrencia.
