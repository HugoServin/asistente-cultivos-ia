# Viabilidad del clasificador de Arthrospira maxima

Revisión del 3 de diciembre de 2026. Estado: **no entrenado, no desplegado**. No se generaron métricas de un modelo inexistente. La clasificación de hojas de jitomate permanece con sus pesos y configuración anteriores.

## Búsqueda y decisión

Se buscaron imágenes y conjuntos públicos bajo *Arthrospira maxima*, *Limnospira maxima* y *Spirulina maxima*, además de las denominaciones *L. fusiformis* y *L. indica*, cuya relación taxonómica requiere comprobar la cepa. Las consultas incluyeron repositorios de datos, colecciones biológicas y publicaciones originales.

| Fuente revisada | Etiqueta, licencia y utilidad | Decisión para esta entrega |
|---|---|---|
| [Bloombio Phytoplankton Microscopy](https://huggingface.co/datasets/bloombio/phytoplankton-microscopy), DOI 10.57967/hf/9967 | La ficha declara 43 taxonomías, 10 433 imágenes y CC BY 4.0. Lista 467 imágenes de **Arthrospira platensis**; no incluye maxima. | No se utiliza como clase positiva. Podría aportar negativos o imágenes para un futuro selector de dominio, previa revisión de procedencia y agrupación por `source_file`. |
| [MABIK / KOGL](https://www.kogl.or.kr/recommend/recommendDivView.do?division=img&recommendIdx=164375) | Imagen identificada como Limnospira maxima; condiciones KOGL tipo 4: atribución, no comercial y sin modificaciones. | No se incorpora al entrenamiento: no quedó acreditado el permiso para las transformaciones previstas. Una imagen tampoco permite evaluar generalización. |
| [Smithsonian, ejemplar nmnhbotany_2110575](https://www.si.edu/es/object/arthrospira-maxima-setch-nl-gardner-nl-gardner%3Anmnhbotany_2110575) | Registro taxonómico de A. maxima; la ficha de medios indica dominio público. | No se acreditó una colección suficiente de campos microscópicos independientes; no se descargó ni se contó como dataset elegible. |
| [Pinchart et al., 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11407035/), DOI 10.1016/j.isci.2024.110845 | Estudio original con identificación molecular, imágenes microscópicas y licencia CC BY-NC. Propone L. fusiformis y L. indica como sinónimos heterotípicos de L. maxima; distingue L. platensis. | Referencia taxonómica, no un corpus de entrenamiento. Las figuras de una misma cepa/cultivo no constituyen observaciones independientes. |
| [Han et al., 2023](https://www.mdpi.com/2076-3417/13/24/12991), DOI 10.3390/app132412991 | Publicación sobre S. maxima con micrografías; declara que los datos están contenidos en el artículo. | No ofrece el conjunto de imágenes originales y grupos experimentales necesario para particiones independientes y una evaluación robusta. |
| [CSIRO CAPMD 2022](https://researchdata.edu.au/csiro-australian-phytoplankton-capmd-2022/3654223), DOI 10.25919/0xpd-7f75 | Metadatos de microscopía de cultivos ANACC; CC BY-NC 4.0. Incluye secuencias de 50–200 fotogramas por adquisición. | No se verificó una clase maxima. No se contabiliza como fuente positiva. Los fotogramas de una secuencia deben permanecer juntos. |

También se localizaron figuras de *L. fusiformis* TL03 en [Zenodo](https://zenodo.org/records/16897234) y fotografías aisladas en Wikimedia. La ampliación por sinónimos no proporcionó un conjunto suficiente con trazabilidad de cepa, cultivo, adquisición y particiones. No se afirma que no existan otros datos; se documenta lo que pudo verificarse en esta revisión.

**Decisión:** no entrenar con recortes o aumentos de unas pocas figuras para aparentar un dataset amplio. No cambiar etiquetas de A. platensis. La limitación se conserva explícita en lugar de publicar métricas sin validez.

## Selección automática de modelo

La mejora de carga directa y selección automática entre jitomate y microalgas **no está habilitada**. La aplicación conserva el recorrido visual previamente validado, vinculado a muestras de jitomate. El modelo actual tiene un conjunto cerrado de tres clases y **no es un detector de imágenes desconocidas**. Sus puntuaciones no deben usarse para decidir que una fotografía pertenece al dominio vegetal.

Para habilitar la nueva ruta se necesita un selector independiente con dominios hoja de jitomate, microscopía y desconocido. Una arquitectura ligera con transferencia de aprendizaje, por ejemplo EfficientNetB0, puede evaluarse para el selector y otro modelo binario para maxima. Es una propuesta, no una implementación ni una arquitectura ya evaluada. No se compararán directamente los máximos softmax de dos clasificadores distintos como único criterio de selección.

## Condiciones de aceptación futuras

1. Manifiesto por imagen: URL, autor, licencia, etiqueta original, identificación taxonómica aceptada y evidencia, cepa, cultivo, sesión de captura y SHA-256.
2. Separar por cultivo/adquisición antes de recortar o aumentar imágenes; detectar duplicados y mantener cada grupo en una sola partición. Si faltan identificadores de origen, conservar juntos los datos de esa fuente o excluirlos.
3. Entrenar sin tocar el modelo de jitomate ni reutilizar su prueba para ajustar umbrales. Ajustar rechazo y calibración solo con entrenamiento/validación.
4. Evaluar en prueba independiente accuracy, precision, recall, F1 y matriz de confusión; informar tamaños, incertidumbre y errores. Evaluar por separado el selector y su rechazo con imágenes desconocidas, otras microalgas, hojas de otras especies y archivos incompatibles.
5. Mostrar el resultado como **compatibilidad morfológica preliminar**, nunca como confirmación taxonómica, pureza de cultivo o diagnóstico. La publicación de Pinchart et al. señala que la distinción morfológica requiere ampliar las observaciones entre cepas.
