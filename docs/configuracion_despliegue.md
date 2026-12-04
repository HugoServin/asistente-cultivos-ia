# Configuración de despliegue

## Interfaz en Streamlit Community Cloud

- Repositorio: `HugoServin/asistente-cultivos-ia`.
- Rama: `main`.
- Archivo: `app.py`.
- Python: `3.12`.
- Dependencias de interfaz: `requirements.txt`.
- Secrets: `API_URL` con la dirección HTTPS de Flask y `API_KEY` con la clave del servidor.

La conexión de la cuenta GitHub para desplegar se autoriza desde el navegador del propietario. La autorización de Streamlit observada solicita repositorios públicos, administración de webhooks y Codespaces, y lectura de correo y organizaciones. No se deben añadir claves ni datos reales al repositorio.

## Servidor Flask

En un entorno Linux compatible, instalar `requirements-api.txt`. El archivo de pesos no está en GitHub. Para instalar el ZIP propio del Avance 2:

```bash
python scripts/preparar_modelo.py /ruta/modelo_visual.zip
```

El instalador comprueba el hash del modelo, lee solo los dos archivos previstos y rechaza otro modelo. Definir una clave aleatoria en `API_KEY`; conservarla fuera del repositorio. Iniciar un solo proceso:

```bash
python scripts/iniciar_api.py
```

El lanzador verifica Python 3.12, dependencias, clave y hash del modelo; después ejecuta Gunicorn con un proceso y cuatro hilos en `127.0.0.1:5000`. Antes de exponerlo, `/health` debe devolver `modelos_listos: true`. La carga de los modelos puede tardar varios segundos.

Desde una segunda terminal, con la misma `API_KEY`, comprobar la API:

```bash
python scripts/verificar_servicio.py http://127.0.0.1:5000 --salida docs/prueba_arranque_local.json
```

El verificador comprueba disponibilidad, rechazo sin clave, creación de sesión, consulta de estado, respuesta de ayuda y rechazo de texto vacío. Guarda códigos HTTP y latencias observadas desde el cliente. No guarda claves ni identificadores de sesión. Cada ejecución crea una sesión de prueba; no ejecutarlo continuamente porque esta versión limita las sesiones a 100 por proceso. Estas seis comprobaciones no sustituyen la evaluación del modelo visual ni las pruebas de la interfaz.

## Cloudflare Tunnel

Instalar `cloudflared` desde Cloudflare. Para una demostración temporal:

```bash
cloudflared tunnel --url http://127.0.0.1:5000
```

Copiar la URL HTTPS que muestre el comando a `API_URL` de Streamlit. El túnel y Flask deben permanecer activos. El túnel temporal puede cambiar de dirección al reiniciarlo y no ofrece disponibilidad permanente. Para una URL estable se necesita un origen persistente y un túnel configurado.

Repetir la comprobación con la URL real del túnel, sustituyendo el marcador:

```bash
python scripts/verificar_servicio.py https://DIRECCION-REAL.trycloudflare.com --salida docs/prueba_api_publica.json
```

El verificador rechaza redirecciones para evitar reenviar la clave a otro destino. No se debe publicar un archivo de resultados públicos hasta haber ejecutado realmente esa prueba.

## Condiciones para declarar el despliegue completado

- Página accesible desde otra sesión de navegador.
- Creación de muestra, revisión, corrección y guardado.
- Solicitud libre interpretada con SVM y confirmación.
- Clasificación con ResNet50 real, rechazo y asociación confirmada.
- Descarga del respaldo y separación entre dos sesiones.
- Manejo visible de archivo inválido y servidor no disponible.
- Capturas, URL, versiones, tiempos y resultados registrados.

El 3 de diciembre se completó el recorrido público de captura, clasificación real, confirmación, consulta y exportación, además de la confirmación de intención y validaciones básicas. Ver [evidencias y casos pendientes](validacion_publica.md). No se han ejecutado todavía todos los escenarios de la lista anterior desde el navegador público.

## Alojamiento del servidor de demostración

