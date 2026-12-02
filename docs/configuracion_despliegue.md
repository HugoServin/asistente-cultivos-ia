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
gunicorn --workers 1 --threads 4 --timeout 120 --bind 127.0.0.1:5000 wsgi:app
```

Antes de exponerlo, `/health` debe devolver `modelos_listos: true`.

## Cloudflare Tunnel

Instalar `cloudflared` desde Cloudflare. Para una demostración temporal:

```bash
cloudflared tunnel --url http://127.0.0.1:5000
```

Copiar la URL HTTPS que muestre el comando a `API_URL` de Streamlit. El túnel y Flask deben permanecer activos. El túnel temporal puede cambiar de dirección al reiniciarlo y no ofrece disponibilidad permanente. Para una URL estable se necesita un origen persistente y un túnel configurado.

## Condiciones para declarar el despliegue completado

- Página accesible desde otra sesión de navegador.
- Creación de muestra, revisión, corrección y guardado.
- Solicitud libre interpretada con SVM y confirmación.
- Clasificación con ResNet50 real, rechazo y asociación confirmada.
- Descarga del respaldo y separación entre dos sesiones.
- Manejo visible de archivo inválido y servidor no disponible.
- Capturas, URL, versiones, tiempos y resultados registrados.

Abrir únicamente la portada de Streamlit no demuestra integración funcional. No se han completado todavía estas pruebas públicas.

## Alojamiento del servidor pendiente de concretar

Colab sirvió para entrenamiento y experimentación. Su ejecución temporal no garantiza que una API siga disponible para la evaluación y sus restricciones deben revisarse antes de utilizarlo como servidor web. La elección de un entorno persistente para Flask sigue pendiente. No se ha contratado ningún servicio ni comprometido gasto.

Fuentes técnicas:
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- https://research.google.com/colaboratory/faq.html
