"""Entrenamiento aislado. Solo admite un manifiesto revisado con prueba reservada."""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from .dataset import LABELS, audit, digest, load_manifest


def evaluate_predictions(y_true, probability) -> dict:
    y_true = np.asarray(y_true)
    probability = np.asarray(probability, dtype=float).reshape(-1)
    if (y_true.ndim != 1 or len(y_true) != len(probability) or not len(y_true)
            or not set(y_true.tolist()).issubset({0, 1})
            or not np.isfinite(probability).all()
            or np.any((probability < 0) | (probability > 1))):
        raise ValueError("Etiquetas o probabilidades inválidas")
    predictions = (probability >= 0.5).astype(int)
    report = classification_report(y_true, predictions, labels=[0, 1],
                                   target_names=list(LABELS), output_dict=True, zero_division=0)
    return {"accuracy": accuracy_score(y_true, predictions),
            "precision_macro": report["macro avg"]["precision"],
            "recall_macro": report["macro avg"]["recall"],
            "f1_macro": report["macro avg"]["f1-score"],
            "classification_report": report,
            "confusion_matrix": confusion_matrix(y_true, predictions, labels=[0, 1]).tolist(),
            "class_order": list(LABELS), "threshold": 0.5, "n": len(y_true)}


def load_image(path: Path, size: int = 224) -> np.ndarray:
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        image = ImageOps.pad(image, (size, size), method=Image.Resampling.BILINEAR,
                             color=(255, 255, 255))
        # EfficientNet de Keras ya incluye Rescaling: entrada float [0, 255].
        return np.asarray(image, dtype=np.float32)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.epochs < 1 or args.batch_size < 1:
        parser.error("epochs y batch-size deben ser positivos")
    try:
        rows, fields = load_manifest(args.manifest)
        report = audit(rows, args.root, require_splits=True)
    except (ValueError, OSError) as exc:
        report = {"valid": False, "errors": [str(exc)]}
    if not report["valid"]:
        print(json.dumps({"trained": False, "audit": report}, ensure_ascii=False, indent=2))
        return 2
    if args.out.exists():
        parser.error("El directorio de salida ya existe; se conservan los experimentos anteriores")
    protected = Path(__file__).resolve().parents[2]
    out = args.out.resolve()
    if out == protected or out.is_relative_to(protected / "models") or out.is_relative_to(protected / "datos_web"):
        parser.error("La salida no puede apuntar a modelos o registros de producción")
    # Importación diferida: la auditoría falla antes de descargar pesos o consumir GPU.
    try:
        import tensorflow as tf
    except ImportError:
        parser.error("Instalar requirements-training.txt en un entorno de entrenamiento independiente")
    tf.keras.utils.set_random_seed(args.seed)
    tf.config.experimental.enable_op_determinism()
    tf.config.threading.set_inter_op_parallelism_threads(1)
    tf.config.threading.set_intra_op_parallelism_threads(2)
    out.mkdir(parents=True, exist_ok=False)
    (out / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with (out / "manifest.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    config = {"created_utc": datetime.now(timezone.utc).isoformat(),
              "architecture": "EfficientNetB0", "weights": "imagenet", "base_frozen": True,
              "input_shape": [224, 224, 3], "input_range": [0, 255],
              "resize": "aspect-preserving pad, bilinear, white background",
              "labels": LABELS, "seed": args.seed, "epochs_requested": args.epochs,
              "tensorflow_version": tf.__version__, "manifest_sha256": digest(args.manifest),
              "interpretation": "Compatibilidad morfológica preliminar, no identificación taxonómica",
              "deployment_ready": False, "domain_selector_validated": False,
              "unknown_rejection_validated": False, "status": "training"}
    (out / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")

    class Images(tf.keras.utils.PyDataset):
        def __init__(self, selected, shuffle=False):
            super().__init__()
            self.rows = selected
            self.order = np.arange(len(selected))
            self.shuffle = shuffle
            self.rng = np.random.default_rng(args.seed)
            self.on_epoch_end()

        def __len__(self):
            return math.ceil(len(self.rows) / args.batch_size)

        def __getitem__(self, index):
            selected = [self.rows[i] for i in self.order[index * args.batch_size:(index + 1) * args.batch_size]]
            x = np.stack([load_image(args.root / row["path"]) for row in selected])
            y = np.array([LABELS[row["label"]] for row in selected], dtype=np.float32)
            return x, y

        def on_epoch_end(self):
            if self.shuffle:
                self.rng.shuffle(self.order)

    subsets = {split: [r for r in rows if r["split"] == split] for split in ("train", "validation", "test")}
    datasets = {split: Images(selected, shuffle=split == "train") for split, selected in subsets.items()}
    augmentation = tf.keras.Sequential([
        tf.keras.layers.RandomFlip("horizontal_and_vertical", seed=args.seed),
        tf.keras.layers.RandomRotation(0.5, fill_mode="reflect", seed=args.seed + 1),
    ])
    base = tf.keras.applications.EfficientNetB0(weights="imagenet", include_top=False,
                                               input_shape=(224, 224, 3))
    base.trainable = False
    inputs = tf.keras.Input(shape=(224, 224, 3))
    features = base(augmentation(inputs), training=False)
    features = tf.keras.layers.GlobalAveragePooling2D()(features)
    features = tf.keras.layers.Dropout(0.25, seed=args.seed)(features)
    outputs = tf.keras.layers.Dense(1, activation="sigmoid")(features)
    model = tf.keras.Model(inputs, outputs, name="maxima_experimental")
    model.compile(optimizer=tf.keras.optimizers.Adam(1e-3), loss="binary_crossentropy",
                  metrics=["accuracy"])
    history = model.fit(datasets["train"], validation_data=datasets["validation"], epochs=args.epochs,
                        shuffle=False, callbacks=[
                            tf.keras.callbacks.ModelCheckpoint(out / "best.keras", monitor="val_loss", save_best_only=True),
                            tf.keras.callbacks.ModelCheckpoint(out / "last.keras"),
                            tf.keras.callbacks.CSVLogger(out / "history.csv"),
                            tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True),
                            tf.keras.callbacks.TerminateOnNaN(),
                        ])
    if any(not np.isfinite(values).all() for values in history.history.values()):
        raise RuntimeError("Entrenamiento no finito: no se calculan métricas ni se publica el modelo")
    # El checkpoint se selecciona solo por validación; prueba se consulta una vez al final.
    model = tf.keras.models.load_model(out / "best.keras")
    probability = model.predict(datasets["test"], verbose=0).reshape(-1)
    y_true = [LABELS[row["label"]] for row in subsets["test"]]
    metrics = evaluate_predictions(y_true, probability)
    metrics["groups_test"] = len({row["group_id"] for row in subsets["test"]})
    metrics["scope"] = "Prueba reservada del corpus revisado; no valida imágenes desconocidas ni uso general"
    (out / "metrics_test.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    with (out / "predictions_test.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["image_id", "group_id", "y_true", "p_compatible_maxima", "y_pred"])
        for row, label, prob in zip(subsets["test"], y_true, probability):
            writer.writerow([row["image_id"], row["group_id"], label, float(prob), int(prob >= 0.5)])
    config.update(status="evaluated_experiment", epochs_completed=len(history.epoch),
                  model_sha256=digest(out / "best.keras"))
    (out / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"trained": True, "deployment_ready": False, "metrics": metrics}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
