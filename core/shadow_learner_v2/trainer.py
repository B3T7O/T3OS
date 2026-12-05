import json
import os
from pathlib import Path

import numpy as np

from . import config
from .dataset import build_dataset, temporal_split
from .model import ShadowModel

def atomic_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)

def main():
    config.DATA.mkdir(parents=True, exist_ok=True)

    rows = build_dataset()
    splits = temporal_split(rows)
    train = splits["train"]

    state_path = config.DATA / "state.json"
    model_path = config.DATA / "model.npz"

    state = {
        "version": config.VERSION,
        "completed_batches": 0,
        "processed": 0,
        "last_signal_id": None
    }

    model = ShadowModel()

    if state_path.exists() and model_path.exists():
        state = json.loads(state_path.read_text())
        model.load(model_path)

    start = state["processed"]

    if start > len(train):
        raise ValueError("Estado incompatible con dataset actual")

    for offset in range(start, len(train), config.BATCH_SIZE):
        batch = train[offset:offset + config.BATCH_SIZE]

        X = np.array([x["features"] for x in batch])
        y = np.array([x["target"] for x in batch])

        model.train_batch(X, y, epochs=10)

        model.save(model_path)

        state["processed"] = offset + len(batch)
        state["completed_batches"] += 1
        state["last_signal_id"] = batch[-1]["signal_id"]

        atomic_json(state_path, state)

        print(
            f"Lote {state['completed_batches']} | "
            f"Procesados {state['processed']}/{len(train)}",
            flush=True
        )

    print("ENTRENAMIENTO FINALIZADO")
    print("Modelo:", model_path)
    print("Estado:", state_path)

if __name__ == "__main__":
    main()
