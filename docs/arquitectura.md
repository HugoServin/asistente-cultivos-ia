# Arquitectura final propuesta e implementación inicial

## Objetivo actualizado

Implementar, desplegar y validar una aplicación web que apoye el registro y consulta de cultivos microalgales y ensayos vegetales, mediante un chatbot de intenciones, clasificación visual de hojas de jitomate y un agente que coordine las operaciones con confirmación humana y trazabilidad.

## Componentes y comunicación

```mermaid
flowchart TD
 U[Usuario] --> S[Interfaz Streamlit]
 S <-->|REST JSON y archivos| T[Cloudflare Tunnel]
 T <-->|HTTP hacia origen activo| F[API Flask]
 F <--> A[Agente reactivo con estado]
 A <--> N[Chatbot y clasificador SVM]
 A <--> V[Clasificador ResNet50]
 A <--> R[Registros separados por sesión]
 F --> M[Monitoreo y errores]
```

Estado actual: el tramo Flask-agente-modelos se implementó localmente; la nube y el túnel son el despliegue previsto, todavía sin URL pública. Streamlit realizará solicitudes desde su servidor; la clave no se muestra en la interfaz.

## Agente

Tipo: reactivo basado en modelo de estado. No utiliza un LLM ni planificación deliberativa. Su objetivo operativo es completar registros válidos y vincular predicciones solo a muestras compatibles y con confirmación.

Percepciones: mensaje, archivo, estado de captura, muestra seleccionada y predicción. Estado interno: borrador, registro elegido, intención pendiente, espera de imagen y propuesta pendiente. Acciones: solicitar campo, proponer intención, ejecutar comando, invocar visión, solicitar confirmación, guardar vínculo o rechazar operación.

| Prioridad | Condición | Acción |
|---|---|---|
| 1 | Predicción pendiente | Esperar sí/no y guardar o descartar vínculo |
| 2 | Esperando imagen | Recibir archivo o cancelar |
| 3 | Intención pendiente | Confirmar o descartar acción |
| 4 | Identificación visual completa | Mostrar revisión; guardar o recapturar |
| 5 | Campo obligatorio pendiente | Validar respuesta y solicitar siguiente campo |
| 6 | Menú o inicio | Resolver comando exacto o clasificar intención libre |

La bitácora `decision_agente` registra regla, estado previo y posterior; las respuestas heredadas mantienen la validación de campos. El clasificador textual se usa para solicitudes libres en estados admitidos, no para interpretar números o especies durante captura.

## Recorrido principal

Nuevo → fecha → analizar imagen → especie → unidad → ciclo → tratamiento → muestra → responsable → revisión. Corregir vuelve a fecha conservando la ruta visual. Guardar crea el ID breve y permite subir la fotografía. Flask valida el archivo, el agente solicita ResNet50 y muestra la propuesta. Sí asocia la predicción; no la descarta. La captura microalgal/vegetal conserva sus variables originales.

## Validación pendiente y evolución

- Pruebas de regresión del motor heredado y pruebas integradas con ResNet50 real.
- Prueba interactiva de Streamlit y evaluación externa del diálogo.
- Despliegue y prueba pública desde otra sesión/navegador.
- Medir tiempo de tareas y tasa de finalización con denominadores definidos.
- Medir latencia fría/caliente e inferencias de imagen; no extrapolar desde pruebas con simulador.
- Persistir sesiones y usar base de datos antes de aumentar workers; comprobar concurrencia y reinicios.
- Separar roles/autenticación, retención de datos y consentimiento antes de datos reales.
- Ampliar corpus y validación visual externa; no modificar el conjunto de prueba para mejorar cifras.

## Entrega

Fecha límite: 5 diciembre 2026, 22:00, Ciudad de México. Repositorio remoto creado: https://github.com/HugoServin/asistente-cultivos-ia. Pendientes: cuenta/configuración de Streamlit, servidor Flask accesible, URL pública, métricas de sistema, PDF y video. Documento flexible en extensión por indicación del alumno; video 5–10 minutos.
