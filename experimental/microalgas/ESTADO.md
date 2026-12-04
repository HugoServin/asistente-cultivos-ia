# Punto de reanudación

Fecha: 4 de diciembre de 2026, Ciudad de México.

- Versión funcional protegida: `main`, commit `5590623dc7b1cbc8fb3b1fcb9f708d1c94e09c11`.
- Rama de trabajo: `experimental-microalgas`.
- Aplicación: https://asistente-cultivos-hugoservin.streamlit.app/
- Objetivo vigente: compatibilidad morfológica preliminar con A./L. maxima.
- Completado: ampliación de búsqueda por sinónimos, verificación de nuevas fuentes, rama separada, auditoría de datos, separación por grupos y programa independiente de entrenamiento EfficientNetB0.
- Bloqueo material: todavía no hay un conjunto positivo suficiente de originales descargables con etiquetas y grupos independientes verificables.
- No hay entrenamiento ni métricas nuevas. No se han cambiado pesos, aplicación pública, credenciales ni datos experimentales.
- Actualización del usuario: ahora informa que dispone de algunas imágenes propias. Esa información sustituye la restricción anterior de usar solo imágenes públicas. Los archivos todavía no se han recibido ni revisado.
- Verificación: 19/19 pruebas unitarias de preparación superadas, evidencia en `pruebas_preparacion.xml`; auditoría del manifiesto actual en `auditoria_actual.json`. Los ejemplos artificiales de pruebas no integran un dataset biológico.
- Próximo trabajo: recibir los originales propios, conocer su procedencia, muestras/días, aumento y respaldo de identificación; revisar calidad y duplicados; adaptar el manifiesto para referencias privadas de laboratorio sin exigir publicación ni licencia abierta de las imágenes. Complementar con imágenes públicas verificadas si hace falta. Solo entonces separar grupos, entrenar y evaluar.
- TensorFlow no está instalado en el entorno de pruebas utilizado; el flujo de entrenamiento real no se ejecutó. No instalar ni entrenar en el Codespace que mantiene la demostración pública.
- Primer checkpoint remoto: `4389b1befa39322c66bd8ecca8021bd12ecd9b30`. El siguiente commit incorpora código y evidencia de preparación.
- Se mantiene A. maxima como objetivo. La alternativa de platensis queda pospuesta ante la disponibilidad de imágenes propias. No repetir la pregunta de cambio de especie sin revisar primero estos archivos.
- No publicar imágenes propias, datos experimentales ni metadatos privados en el repositorio público por el solo hecho de recibirlos para análisis/entrenamiento.
- No enviar solicitudes a autores sin instrucción explícita del usuario. No contratar servicios. No entrenar con platensis etiquetada como maxima.

Al retomar: leer este archivo y README.md, comprobar la cabeza de ambas ramas y revisar los cambios existentes antes de repetir búsquedas o ejecutar entrenamiento. Las fuentes ya revisadas están documentadas para evitar trabajo redundante.
