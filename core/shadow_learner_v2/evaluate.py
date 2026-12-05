import json
import numpy as np

from . import config
from .dataset import build_dataset, temporal_split
from .model import ShadowModel

def main():
    rows = build_dataset()
    splits = temporal_split(rows)

    model = ShadowModel()
    model.load(config.DATA / "model.npz")

    output = config.DATA / "predictions.jsonl"
    results = []

    with output.open("w", encoding="utf-8") as f:
        for name in ["validation", "test"]:
            part = splits[name]
            X = np.array([x["features"] for x in part])
            y = np.array([x["target"] for x in part])

            pred, probs = model.predict(X)
            mae = np.mean(np.abs(pred-y))
            rmse = np.sqrt(np.mean((pred-y)**2))

            actual = np.where(y > 3, 0, np.where(y < -3, 2, 1))
            predicted = probs.argmax(axis=1)

            accuracy = np.mean(actual == predicted)

            result = {
                "partition": name,
                "samples": len(y),
                "mae": float(mae),
                "rmse": float(rmse),
                "accuracy": float(accuracy)
            }
            results.append(result)

            for row, value, probabilities in zip(part, pred, probs):
                f.write(json.dumps({
                    "signal_id": row["signal_id"],
                    "prediction": float(value),
                    "probabilities": probabilities.tolist()
                }) + "\n")

    metrics = {
        "version": config.VERSION,
        "results": results
    }

    (config.DATA / "metrics.json").write_text(
        json.dumps(metrics, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(metrics, indent=2))

if __name__ == "__main__":
    main()
