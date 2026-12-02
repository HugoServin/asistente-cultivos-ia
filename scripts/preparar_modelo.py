"""Instala el paquete visual del Avance 2, verificando su identidad."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

EXPECTED = '6cc600d308165321f50cd98e8c96190521e6c5dae28dec646afc242e1e881f73'

def preparar(paquete, destino):
    destino = Path(destino)
    with zipfile.ZipFile(paquete) as archive:
        # Leer solo nombres esperados, sin extraer rutas arbitrarias del ZIP.
        names = archive.namelist()
        for name in ['resnet50_cultivos.keras', 'config_modelo.json']:
            if names.count(name) != 1:
                raise ValueError('El paquete debe contener exactamente un '+name)
        if archive.getinfo('resnet50_cultivos.keras').file_size > 150_000_000:
            raise ValueError('El archivo de modelo supera el tamaño previsto.')
        config = json.loads(archive.read('config_modelo.json'))
        model = archive.read('resnet50_cultivos.keras')
    digest = hashlib.sha256(model).hexdigest()
    if digest != EXPECTED or config.get('modelo_sha256') != EXPECTED:
        raise ValueError('El modelo no coincide con el verificado en el Avance 2.')
    destino.mkdir(parents=True, exist_ok=True)
    (destino/'resnet50_cultivos.keras').write_bytes(model)
    (destino/'config_modelo.json').write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
    return digest

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paquete', type=Path)
    parser.add_argument('--destino', type=Path, default=Path(__file__).resolve().parents[1]/'models')
    args = parser.parse_args()
    print('Modelo instalado y verificado:', preparar(args.paquete, args.destino))
