import json
import numpy as np

from collections import Counter
from . import config
from .dataset import build_dataset, temporal_split


def describe(name, values):
    a = np.asarray(values, dtype=float)
    print(f"\n{name}")
    for p in [0, 25, 50, 75, 90, 95, 99, 100]:
        print(f" P{p}: {np.percentile(a, p):.4f}")


def main():
    rows = build_dataset()
    splits = temporal_split(rows)

    labels = ["positivo", "neutral", "negativo"]

    def classify(y):
        return np.where(y > 3, 0, np.where(y < -3, 2, 1))

    print("===== SHADOW LEARNER V2.1 AUDITORIA =====")
    print("Registros válidos:", len(rows))

    for name in ["train", "validation", "test"]:
        part = splits[name]
        y = np.array([r["target"] for r in part])
        classes = classify(y)

        print(f"\n===== {name.upper()} =====")
        print("Muestras:", len(part))

        counts = Counter(classes.tolist())
        for i, label in enumerate(labels):
            count = counts.get(i, 0)
            percentage = 100 * count / len(y)
            print(f"{label}: {count} ({percentage:.2f}%)")

        describe("Distribución del objetivo", y)

        if len(part) >= 2:
            print(
                "Periodo:",
                part[0]["start"].isoformat(),
                "hasta",
                part[-1]["start"].isoformat()
            )

    X = np.array([r["features"] for r in rows])
    y = np.array([r["target"] for r in rows])

    print("\n===== VARIABLES PREDICTORAS =====")
    for i, name in enumerate([
        "change_pct",
        "hashrate_relative",
        "log_baseline_hashrate"
    ]):
        describe(name, X[:, i])

    print("\n===== CORRELACIONES =====")
    corr = np.corrcoef(np.column_stack([X, y]).T)
    names = [
        "change_pct",
        "hashrate_relative",
        "log_baseline_hashrate",
        "target"
    ]

    for i, name in enumerate(names):
        print(name, {
            names[j]: round(float(corr[i, j]), 4)
            for j in range(len(names))
        })

    print("\n===== VALORES EXTREMOS =====")
    for i in np.argsort(np.abs(y))[-10:][::-1]:
        print({
            "signal_id": rows[i]["signal_id"],
            "target": round(float(y[i]), 4),
            "features": [
                round(float(v), 4)
                for v in X[i]
            ]
        })

    print("\n===== SEÑALES REPETIDAS =====")
    ids = [r["signal_id"] for r in rows]
    print("IDs duplicados:", len(ids) - len(set(ids)))

    print("\n===== AUDITORIA TERMINADA =====")
    print("No se modificaron modelos ni datos originales.")


if __name__ == "__main__":
    main()
