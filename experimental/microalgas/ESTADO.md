# Punto de reanudación técnico

Fecha: 4 de diciembre de 2026, Ciudad de México.

- Versión funcional protegida: `main`, commit `5590623dc7b1cbc8fb3b1fcb9f708d1c94e09c11`.
- Rama de trabajo: `experimental-microalgas`.
- Aplicación: https://asistente-cultivos-hugoservin.streamlit.app/
- Objetivo: compatibilidad morfológica preliminar con A./L. maxima.
- Implementado: auditoría de datos, separación por grupos, programa independiente de entrenamiento EfficientNetB0 y soporte de referencias privadas verificables dentro de la raíz del conjunto.
- El permiso `PRIVATE-PROJECT-USE` se limita al experimento autorizado. No equivale a licencia abierta ni permiso de publicación. Las evidencias concretas de fuentes privadas se conservan fuera de GitHub.
- Verificación: 27/27 pruebas unitarias de preparación superadas, evidencia en `pruebas_preparacion.xml`. Los ejemplos artificiales de pruebas no integran un dataset biológico. Auditoría de la plantilla pública vacía en `auditoria_actual.json`.
- No hay entrenamiento ni métricas nuevas. No se han cambiado pesos, aplicación pública, credenciales ni registros de producción.
- El programa bloquea datos sin respaldo, colecciones con grupos insuficientes, duplicados y fugas entre particiones. No dividir aleatoriamente fotografías de procedencia no recuperable para obtener métricas.
- Antes de entrenar: disponer de ambas clases revisadas, grupos independientes y una partición reservada. Antes de desplegar: evaluar el clasificador, el selector de dominio y el rechazo de imágenes desconocidas.
- TensorFlow no está instalado en el entorno de pruebas utilizado; el flujo de entrenamiento real no se ejecutó. No instalar ni entrenar en el Codespace que mantiene la demostración pública.
- Checkpoints remotos anteriores: `4389b1befa39322c66bd8ecca8021bd12ecd9b30` y `2cf60e4fbbfd9c475a80655a47bf6f6e86e4c1af`.
- No publicar imágenes, metadatos o auditorías privados por el solo hecho de recibirlos para análisis. Este archivo no sustituye el registro privado de procedencia.
- No enviar solicitudes a autores sin instrucción explícita del usuario. No contratar servicios. No entrenar con platensis etiquetada como maxima.

Al retomar: leer este archivo y README.md, comprobar la cabeza de ambas ramas y recuperar por separado el estado privado disponible. Revisar los cambios existentes antes de repetir búsquedas o ejecutar entrenamiento. Las fuentes públicas ya revisadas están documentadas para evitar trabajo redundante.
