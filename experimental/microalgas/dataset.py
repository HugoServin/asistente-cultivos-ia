"""Audita originales y separa grupos; no descarga ni cambia etiquetas taxonómicas."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from PIL import Image, ImageOps
from sklearn.model_selection import GroupShuffleSplit

LABELS = {"no_compatible": 0, "compatible_maxima": 1}
SPLITS = ("train", "validation", "test")
REQUIRED = set(
    "image_id path label original_taxon accepted_taxon taxonomy_evidence "
    "culture_id acquisition_id group_id source_id source_url author license "
    "license_evidence rights_reviewed taxonomy_reviewed image_reviewed sha256".split()
)
LICENSES = {"CC0-1.0", "PDM-1.0", "CC-BY-4.0", "CC-BY-SA-4.0",
            "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
DIRECT_NAMES = {"arthrospira maxima", "limnospira maxima", "spirulina maxima"}
REVIEW_NAMES = {"limnospira fusiformis", "arthrospira fusiformis",
                "spirulina fusiformis", "limnospira indica", "arthrospira indica"}
PRIVATE_PERMISSION = "PRIVATE-PROJECT-USE"


def evidence_problem(reference: str, root: Path, allow_private: bool) -> str | None:
    """Comprueba trazabilidad local; no certifica el contenido de la evidencia."""
    if reference.startswith("private:"):
        if not allow_private:
            return "una fuente pública requiere referencia pública HTTP(S)"
        relative = Path(reference.removeprefix("private:"))
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root.resolve()):
            return "referencia privada fuera del directorio de datos"
        if not path.is_file() or not 0 < path.stat().st_size <= 2 * 1024 * 1024:
            return "referencia privada inexistente, vacía o mayor de 2 MiB"
        return None
    parsed = urlparse(reference)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return "requiere referencia HTTP(S) o privada documentada según procedencia"
    return None


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_manifest(path: Path) -> tuple[list[dict], list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        rows = [{k: (v or "").strip() for k, v in row.items() if k}
                for row in reader]
    missing = REQUIRED - set(fields)
    if missing:
        raise ValueError("Columnas faltantes: " + ", ".join(sorted(missing)))
    return rows, fields


def image_signature(path: Path) -> tuple[str, list[int], tuple[int, int]]:
    if path.stat().st_size > 25 * 1024 * 1024:
        raise ValueError("Archivo mayor de 25 MiB; revisar preparación del original")
    with Image.open(path) as image:
        if getattr(image, "n_frames", 1) != 1:
            raise ValueError("El archivo debe contener una imagen original individual")
        if image.width * image.height > 20_000_000:
            raise ValueError("Imagen mayor de 20 megapíxeles; revisar preparación del original")
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.load()
        if min(image.size) < 32:
            raise ValueError("Imagen menor de 32 píxeles por lado")
        pixhash = hashlib.sha256(str(image.size).encode() + image.tobytes()).hexdigest()
        # Heurística conservadora: no sustituye revisión visual ni trazabilidad.
        signatures = []
        for mirrored in (image, ImageOps.mirror(image)):
            for angle in (0, 90, 180, 270):
                small = mirrored.rotate(angle, expand=True).convert("L").resize((9, 8))
                values = np.asarray(small)
                bits = (values[:, 1:] > values[:, :-1]).ravel()
                signatures.append(int.from_bytes(np.packbits(bits).tobytes(), "big"))
        return pixhash, signatures, image.size


def audit(rows: list[dict], root: Path, require_splits: bool = False) -> dict:
    root = root.resolve()
    errors, items = [], []
    seen_ids, seen_paths, seen_hashes, seen_pixels = set(), set(), {}, {}
    origins = defaultdict(set)
    for rownum, row in enumerate(rows, 2):
        rid = row.get("image_id", f"fila {rownum}")
        provenance = row.get("provenance_kind") or "public"
        owner_source = provenance == "owner"
        required = REQUIRED - {"source_url"} if owner_source else REQUIRED
        problems = [f"falta {key}" for key in required if not row.get(key)]
        if provenance not in {"public", "owner"}:
            problems.append("provenance_kind debe ser public u owner")
        for key in ("rights_reviewed", "taxonomy_reviewed", "image_reviewed"):
            if row.get(key) != "yes":
                problems.append(f"{key} debe ser yes tras revisión documentada")
        if owner_source and row.get("license") != PRIVATE_PERMISSION:
            problems.append("fuente propia requiere permiso PRIVATE-PROJECT-USE documentado")
        elif not owner_source and row.get("license") not in LICENSES:
            problems.append("licencia pendiente o no admitida para este flujo")
        source_key = "source_ref" if owner_source else "source_url"
        for key in (source_key, "taxonomy_evidence", "license_evidence"):
            problem = evidence_problem(row.get(key, ""), root, owner_source)
            if problem:
                problems.append(f"{key}: {problem}")
        label = row.get("label")
        original = row.get("original_taxon", "").casefold()
        accepted = row.get("accepted_taxon", "").casefold()
        if label not in LABELS:
            problems.append("clase desconocida")
        if label == "compatible_maxima":
            if "platensis" in original:
                problems.append("platensis no puede sustituir a maxima")
            if accepted != "limnospira maxima":
                problems.append("la clase positiva requiere taxón aceptado Limnospira maxima")
            if original not in DIRECT_NAMES | REVIEW_NAMES:
                problems.append("nombre original fuera de la lista revisada")
            if original in REVIEW_NAMES and not row.get("strain_id"):
                problems.append("sinónimo heterotípico requiere cepa y evidencia de equivalencia")
        elif label == "no_compatible" and accepted in DIRECT_NAMES | REVIEW_NAMES:
            problems.append("taxón positivo o sinónimo colocado como negativo")
        split = row.get("split", "")
        if split and split not in SPLITS:
            problems.append("partición desconocida")
        if require_splits and split not in SPLITS:
            problems.append("falta partición")
        if rid in seen_ids:
            problems.append("image_id duplicado")
        seen_ids.add(rid)
        relative = Path(row.get("path", ""))
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root):
            problems.append("ruta fuera del directorio de datos")
        elif not path.is_file():
            problems.append("archivo inexistente")
        else:
            try:
                file_hash = digest(path)
                pixel_hash, signatures, size = image_signature(path)
                if row.get("sha256") != file_hash:
                    problems.append("SHA-256 no coincide con el original")
                if path in seen_paths:
                    problems.append("ruta repetida")
                if file_hash in seen_hashes or pixel_hash in seen_pixels:
                    problems.append("imagen duplicada (archivo o píxeles)")
                seen_paths.add(path)
                seen_hashes[file_hash], seen_pixels[pixel_hash] = rid, rid
                items.append({**row, "_path": str(path), "_signatures": signatures,
                              "_width": size[0], "_height": size[1]})
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                problems.append(f"imagen no utilizable: {exc}")
        for kind in ("culture_id", "acquisition_id"):
            origins[(row.get("source_id"), kind, row.get(kind))].add(row.get("group_id"))
        errors.extend(f"{rid}: {problem}" for problem in sorted(problems))
    for origin, groups in origins.items():
        if len(groups) > 1:
            errors.append(f"Origen {origin} dividido entre grupos: {sorted(groups)}")
    near_pairs = []
    for i, item in enumerate(items):
        for other in items[:i]:
            if item.get("group_id") == other.get("group_id"):
                continue
            distance = min((a ^ b).bit_count() for a in item["_signatures"]
                           for b in other["_signatures"])
            if distance <= 4:
                near_pairs.append([other["image_id"], item["image_id"], distance])
    if near_pairs:
        errors.append(f"{len(near_pairs)} pares visualmente similares entre grupos: revisar antes de separar")
    group_splits = defaultdict(set)
    for row in rows:
        if row.get("split"):
            group_splits[row.get("group_id")].add(row["split"])
    for group, splits in group_splits.items():
        if len(splits) > 1:
            errors.append(f"Fuga de información: grupo {group} aparece en {sorted(splits)}")
    groups_by_class = {label: len({r.get("group_id") for r in rows if r.get("label") == label})
                       for label in LABELS}
    for label, count in groups_by_class.items():
        if count < 3:
            errors.append(f"{label}: {count} grupos; se necesitan al menos 3 para una partición técnica")
    if require_splits:
        for split in SPLITS:
            if {r.get("label") for r in rows if r.get("split") == split} != set(LABELS):
                errors.append(f"{split}: deben estar presentes ambas clases")
    if not rows:
        errors.append("El manifiesto no contiene imágenes revisadas; entrenamiento bloqueado")
    return {"valid": not errors, "errors": errors, "images": len(rows),
            "groups_by_class": groups_by_class,
            "counts": dict(Counter(r.get("label") for r in rows)),
            "split_counts": {s: dict(Counter(r.get("label") for r in rows if r.get("split") == s))
                             for s in SPLITS},
            "near_duplicate_pairs": near_pairs[:100],
            "warnings": ["Tres grupos por clase es un mínimo técnico, no suficiencia científica.",
                         "La auditoría automática no certifica etiquetas, licencias ni independencia.",
                         "La comparación de similitud es una heurística; puede omitir recortes o marcar falsos pares."]}


def assign_splits(rows: list[dict], seed: int = 42) -> list[dict]:
    if any(row.get("split") for row in rows):
        raise ValueError("Ya hay particiones: no reasignar una prueba reservada")
    labels = np.array([row["label"] for row in rows])
    groups = np.array([row["group_id"] for row in rows])
    indices = np.arange(len(rows))
    best = None
    # Se elige por conteos de clases y grupos, nunca por predicciones o imágenes.
    for offset in range(100):
        train, rest = next(GroupShuffleSplit(n_splits=1, test_size=0.30,
                          random_state=seed + offset).split(indices, labels, groups))
        if len(set(groups[rest])) < 2:
            continue
        val_local, test_local = next(GroupShuffleSplit(n_splits=1, test_size=0.5,
                                    random_state=seed + offset).split(rest, labels[rest], groups[rest]))
        partitions = (train, rest[val_local], rest[test_local])
        if any(set(labels[ix]) != set(LABELS) for ix in partitions):
            continue
        score = sum(abs(sum(labels[ix] == label) / sum(labels == label) - ratio)
                    for ix, ratio in zip(partitions, (0.7, 0.15, 0.15)) for label in LABELS)
        if best is None or score < best[0]:
            best = score, partitions
    if best is None:
        raise ValueError("No se logró separar grupos con ambas clases; se requieren más grupos independientes")
    result = [dict(row) for row in rows]
    for split, indices in zip(SPLITS, best[1]):
        for index in indices:
            result[index]["split"] = split
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--require-splits", action="store_true")
    parser.add_argument("--split-out", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    try:
        rows, fields = load_manifest(args.manifest)
        report = audit(rows, args.root, args.require_splits)
        if report["valid"] and args.split_out:
            rows = assign_splits(rows, args.seed)
            report = audit(rows, args.root, True)
            if report["valid"]:
                with args.split_out.open("x", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(fields + ["split"])))
                    writer.writeheader()
                    writer.writerows(rows)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["valid"] else 2
    except (ValueError, OSError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
