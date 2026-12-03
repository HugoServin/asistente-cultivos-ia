# Validación de la aplicación pública

Fecha: 3 de diciembre de 2026 (America/Mexico_City). Aplicación: https://asistente-cultivos-hugoservin.streamlit.app/. Código de la primera prueba: `d2528c371b9ebb0f6e29cf5f12e6ba1e6bbb1975`.

## Entorno observado

Streamlit Community Cloud instaló Python 3.12 y ejecutó `app.py` desde `main`. La API Flask se ejecutó con Gunicorn en un Codespace de dos núcleos, accesible mediante un Quick Tunnel de Cloudflare. `API_URL` y `API_KEY` se guardaron en Secrets; las evidencias no incluyen la clave. Se reutilizaron los modelos del Avance 2.

La primera reanudación reveló una limitación operativa real: el Codespace había detenido los procesos por inactividad. Se iniciaron de nuevo Flask y el túnel, se actualizó la dirección de conexión y se repitió la comprobación pública. Esto demuestra recuperación manual, no alta disponibilidad ni recuperación automática de sesiones.

## Pruebas ejecutadas

| Caso | Resultado observado | Evidencia |
|---|---|---|
| Disponibilidad y autenticación REST | 6/6 comprobaciones correctas: modelos 200, sin clave 401, sesión 201, estado 200, ayuda 200, texto vacío 400 | `evidencias_web/prueba_api_publica_reanudacion.json` |
| Inicio desde Streamlit | Interfaz cargada y conversación creada con la API | `evidencias_web/despliegue_streamlit.jpg` |
| Captura para análisis visual | Especie, unidad, ciclo, tratamiento, muestra y responsable; revisión sin pedir variables de crecimiento | `evidencias_web/revision_datos_imagen.jpg` |
| Ciclo inválido | El valor 0 produjo «El ciclo debe ser un entero mayor que cero»; después se aceptó 1 | Observación del diálogo público |
| Guardado de muestra | Muestra DEMO-WEB-01, unidad WEB-01, ID corto M0001 | `evidencias_web/respaldo_verificado.json` |
| Envío sin imagen | «Selecciona una imagen primero»; el flujo continuó disponible | Observación del diálogo público |
| Inferencia visual real | Una hoja pública de jitomate produjo «Hoja sana», softmax 0.9999545813; se pidió confirmación | `evidencias_web/clasificacion_web.jpg` |
| Asociación confirmada | La respuesta «sí» guardó la clasificación, hash del modelo e imagen; consulta mostró una clasificación | `evidencias_web/registros_confirmados_web.jpg` |
| Exportación | ZIP descargado, integridad correcta, Excel de resultados y clasificación, imagen y trazabilidad presentes | `evidencias_web/respaldo_verificado.json` |
| NLP y agente | «Quiero registrar una nueva muestra» se interpretó como iniciar_registro; se pidió autorización para «nuevo». «no» descartó la solicitud | `evidencias_web/confirmacion_nlp_web.jpg` |

Las seis latencias REST son medidas desde el cliente del Codespace, a través del túnel público; no equivalen a latencia de inferencia visual ni a tiempo de respuesta de un navegador de otra región. La clasificación de una fotografía demuestra integración, no estima accuracy. Las métricas de generalización provienen del conjunto de prueba del Avance 2.

La imagen de demostración procede de PlantVillage, clase `Tomato___healthy`, archivo `02d94768-da6d-4c1a-b8b3-fa2e5a2fcd4d___RS_HL 0449.JPG`, commit `7f7ecc7e1eaca78107e3affe7cb5abd9427e139a`. El hash del modelo confirmado fue `6cc600d308165321f50cd98e8c96190521e6c5dae28dec646afc242e1e881f73`. La puntuación softmax no representa certeza diagnóstica.

## Ajustes derivados de la prueba

Se detectaron instrucciones de interfaz heredadas de Colab («recuadro Tú:») y columnas técnicas que anteponían el UUID al ID corto. La presentación web se ajustó para mencionar el control de carga y el campo real del chat, y mostrar primero el ID corto en las tablas. Los UUID se conservan en la API y el respaldo para trazabilidad. Las primeras capturas documentan la versión anterior al ajuste; no se alteraron artificialmente.

## Alcance pendiente de validación pública

- Corrección completa de los datos después de la revisión.
- Rechazo de una predicción visual y comprobación de que no se asocia.
- Dos sesiones simultáneas sin mezcla de registros.
- Archivo corrupto y límite de tamaño desde la interfaz pública.
- Mensaje de desconexión ante interrupción controlada de la API y recuperación.
- Pruebas de carga, concurrencia, latencias p50/p95 y consumo de memoria durante inferencia.

Los tests automatizados locales y de GitHub Actions cubren parte de estos casos; no sustituyen la ejecución pública pendiente. El workflow del commit probado finalizó correctamente (ejecución 46993831569).

## Implicaciones para la entrega

La aplicación integra NLP, visión y agente en un flujo funcional público. Su disponibilidad sigue dependiendo del Codespace y del túnel temporal. Para la demostración se debe iniciar y verificar el servicio, confirmar la conexión y descargar respaldos antes de detenerlo. Para acceso continuo y mayor escala se requiere alojamiento persistente, gestión externa de sesiones, autenticación de usuarios, cuotas y limpieza programada. El video, el informe técnico final y las pruebas pendientes siguen siendo entregables separados.
