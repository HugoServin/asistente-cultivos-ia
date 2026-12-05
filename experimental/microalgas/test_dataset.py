"""Datos artificiales únicamente para probar código, nunca para métricas biológicas."""
import copy
import csv
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, PngImagePlugin

from .dataset import LABELS, REQUIRED, assign_splits, audit, digest, load_manifest
from .train import evaluate_predictions, load_image


@pytest.fixture
def corpus(tmp_path):
    rows = []
    rng = np.random.default_rng(716)
    for label in LABELS:
        for group in range(8):
            for view in range(2):
                rid = f"{label}_{group}_{view}"
                path = tmp_path / f"{rid}.png"
                Image.fromarray(rng.integers(0, 256, (48, 64, 3), dtype=np.uint8)).save(path)
                positive = label == "compatible_maxima"
                rows.append(dict(image_id=rid, path=path.name, label=label,
                                 original_taxon="Arthrospira maxima" if positive else "Chlorella vulgaris",
                                 accepted_taxon="Limnospira maxima" if positive else "Chlorella vulgaris",
                                 taxonomy_evidence="https://example.org/taxonomy", strain_id="TEST_ONLY",
                                 culture_id=f"{label}_{group}", acquisition_id=f"{label}_{group}_{view}",
                                 group_id=f"{label}_{group}", source_id="SYNTHETIC_UNIT_TEST",
                                 source_url="https://example.org/fixture", author="unit test",
                                 license="CC0-1.0", license_evidence="https://example.org/fixture",
                                 rights_reviewed="yes", taxonomy_reviewed="yes", image_reviewed="yes",
                                 split="", sha256=digest(path), notes="SYNTHETIC_UNIT_TEST"))
    return rows, tmp_path


def test_empty_manifest_blocks():
    report = audit([], Path("."), True)
    assert not report["valid"]
    assert any("entrenamiento bloqueado" in e for e in report["errors"])


def test_split_reproducible_and_groups_isolated(corpus):
    rows, root = corpus
    assigned = assign_splits(rows)
    assert assigned == assign_splits(rows)
    assert audit(assigned, root, True)["valid"]
    for group in {r["group_id"] for r in rows}:
        assert len({r["split"] for r in assigned if r["group_id"] == group}) == 1
    assert not any(r["split"] for r in rows)
    with pytest.raises(ValueError, match="Ya hay particiones"):
        assign_splits(assigned)


@pytest.mark.parametrize("field,value,message", [
    ("original_taxon", "Arthrospira platensis", "platensis no puede"),
    ("license", "CC-BY-NC-ND-4.0", "licencia pendiente"),
    ("rights_reviewed", "no", "rights_reviewed"),
    ("taxonomy_reviewed", "no", "taxonomy_reviewed"),
    ("image_reviewed", "no", "image_reviewed"),
    ("sha256", "0" * 64, "SHA-256"),
    ("path", "../outside.png", "ruta fuera"),
    ("source_url", "", "source_url"),
])
def test_bad_provenance_blocks(corpus, field, value, message):
    rows, root = corpus
    rows[-1][field] = value
    report = audit(rows, root)
    assert not report["valid"]
    assert any(message in e for e in report["errors"])


def test_synonym_requires_strain_and_preserves_original(corpus):
    rows, root = corpus
    rows[-1].update(original_taxon="Limnospira indica", strain_id="")
    assert any("requiere cepa" in e for e in audit(rows, root)["errors"])
    rows[-1]["strain_id"] = "TEST_ONLY_PCC8005"
    assert audit(rows, root)["valid"]
    assert rows[-1]["original_taxon"] == "Limnospira indica"


def test_cross_split_culture_leakage(corpus):
    rows, root = corpus
    rows = assign_splits(rows)
    rows[0]["split"] = "test" if rows[1]["split"] != "test" else "train"
    assert any("Fuga" in e for e in audit(rows, root, True)["errors"])
    rows[0]["group_id"] = "fake_independence"
    assert any("dividido entre grupos" in e for e in audit(rows, root, True)["errors"])


def test_duplicate_with_different_metadata(corpus):
    rows, root = corpus
    path = root / "copy.png"
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("comment", "different bytes, same pixels")
    with Image.open(root / rows[0]["path"]) as image:
        image.save(path, pnginfo=metadata)
    duplicate = copy.deepcopy(rows[0])
    duplicate.update(image_id="duplicate", path=path.name, sha256=digest(path))
    assert any("imagen duplicada" in e for e in audit(rows + [duplicate], root)["errors"])


