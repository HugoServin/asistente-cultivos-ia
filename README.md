# Asistente de cultivos — proyecto final

Autor: Hugo Enrique Servín Hernández. Base: Avance_2H_Servin.ipynb entregado.

## Estado real

Aplicación de demostración publicada y probada el 3 de diciembre de 2026: https://asistente-cultivos-hugoservin.streamlit.app/. Repositorio: https://github.com/HugoServin/asistente-cultivos-ia. Streamlit se comunica con Flask en GitHub Codespaces mediante Cloudflare Tunnel. Se verificaron el registro de muestra, inferencia visual real, confirmación, consulta y exportación. Evidencias y límites: [validación pública](docs/validacion_publica.md).

**Disponibilidad temporal:** Flask y el túnel deben seguir activos. Codespaces puede suspenderse por inactividad; la URL de Streamlit se conserva, pero la inferencia no funciona mientras el origen está detenido. Al reiniciar el túnel, actualizar `API_URL` en Secrets. No se promete servicio continuo.

Los modelos se reutilizan; no se han reentrenado. Las métricas del Avance 2 no son métricas de la aplicación web.

## Componentes

- `app.py`: interfaz Streamlit, sin inferencia local.
- `almacenamiento.py`: recuperación y exportación integral de tres hojas.
- `api.py`, `wsgi.py`: API Flask, validación, sesiones, errores y métricas básicas.
- `agente.py`: agente reactivo con estado, prioridades y registro explícito de decisiones.
- `multimodal.py`: coordinación de modelos y confirmaciones heredada.
- `asistente.py`, `asistente_base.py`: captura, unidades, fechas, trazabilidad y exportación.
- `nlp_base.py`: preprocesamiento usado por el modelo textual.
- `models/`: modelo de intenciones y configuración visual.
- `tests/test_api.py`: pruebas con SVM real y doble visual identificado como simulado.
- `docs/`: arquitectura y resultados de pruebas.

## Preparación

Usar Python 3.12 en un entorno virtual. Desde esta carpeta:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-api.txt
```

Extraer **únicamente el paquete modelo_visual.zip propio del proyecto** en `models/`. Deben existir `resnet50_cultivos.keras` y `config_modelo.json`. El cargador comprueba SHA-256 antes de cargar la red. El ZIP de código no incluye el archivo de 91 MB; ya está disponible en el paquete visual del Avance 2. No cargar modelos joblib/pickle de terceros no confiables.

Configurar `API_KEY` con una clave aleatoria extensa, mediante variables de entorno; usar la misma en Flask y Streamlit. No publicarla en GitHub. Generación local:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Terminal del servidor (Linux):

```bash
gunicorn --workers 1 --threads 4 --timeout 120 --bind 127.0.0.1:5000 wsgi:app
```

Terminal de la interfaz, con `API_URL=http://127.0.0.1:5000` y `API_KEY` configuradas:

```bash
streamlit run app.py
```

Mantener un único worker: los bloqueos de escritura y el diálogo activo son locales al proceso. Los registros confirmados persisten en carpetas separadas de `DATA_DIR`; una clave de recuperación permite volver al mismo espacio desde otro navegador o después de reiniciar Flask. En Codespaces, conservar `DATA_DIR` bajo `/workspaces`. Eliminar el Codespace elimina su disco: conservar también el respaldo ZIP. La conversación y las predicciones no confirmadas no se restauran automáticamente.

## Pruebas

```bash
pip install -r requirements-test.txt
python -m pytest tests -q --junitxml=docs/pruebas_api.xml
```

Estas pruebas no necesitan TensorFlow ni el archivo visual, porque usan un doble explícito. Evalúan la API y las reglas, no la exactitud de ResNet50. Los scripts heredados de pruebas permanecen disponibles para una nueva regresión completa.

## Contrato REST

Todas las rutas salvo `/health` requieren `Authorization: Bearer <API_KEY>`. Las rutas de sesión requieren además `X-Session-ID`, generado por `POST /sessions`. Nunca publicar este identificador ni compartirlo entre usuarios.

