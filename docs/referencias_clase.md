# Relación con los ejemplos de clase

La implementación inicial de esta aplicación se preparó antes de recibir los tres últimos ejemplos de la profesora. Se revisaron como referencias metodológicas; no se presentan como código copiado ni como métodos ya ejecutados en el proyecto.

| Ejemplo | Contenido | Relación con el proyecto |
|---|---|---|
| svm_ag.py | Búsqueda genética de C y gamma para SVC con kernel RBF sobre Iris | Alternativa futura de selección de hiperparámetros; no sustituye al agente de coordinación |
| ramdom_research.py | RandomizedSearchCV de SVC sobre un subconjunto de MNIST | Alternativa futura; el modelo textual actual conserva su selección documentada del Avance 2 |
| Flask y OpenCV, código compartido en el chat | Rutas Flask, video MJPEG y contador JSON de rostros | Referencia conceptual para rutas y respuestas JSON; no se implementa detección facial ni cámara en este proyecto |

El agente del proyecto es reactivo con estado y coordina captura, modelos y confirmaciones. No es un algoritmo genético. El módulo visual sigue siendo ResNet50 con transferencia de aprendizaje y alcance limitado a tres clases de hojas de jitomate.
