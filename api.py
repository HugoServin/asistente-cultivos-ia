"""API de demostración. Un proceso, sesiones aisladas y modelos compartidos."""
import os, secrets, threading, time, uuid, logging, tempfile, json, hashlib, re
from pathlib import Path
from functools import wraps
from collections import Counter
from flask import Flask, request, jsonify, g, send_file
from werkzeug.exceptions import HTTPException
from PIL import Image, UnidentifiedImageError
from agente import AgenteCultivos
from almacenamiento import clave_valida, sesion_existente, marcar_sesion, excel_integral

ROOT = Path(__file__).resolve().parent

def create_app(modelo_texto=None, modelo_visual=None, data_dir=None, api_key=None):
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024
    key = api_key or os.environ.get('API_KEY')
    if not key: raise RuntimeError('Configura API_KEY antes de iniciar el servidor.')
    carpeta = Path(data_dir or os.environ.get('DATA_DIR', ROOT/'datos_web'))
    carpeta.mkdir(parents=True, exist_ok=True)
    sessions = {}; registry_lock = threading.Lock(); inference_lock = threading.Lock()
    metrics_lock = threading.Lock(); counts = Counter(); timings = []
    ready_error = None
    if modelo_texto is None or modelo_visual is None:
        try:
            import joblib
            from multimodal import ClasificadorVisual
            modelo_texto = joblib.load(ROOT/'models/modelo_intenciones_v2.joblib')
            modelo_visual = ClasificadorVisual(ROOT/'models/resnet50_cultivos.keras', ROOT/'models/config_modelo.json')
        except Exception:
            logging.exception('No se pudieron cargar los modelos')
            ready_error = 'Los modelos no están disponibles. Revisa la configuración del servidor.'

    @app.before_request
    def before():
        g.start = time.perf_counter(); g.request_id = uuid.uuid4().hex
        if request.path != '/health':
            supplied = request.headers.get('Authorization', '')
            if not secrets.compare_digest(supplied, 'Bearer '+key):
                return jsonify(error='Acceso no autorizado.'), 401

    @app.after_request
    def after(response):
        elapsed = (time.perf_counter()-g.start)*1000
        with metrics_lock:
            counts[str(response.status_code)] += 1
            timings.append(elapsed)
            del timings[:-1000]
        response.headers['X-Request-ID'] = g.request_id
        response.headers['Cache-Control'] = 'no-store'
        app.logger.info('request_id=%s method=%s route=%s status=%s ms=%.2f',
                        g.request_id, request.method, request.url_rule, response.status_code, elapsed)
        return response

    @app.errorhandler(Exception)
    def error(exc):
        if isinstance(exc, HTTPException):
            message = 'El archivo supera el límite de 10 MB.' if exc.code == 413 else 'Solicitud HTTP no válida.'
            return jsonify(error=message, request_id=g.request_id), exc.code
        app.logger.exception('Fallo request_id=%s', g.request_id)
        return jsonify(error='No se pudo completar la operación. Conserva el identificador y vuelve a consultar el estado antes de repetirla.', request_id=g.request_id), 500

    def obtener_sesion(sid):
        if not clave_valida(sid): return None
        carpeta_sesion = carpeta/csid(sid)
        with registry_lock:
            if sid not in sessions:
                if not sesion_existente(carpeta_sesion): return None
                if ready_error: return None
                sessions[sid] = {'bot': AgenteCultivos(modelo_texto, modelo_visual, carpeta_sesion),
                                 'lock': threading.RLock()}
            return sessions[sid]

    def with_session(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            sid = request.headers.get('X-Session-ID', '')
            entry = obtener_sesion(sid)
            if entry is None:
                return jsonify(error='No se encontró esta sesión. Recupera tus registros con su clave o inicia una nueva.'), 410
            with entry['lock']:
                # Repetir una solicitud identificada no vuelve a ejecutar su escritura.
                ident = request.headers.get('Idempotency-Key') if request.method == 'POST' else None
                receipt = None
                if ident:
                    if not re.fullmatch(r'[A-Za-z0-9_-]{16,80}', ident):
                        return jsonify(error='Identificador de operación inválido.'), 400
                    payload = request.get_data() if request.path != '/images' else b''
                    if request.path == '/images':
                        file = request.files.get('imagen')
                        if file:
                            payload = file.read(); file.seek(0)
                    fingerprint = hashlib.sha256(request.path.encode()+b'\0'+payload).hexdigest()
                    receipt_dir = entry['bot'].carpeta/'operaciones'
                    receipt_dir.mkdir(exist_ok=True)
                    receipt = receipt_dir/(hashlib.sha256(ident.encode()).hexdigest()+'.json')
                    if receipt.exists():
                        previous = json.loads(receipt.read_text(encoding='utf-8'))
                        if previous['huella'] != fingerprint:
                            return jsonify(error='Esta operación ya se usó con otro contenido.'), 409
                        return jsonify(previous['respuesta']), previous['estado']
                response = app.make_response(fn(entry['bot'], *args, **kwargs))
                if receipt is not None and response.status_code < 300:
                    tmp = receipt.with_suffix('.tmp')
                    tmp.write_text(json.dumps({'huella':fingerprint, 'respuesta':response.get_json(),
                                              'estado':response.status_code}, ensure_ascii=False), encoding='utf-8')
                    tmp.replace(receipt)
                return response
        return wrapped

    def snapshot(bot, message=None):
        result = {'estado': bot.estado_publico()}
        if message is not None: result['respuesta'] = message
        if bot.visual_pendiente:
            result['prediccion'] = {k:v for k,v in bot.visual_pendiente.items() if k != 'ruta_temporal'}
        return result

    @app.get('/health')
    def health():
        return jsonify(status='ready' if ready_error is None else 'unavailable', modelos_listos=ready_error is None), 200 if ready_error is None else 503

    @app.post('/sessions')
    def new_session():
        if ready_error: return jsonify(error=ready_error), 503
        with registry_lock:
            if len(sessions) >= 100: return jsonify(error='Se alcanzó el límite de sesiones de esta demostración.'), 503
            sid = secrets.token_urlsafe(32)
            bot = AgenteCultivos(modelo_texto, modelo_visual, carpeta/csid(sid))
            marcar_sesion(bot.carpeta)
            sessions[sid] = {'bot': bot, 'lock': threading.RLock()}
        return jsonify(session_id=sid, **snapshot(bot, bot.ejecutar('ayuda'))), 201

    @app.post('/sessions/recover')
    def recover_session():
        if ready_error: return jsonify(error=ready_error), 503
        payload = request.get_json(silent=True)
        sid = payload.get('clave') if isinstance(payload, dict) else None
        entry = obtener_sesion(sid)
        if entry is None: return jsonify(error='Clave de recuperación no válida o registros no disponibles.'), 404
        with entry['lock']:
            bot = entry['bot']
            message = ('Registros recuperados. Escribe muestras para consultarlos o nuevo para registrar otra muestra. '
                       'Si había una captura sin guardar antes del reinicio, escribe recuperar captura.')
            return jsonify(session_id=sid, **snapshot(bot, message))

    @app.get('/state')
    @with_session
    def state(bot): return jsonify(snapshot(bot))

    @app.post('/chat')
    @with_session
    def chat(bot):
        payload = request.get_json(silent=True)
        text = payload.get('texto') if isinstance(payload, dict) else None
        if not isinstance(text,str) or not text.strip() or len(text)>2000:
            return jsonify(error='Escribe un mensaje de 1 a 2000 caracteres.'), 400
        return jsonify(snapshot(bot, bot.responder(text)))

    @app.post('/images')
    @with_session
    def image(bot):
        if not bot.esperando_imagen: return jsonify(error='Guarda y selecciona una muestra antes de cargar la imagen.'), 409
        uploaded = request.files.get('imagen')
        if uploaded is None: return jsonify(error='Selecciona una imagen.'), 400
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'entrada'
            uploaded.save(path)
            try:
                with Image.open(path) as im:
                    if im.width*im.height > 20_000_000: raise ValueError('La imagen supera 20 megapíxeles.')
                    im.verify()
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
                return jsonify(error='Archivo de imagen inválido o demasiado grande. Usa JPG, PNG o WEBP de hasta 20 megapíxeles.'), 422
            with inference_lock:
                return jsonify(snapshot(bot, bot.recibir_imagen(path)))

    @app.get('/records')
    @with_session
    def records(bot):
        bot.actualizar_ids()
        return jsonify(muestras=[dict(r, id_corto=bot.ids_cortos[k]) for k,r in bot.base.registros.items()],
                       clasificaciones=bot.registros_visuales)

    @app.get('/export')
    @with_session
    def export(bot):
        import zipfile, io
        if not bot.base.registros: return jsonify(error='Todavía no hay registros guardados.'), 409
        integral = excel_integral(bot).getvalue()
        stream = io.BytesIO()
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('cultivos_integral.xlsx', integral)
            for path in bot.carpeta.rglob('*'):
                if (path.is_file() and path.name not in {'imagen_pendiente.png','sesion.json','cultivos_integral.xlsx'}
                        and 'operaciones' not in path.relative_to(bot.carpeta).parts and path.suffix != '.tmp'):
                    z.write(path,path.relative_to(bot.carpeta))
        stream.seek(0)
        return send_file(stream,mimetype='application/zip',as_attachment=True,download_name='respaldo_cultivos.zip')

    @app.get('/export.xlsx')
    @with_session
    def export_excel(bot):
        if not bot.base.registros and not bot.registros_visuales:
            return jsonify(error='Todavía no hay registros guardados.'), 409
        try: stream = excel_integral(bot)
        except ValueError as error: return jsonify(error=str(error)), 422
        return send_file(stream, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                         as_attachment=True, download_name='cultivos_integral.xlsx')

    @app.get('/metrics')
    def metrics():
        with metrics_lock:
            values=sorted(timings)
            return jsonify(peticiones_por_estado=dict(counts), ventana=len(values),
                           latencia_ms_media=sum(values)/len(values) if values else 0,
                           latencia_ms_p95=values[min(len(values)-1,int(len(values)*.95))] if values else 0)
    return app

def csid(sid):
    import hashlib
    return hashlib.sha256(sid.encode()).hexdigest()
