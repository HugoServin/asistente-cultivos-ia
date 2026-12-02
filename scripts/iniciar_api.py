"""Arranca Flask con Gunicorn después de comprobar clave, versión y modelos."""
import hashlib
import importlib.util
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = "6cc600d308165321f50cd98e8c96190521e6c5dae28dec646afc242e1e881f73"


def main():
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Utiliza Python 3.12 para reproducir el entorno validado.")
    if len(os.environ.get("API_KEY", "")) < 32:
        raise SystemExit("Define API_KEY con una clave aleatoria de al menos 32 caracteres.")
    for module in ("gunicorn", "flask", "tensorflow", "sklearn", "nltk", "PIL", "openpyxl"):
        if importlib.util.find_spec(module) is None:
            raise SystemExit("Faltan dependencias. Ejecuta: python -m pip install -r requirements-api.txt")
    for name in ("modelo_intenciones_v2.joblib", "config_modelo.json", "resnet50_cultivos.keras"):
        if not (ROOT / "models" / name).is_file():
            raise SystemExit("Falta " + name + ". Instala el paquete visual con scripts/preparar_modelo.py.")
    with (ROOT / "models/resnet50_cultivos.keras").open("rb") as model:
        if hashlib.file_digest(model, "sha256").hexdigest() != EXPECTED:
            raise SystemExit("El modelo visual no coincide con el modelo verificado del proyecto.")
    os.chdir(ROOT)
    # Un solo proceso: el registro de sesiones de esta versión está en memoria.
    # El puerto queda en localhost; Cloudflare comunica con este origen.
    os.execv(sys.executable, [sys.executable, "-m", "gunicorn", "--workers", "1",
                             "--threads", "4", "--timeout", "120", "--bind",
                             "127.0.0.1:5000", "wsgi:app"])


if __name__ == "__main__":
    main()