Colab sirvió para entrenamiento y experimentación. Flask se ejecuta ahora en un Codespace de dos núcleos, con presupuesto de gasto de $0. No se ha contratado un servicio de pago. La migración a un origen persistente para disponibilidad continua sigue pendiente.

### Procedimiento de la demostración en Codespaces

1. Revisar el consumo incluido y el presupuesto de la cuenta antes de crear un entorno de dos núcleos sobre `main`. El entorno fue creado y utilizado; las pruebas y capturas se enlazan en el informe de validación.
2. En su terminal, comprobar que se utiliza Python 3.12. Crear un entorno virtual e instalar las dependencias:

   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements-api.txt
   ```

3. Cargar el ZIP visual propio del Avance 2 en el entorno, fuera del repositorio, e instalarlo con `scripts/preparar_modelo.py`.
4. Generar una clave aleatoria, definirla en `API_KEY` y conservarla fuera del repositorio. Configurar esa misma clave en Secrets de Streamlit. No incluirla en capturas, video, historial compartido ni documento.
5. Arrancar Flask con el lanzador y verificarlo desde una segunda terminal. Instalar `cloudflared` desde la distribución oficial y ejecutar el comando del apartado anterior en otra terminal.
6. Configurar `API_URL` con la dirección real del túnel y desplegar Streamlit. Realizar los escenarios completos de aceptación desde la URL pública.
7. Al terminar las pruebas, detener el Codespace para conservar los recursos incluidos. Reiniciarlo exige volver a iniciar los procesos; si cambia la URL del túnel, actualizar `API_URL`. Los registros confirmados se recuperan con la clave descargable tras reiniciar Flask. Conservar también el ZIP frente a eliminación del Codespace; la conversación y las propuestas visuales no confirmadas no se restauran.

Codespaces es un entorno temporal de desarrollo. La documentación de GitHub indica un tiempo de inactividad predeterminado de 30 minutos y una duración máxima de 12 horas por ejecución. Esta opción sirve para una demostración acompañada y requiere planificar su disponibilidad durante la evaluación. Para acceso continuo se necesita migrar el origen a un alojamiento persistente; el frontend de Streamlit por sí solo no resuelve esa dependencia.

Fuentes técnicas:
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- https://research.google.com/colaboratory/faq.html
- https://developers.cloudflare.com/tunnel/downloads/
- https://docs.github.com/en/codespaces/troubleshooting/troubleshooting-included-usage
- https://docs.github.com/en/codespaces/developing-in-a-codespace/stopping-and-starting-a-codespace

## Reanudación de la instancia instalada

En la terminal del Codespace, dentro de `/workspaces/asistente-cultivos-ia`, cargar la clave existente sin mostrarla y arrancar Flask:

```bash
set -a
source .env
set +a
nohup .venv/bin/python scripts/iniciar_api.py > /tmp/cultivos-api.log 2>&1 &
```

Esperar a que termine la carga de los modelos y comprobar `/health`. En otra terminal iniciar el túnel existente:

```bash
/workspaces/cloudflared tunnel --url http://127.0.0.1:5000
```

Actualizar solo `API_URL` en Secrets de Streamlit con la nueva dirección. Mantener la misma `API_KEY`; nunca copiarla al chat, al repositorio ni al video. Verificar la API con el script y abrir una sesión nueva en la aplicación. No iniciar procesos duplicados si ya están activos.

## Verificación de persistencia incorporada

El script `scripts/verificar_mejoras.py` crea una sesión sintética aislada en su fase `antes` y la recupera en `despues`. El archivo indicado por `--estado` contiene la clave de esa sesión y debe permanecer fuera del repositorio, con permisos privados. Los reportes públicos excluyen esa clave. El servidor requiere las variables existentes `API_URL` y `API_KEY`; no se incluyen en comandos de ejemplo ni evidencias.

Antes de actualizar, respaldar `datos_web` fuera del repositorio. Mantener el mismo `DATA_DIR`; no borrar, mover ni fusionar carpetas de sesiones. Esta actualización conserva el formato de datos anterior. Las verificaciones reales de reinicio, integridad y Excel están en [mejoras_diciembre.md](mejoras_diciembre.md).
