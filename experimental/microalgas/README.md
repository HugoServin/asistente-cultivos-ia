# Clasificador experimental de microalgas

Estado al 4 de diciembre de 2026: código de preparación y entrenamiento creado. **Sin modelo entrenado, sin métricas de clasificación y sin conexión con la aplicación pública.** Tras la búsqueda pública, el usuario informó que dispone de algunas imágenes propias: están pendientes de recepción y revisión.

## Alcance

Se conserva el objetivo de compatibilidad morfológica preliminar con *Arthrospira maxima* / *Limnospira maxima*. No se ha autorizado cambiarlo por identificación exclusiva de *platensis* ni se reclasifican imágenes por semejanza visual. La identificación molecular de la cepa de origen respalda la etiqueta; una fotografía por sí sola no confirma la especie.

La rama `experimental-microalgas` parte de `5590623dc7b1cbc8fb3b1fcb9f708d1c94e09c11`. Los archivos de producción, el modelo ResNet50 de jitomate, el SVM del chatbot y los registros permanecen intactos. Este directorio no se importa desde Streamlit, Flask ni el agente.

## Datos necesarios

El manifiesto `manifest.csv` está vacío intencionalmente. Solo se incorporarán imágenes originales revisadas, con licencia y procedencia verificadas. No se llenará con imágenes simuladas, figuras repetidas o etiquetas inferidas del nombre de un archivo.

El validador actual se preparó para fuentes públicas. Antes de incorporar fotografías propias se adaptará para registrar procedencia y autorización de uso de laboratorio con referencias privadas, sin exigir que se publiquen ni que tengan licencia abierta. Recibir imágenes para este experimento no equivale a autorización para publicarlas en GitHub.

Cada fila identifica una imagen y conserva su etiqueta original, identificación aceptada, respaldo taxonómico, licencia, autor y fuente. `group_id` es el identificador global de independencia: todas las imágenes, recortes y fotogramas del mismo cultivo o adquisición relacionada deben compartirlo, incluso si aparecen en repositorios diferentes. `source_id` indica la colección; `culture_id` y `acquisition_id` conservan la trazabilidad dentro de ella. Si se desconocen esos datos, se agrupa conservadoramente toda la colección o se excluye.

Se requieren ejemplos positivos y ejemplos microscópicos de comparación, incluida evaluación específica de organismos similares. La etiqueta negativa se interpreta solo respecto al conjunto de referencia revisado; no demuestra ausencia de A. maxima en cualquier fotografía. Las imágenes ambiguas y mezclas se excluyen de la clasificación binaria o se reservan para revisión de incertidumbre.

