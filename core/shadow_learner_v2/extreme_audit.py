import json
import numpy as np

from . import config
from .dataset import build_dataset, read_jsonl


def main():
    rows = build_dataset()

    signals = {
        x["signal_id"]: x
        for x in read_jsonl(config.SIGNALS)
    }

    outcomes = {
        x["signal_id"]: x
        for x in read_jsonl(config.OUTCOMES)
    }

    X = np.array([r["features"] for r in rows])
    y = np.array([r["target"] for r in rows])

    indices = set()

    indices.update(
        np.argsort(np.abs(y))[-10:].tolist()
    )

    indices.update(
        np.argsort(np.abs(X[:, 0]))[-10:].tolist()
    )

    indices.update(
        np.argsort(np.abs(X[:, 1]))[-10:].tolist()
    )

    print("===== INVESTIGACION DE ANOMALIAS =====")

    for i in sorted(indices, key=lambda j: -abs(y[j])):
        row = rows[i]
        sid = row["signal_id"]

        print("\n" + "=" * 60)
        print("SIGNAL:", sid)
        print("FEATURES:", row["features"])
        print("TARGET:", row["target"])

        print("\nSEÑAL ORIGINAL:")
        print(json.dumps(
            signals.get(sid),
            indent=2,
            ensure_ascii=False
        ))

        print("\nRESULTADO ORIGINAL:")
        print(json.dumps(
            outcomes.get(sid),
            indent=2,
            ensure_ascii=False
        ))

    print("\n===== FIN DE INVESTIGACION =====")
    print("Solo lectura. No se modificaron archivos.")


if __name__ == "__main__":
    main()