| Método | Ruta | Entrada | Resultado |
|---|---|---|---|
| GET | /health | Sin credenciales | Disponibilidad de modelos; 200 o 503 |
| POST | /sessions | Clave del servicio | Sesión nueva; 201 |
| POST | /sessions/recover | JSON `{ "clave": "clave descargada" }` | Recuperar registros existentes |
| GET | /state | Sesión | Estado del agente y predicción pendiente |
| POST | /chat | JSON `{"texto":"nuevo"}` | Respuesta, estado y propuesta visual cuando existe |
| POST | /images | Multipart, campo `imagen` | Clasificación pendiente de confirmación |
| GET | /records | Sesión | Muestras y asociaciones confirmadas |
| GET | /export.xlsx | Sesión | Excel: Microalgal, Vegetal y Análisis visual |
| GET | /export | Sesión | ZIP de registros, Excel, imágenes confirmadas y trazabilidad |
| GET | /metrics | Clave del servicio | Conteos HTTP y latencias de las últimas 1000 solicitudes |

Errores: 400 entrada inválida; 401 acceso no autorizado; 409 precondición; 410 sesión inexistente; 413 tamaño; 422 imagen inválida; 500 error interno; 503 modelos o capacidad no disponibles. Una respuesta incluye `X-Request-ID` para correlación con el registro técnico. No reintentar automáticamente escrituras que terminaron en timeout: consultar estado antes.

## Despliegue de demostración

1. Repositorio GitHub creado para el código. Mantener excluidos datos personales, claves y modelos grandes.
2. Streamlit Community Cloud vinculado al repositorio; archivo de entrada `app.py`, rama `main`, Python 3.12.
3. Ejecutar Flask con el modelo en un equipo/entorno disponible y mantenerlo activo.
4. Exponer el puerto local de Flask mediante Cloudflare Tunnel.
5. Guardar `API_URL` (HTTPS del túnel) y `API_KEY` en Secrets de Streamlit.
6. Probar desde la URL pública todos los escenarios y recoger capturas.

Cloudflare Tunnel comunica con el origen; no mantiene encendido el servidor ni sustituye el alojamiento de Flask. Un Quick Tunnel produce una URL temporal que puede cambiar al reiniciarlo. Su uso debe declararse como despliegue de demostración; para disponibilidad estable se requiere un origen persistente y un túnel configurado. No considerar completo el despliegue solo porque abre Streamlit.

## Límites y ética

Demostración académica con datos sintéticos. No introducir información sensible en la instancia pública. El registro conversacional local conserva entradas y debe incluirse en la política de retención futura. La clave del servicio protege Flask, pero no identifica usuarios finales en la interfaz pública. Se limita a 100 sesiones por proceso, carga de 10 MB e imágenes de 20 megapíxeles; faltan cuotas por usuario y limpieza programada.

El modelo visual siempre propone una de tres clases; no comprueba automáticamente especie ni detecta de forma fiable imágenes fuera del dominio. La puntuación softmax no es certeza diagnóstica. Confirmar la asociación no valida la enfermedad. No se recomiendan dosis ni cambios de cultivo.

## Fuentes técnicas consultadas

- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
- https://flask.palletsprojects.com/en/stable/patterns/fileuploads/
- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/

## Actualización de registros y recuperación

Tras guardar una muestra microalgal o vegetal se muestra el ID y las opciones para continuar, sin solicitar fotografías. En la barra lateral, **Descargar clave de recuperación** permite conservar el acceso a los mismos registros; **Recuperar mis registros** abre ese espacio posteriormente. No publicar la clave en el video o las capturas. En **Mis registros → Preparar Excel → Descargar Excel** se obtiene el libro con todos los tipos de registro.

La API admite `Idempotency-Key` en `/chat` e `/images`: repetir la misma operación identificada devuelve su respuesta sin ejecutarla nuevamente; reutilizar la clave con contenido distinto devuelve 409.

Resultados y alcance: [mejoras verificadas](docs/mejoras_diciembre.md), [arquitectura](docs/arquitectura.md). El modelo de A. maxima y la selección automática entre dominios permanecen pendientes: [revisión de datos y limitaciones](docs/viabilidad_arthrospira.md). El clasificador de jitomate conserva su recorrido y pesos originales.