Sinónimos de búsqueda: *Limnospira maxima*, *Arthrospira maxima*, *Spirulina maxima*. Las denominaciones *L. fusiformis*, *A. fusiformis*, *S. fusiformis* y *L. indica* requieren verificar la cepa y registrar explícitamente la justificación de equivalencia. *A./S./L. platensis* no se transforma automáticamente en maxima. Referencias: [LPSN](https://lpsn.dsmz.de/species/limnospira-maxima) y [Pinchart et al. 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11407035/).

## Revisión de nuevas fuentes

| Fuente | Resultado de la revisión | Uso previsto |
|---|---|---|
| [Dupont et al. 2026, PCC 8005](https://pmc.ncbi.nlm.nih.gov/articles/PMC13046852/) | Cepa comprada a PCC, publicada como L. indica. Datos originales disponibles bajo solicitud; artículo CC BY-NC-ND 4.0. No se obtuvo un corpus descargable con grupos independientes. | Candidata pendiente de originales y permisos adecuados; no usada para entrenar. |
| [Chong et al. 2024, repositorio de autores](https://github.com/RoyWeiiiii/Scope_3_Microalgae_shape_texture_convolution_classification) | Tres archivos por lotes, Batch_1.zip, Batch_2.zip y Batch_3.zip. El README permite uso académico y de investigación. Declara S. platensis, C. vulgaris FSP-E y C. reinhardtii. | Fuente candidata de comparación o de un objetivo más amplio, con revisión adicional; nunca positiva de maxima por sustitución de nombre. |
| [Wikimedia, Arthrospira fusiformis](https://commons.wikimedia.org/wiki/File:Arthrospira_fusiformis.jpg) | Anatoly Mikhaltsov, 2021, CC BY 4.0. Una fotografía de fluorescencia, identificación aportada por autor, sin cepa ni serie independiente verificada. | Referencia pendiente; no se cuenta como corpus para entrenar y evaluar. |
| [Zenodo 16897234](https://zenodo.org/records/16897234) y [16897236](https://zenodo.org/records/16897236) | Son un árbol filogenético y una gráfica de crecimiento de TL03, respectivamente; no microfotografías. | Excluidas como imágenes de entrenamiento. Corrige la ambigüedad de la revisión anterior. |

La revisión anterior de otras fuentes está en [viabilidad_arthrospira.md](../../docs/viabilidad_arthrospira.md). No se descargaron archivos masivos de platensis para un objetivo que aún requiere positivos de maxima. La licencia de un artículo no se presume extensiva a originales que no hayan sido publicados bajo ella.

## Código y ejecución

- `dataset.py`: revisa metadatos, confirmaciones de revisión, archivos, SHA-256, duplicados exactos y por píxeles, similitud visual y separación de cultivos. Bloquea platensis como positivo de maxima. La detección por dHash es una heurística, no prueba de independencia; requiere revisión visual y puede marcar falsos pares.
- `train.py`: programa un experimento EfficientNetB0 con pesos ImageNet congelados, aumento solo durante entrenamiento y selección del checkpoint por pérdida de validación. La prueba se evalúa al final con umbral binario fijo de 0.5. Prepara accuracy, precision, recall, F1 y matriz de confusión, además de predicciones individuales.
- `manifest.csv`: plantilla real vacía, pendiente de imágenes aceptadas. `strain_id` puede quedar vacío para nombres directos con respaldo de identidad suficiente; es obligatorio para la revisión de sinónimos heterotípicos. Todas las afirmaciones de revisión deben sustentarse en las referencias del manifiesto.
- `test_dataset.py`: pruebas de integridad y cálculo; genera imágenes de ruido únicamente en directorios temporales. No entrena redes ni produce evidencia biológica.

Ejecutar desde la raíz del repositorio, en un entorno separado del servidor Flask:

```bash
python -m venv ../venv_microalgas
../venv_microalgas/bin/pip install -r experimental/microalgas/requirements-training.txt
../venv_microalgas/bin/python -m experimental.microalgas.dataset experimental/microalgas/manifest.csv --root experimental/microalgas/datos --split-out experimental/microalgas/manifest_split.csv
../venv_microalgas/bin/python -m experimental.microalgas.train experimental/microalgas/manifest_split.csv --root experimental/microalgas/datos --out experimental/microalgas/runs/experimento_001
```

**Con el manifiesto actual, la auditoría devuelve código 2 y no inicia entrenamiento.** Es un bloqueo esperado, documentado en `auditoria_actual.json`. El mínimo de tres grupos por clase solo permite evaluar una partición técnica; no establece suficiencia científica ni habilita un despliegue. Los porcentajes 70/15/15 son aproximados por grupos, y la asignación puede requerir más grupos para representar ambas clases en cada partición. No reasignar ni seleccionar una partición por sus resultados de prueba.

La entrada de EfficientNet conserva RGB en rango 0–255 porque el modelo de Keras incluye su propio reescalamiento. Se conserva la proporción y se añade margen blanco; ese margen y las diferencias de microscopio pueden crear sesgos que deben analizarse. Referencias técnicas: [EfficientNet](https://keras.io/api/applications/efficientnet/efficientnet_models/) y [transferencia de aprendizaje](https://keras.io/guides/transfer_learning/).

Cada ejecución usa un directorio nuevo y guarda copia del manifiesto, auditoría, configuración, historial por época, `best.keras` y `last.keras`. La configuración permanece `deployment_ready: false` aunque termine el entrenamiento: todavía se requiere validación científica, evaluación de incertidumbre, selector de dominio y pruebas de integración. No hay reanudación automática de una ejecución interrumpida; se conserva `last.keras` para recuperación controlada sin sobrescribir el experimento previo. Conservar los artefactos fuera del disco efímero antes de terminar un futuro entrenamiento.

Las licencias CC admitidas en el código son una lista operativa para este proyecto académico, no una verificación jurídica automática. Deben conservarse atribuciones y restricciones aplicables a cada archivo. Las imágenes no revisadas, ambiguas o sin licencia compatible no pasan al entrenamiento.

## Validación realizada

Las pruebas de preparación se ejecutaron con Python 3.12 y el entorno existente de pruebas, sin TensorFlow. Se comprobó el bloqueo ante manifiesto vacío antes de importar TensorFlow, los grupos, duplicados, etiquetas, licencias, preprocesamiento y las fórmulas de métricas. Resultado y duración exactos en `pruebas_preparacion.xml`.

La construcción y entrenamiento de EfficientNet con datos reales **no se han ejecutado**. No presentar las pruebas unitarias como accuracy ni afirmar que el clasificador reconoce microalgas. No se instalaron dependencias nuevas en la aplicación desplegada.

## Integración futura

```mermaid
flowchart TD
  I[Imagen cargada] --> D[Selector de dominio por validar]
  D -->|Hoja de jitomate| J[ResNet50 existente]
  D -->|Microscopía admitida| M[Clasificador microalgal independiente]
  D -->|Desconocido o incierto| R[Rechazo con explicación]
  J --> A[Agente y confirmación]
  M --> A
  A --> E[Registro y Excel existentes]
```

Este diagrama es una propuesta. El selector requiere sus propios datos de validación y rechazo; no se decide el dominio comparando los máximos softmax de los dos modelos. No se cambiará el flujo público hasta disponer de resultados verificables.
