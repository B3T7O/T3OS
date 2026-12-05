import json
import numpy as np

from . import config
from .dataset import build_dataset, temporal_split
from .model import ShadowModel


def main():
    rows = build_dataset()
    splits = temporal_split(rows)

    train = splits["train"]
    model = ShadowModel()
    model.load(config.DATA / "model.npz")

    y_train = np.array([x["target"] for x in train])
    majority = np.where(y_train > 3, 0, np.where(y_train < -3, 2, 1))
    majority_class = np.bincount(majority, minlength=3).argmax()

    print("===== SHADOW V2: AUDITORIA COMPARATIVA =====")

    for name in ["validation", "test"]:
        part = splits[name]
        X = np.array([x["features"] for x in part])
        y = np.array([x["target"] for x in part])

        pred, probs = model.predict(X)

        actual = np.where(y > 3, 0, np.where(y < -3, 2, 1))
        predicted = probs.argmax(axis=1)

        baseline_pred = np.full(len(y), y_train.mean())
        baseline_class = np.full(len(y), majority_class)

        print(f"\n===== {name.upper()} =====")
        print("Registros:", len(y))
        print("Media objetivo:", round(float(y.mean()), 4))

        print("\nREGRESION")
        print("V2 MAE:", round(float(np.mean(np.abs(y-pred))), 4))
        print("V2 RMSE:", round(float(np.sqrt(np.mean((y-pred)**2))), 4))
        print("Baseline MAE:", round(float(np.mean(np.abs(y-baseline_pred))), 4))
        print("Baseline RMSE:", round(float(np.sqrt(np.mean((y-baseline_pred)**2))), 4))

        print("\nCLASIFICACION")
        print("V2 accuracy:", round(float(np.mean(actual == predicted)), 4))
        print("Baseline accuracy:", round(float(np.mean(actual == baseline_class)), 4))
        print("Clase mayoritaria:", int(majority_class))

        print("\nERRORES POR CLASE")
        for cls, label in [(0, "positivo"), (1, "neutral"), (2, "negativo")]:
            mask = actual == cls
            if mask.any():
                print(
                    label,
                    "muestras:", int(mask.sum()),
                    "accuracy:", round(float(np.mean(predicted[mask] == cls)), 4),
                    "MAE:", round(float(np.mean(np.abs(y[mask]-pred[mask]))), 4)
                )

        worst = np.argsort(np.abs(y-pred))[-5:][::-1]
        print("\nCINCO MAYORES ERRORES")
        for i in worst:
            print({
                "signal_id": part[i]["signal_id"],
                "real": round(float(y[i]), 4),
                "prediccion": round(float(pred[i]), 4),
                "error": round(float(abs(y[i]-pred[i])), 4)
            })

    print("\nAUDITORIA COMPLETADA. MODELO ORIGINAL INTACTO.")


if __name__ == "__main__":
    main()