def test_rotated_copy_across_groups_rejected(corpus):
    rows, root = corpus
    path = root / rows[2]["path"]
    with Image.open(root / rows[0]["path"]) as image:
        image.rotate(90, expand=True).save(path)
    rows[2]["sha256"] = digest(path)
    assert audit(rows, root)["near_duplicate_pairs"]


def test_corrupt_image_blocks(corpus):
    rows, root = corpus
    path = root / rows[0]["path"]
    path.write_bytes(b"not an image")
    rows[0]["sha256"] = digest(path)
    assert any("imagen no utilizable" in e for e in audit(rows, root)["errors"])


def test_metrics_order_and_input_validation():
    result = evaluate_predictions([0, 0, 1, 1], [0.1, 0.8, 0.7, 0.9])
    assert result["confusion_matrix"] == [[1, 1], [0, 2]]
    assert result["accuracy"] == 0.75
    assert result["precision_macro"] == pytest.approx(5 / 6)
    assert result["recall_macro"] == 0.75
    assert result["f1_macro"] == pytest.approx((2 / 3 + 0.8) / 2)
    with pytest.raises(ValueError):
        evaluate_predictions([0], [float("nan")])


def test_preprocessing_keeps_255_scale_and_aspect(tmp_path):
    path = tmp_path / "white.png"
    Image.new("RGB", (50, 100), (255, 255, 255)).save(path)
    values = load_image(path)
    assert values.shape == (224, 224, 3)
    assert values.dtype == np.float32
    assert values.min() == values.max() == 255


def test_empty_manifest_does_not_import_tensorflow_or_create_model(tmp_path):
    manifest = tmp_path / "empty.csv"
    with manifest.open("w", newline="") as stream:
        csv.writer(stream).writerow(sorted(REQUIRED | {"split"}))
    out = tmp_path / "run"
    result = subprocess.run([sys.executable, "-m", "experimental.microalgas.train", str(manifest),
                             "--root", str(tmp_path), "--out", str(out)], capture_output=True, text=True)
    assert result.returncode == 2
    assert '"trained": false' in result.stdout
    assert not out.exists()


def test_missing_columns_are_rejected(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("image_id,path\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Columnas faltantes"):
        load_manifest(path)


def owner_rows(rows, root):
    """Referencia ficticia para probar el validador, no una autorización real."""
    (root / "evidence.json").write_text('{"test_fixture_only": true}', encoding="utf-8")
    for row in rows:
        row.update(provenance_kind="owner", source_ref="private:evidence.json",
                   source_url="", taxonomy_evidence="private:evidence.json",
                   license_evidence="private:evidence.json", license="PRIVATE-PROJECT-USE")
    return rows


def test_private_provenance_does_not_require_publication(corpus):
    rows, root = corpus
    rows = owner_rows(rows, root)
    assert audit(rows, root)["valid"]
    assert all(not row["source_url"] for row in rows)


def test_public_manifest_with_empty_optional_columns(corpus):
    rows, root = corpus
    for row in rows:
        row.update(provenance_kind="", source_ref="")
    assert audit(rows, root)["valid"]


@pytest.mark.parametrize("field,value,message", [
    ("source_ref", "private:missing.json", "inexistente"),
    ("taxonomy_evidence", "private:../outside.json", "fuera"),
    ("license_evidence", "", "license_evidence"),
    ("license", "CC0-1.0", "permiso PRIVATE"),
    ("provenance_kind", "unreviewed", "provenance_kind"),
])
def test_private_provenance_still_requires_evidence(corpus, field, value, message):
    rows, root = corpus
    rows = owner_rows(rows, root)
    rows[-1][field] = value
    report = audit(rows, root)
    assert not report["valid"]
    assert any(message in error for error in report["errors"])


def test_unknown_cultures_are_one_group_not_independent_images(corpus):
    rows, root = corpus
    rows = owner_rows([r for r in rows if r["label"] == "compatible_maxima"], root)
    for row in rows:
        row.update(group_id="unresolved_collection", culture_id="unknown_multiple",
                   acquisition_id="unknown")
    report = audit(rows, root)
    assert not report["valid"]
    assert report["groups_by_class"]["compatible_maxima"] == 1
    assert report["groups_by_class"]["no_compatible"] == 0
