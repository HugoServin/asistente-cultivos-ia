# Clasificador experimental de microalgas

Estado al 4 de diciembre de 2026: preparación de datos y entrenamiento. **Sin modelo entrenado, sin métricas de clasificación y sin conexión con la aplicación pública.**

## Alcance

Se conserva el objetivo de compatibilidad morfológica preliminar con *Arthrospira maxima* / *Limnospira maxima*. No se ha autorizado cambiarlo por identificación exclusiva de *platensis* ni se reclasifican imágenes por semejanza visual. La identificación molecular de la cepa de origen respalda la etiqueta; una fotografía por sí sola no confirma la especie.

La rama `experimental-microalgas` parte de `5590623dc7b1cbc8fb3b1fcb9f708d1c94e09c11`. Los archivos de producción, el modelo ResNet50 de jitomate, el SVM del chatbot y los registros permanecen intactos. Este directorio no se importa desde Streamlit, Flask ni el agente.

## Datos necesarios

El manifiesto `manifest.csv` está vacío intencionalmente. Solo se incorporarán imágenes originales revisadas, con licencia y procedencia verificadas. No se llenará con imágenes simuladas, figuras repetidas o etiquetas inferidas del nombre de un archivo.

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
