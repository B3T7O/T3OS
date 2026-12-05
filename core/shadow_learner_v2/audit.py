from collections import Counter
from statistics import median

from .dataset import build_dataset, temporal_split
from . import config


def percentile(values, p):
    values = sorted(values)
    index = int((len(values) - 1) * p / 100)
    return values[index]


def main():
    rows = build_dataset()
    splits = temporal_split(rows)

    targets = [x["target"] for x in rows]
    changes = [x["features"][0] for x in rows]

    classes = Counter(
        "positivo" if x > 3 else
        "negativo" if x < -3 else
        "neutral"
        for x in targets
    )

    print("===== SHADOW LEARNER V2 =====")
    print("Versión:", config.VERSION)
    print("Dispositivo: CPU")
    print("Lote:", config.BATCH_SIZE)

    print("\n===== DATASET =====")
    print("Registros válidos:", len(rows))
    print("Clases:", dict(classes))

    print("\n===== EXTREMOS =====")
    for name, values in [
        ("change_pct", changes),
        ("post_change_pct", targets),
    ]:
        print(name)
        for p in [0, 50, 90, 95, 99, 100]:
            print(f" P{p}: {percentile(values, p)}")

    print("\n===== PARTICIÓN CRONOLÓGICA =====")
    for name in ["train", "validation", "test"]:
        part = splits[name]
        print(
            name,
            "registros:", len(part),
            "primero:", part[0]["start"].isoformat() if part else None,
            "último:", part[-1]["start"].isoformat() if part else None,
        )

    print("\nRegistros purgados de entrenamiento:",
          splits["purged_train"])
    print("Registros purgados de validación:",
          splits["purged_validation"])

    print("\n===== COMPROBACIÓN =====")
    if not all(splits[x] for x in ["train", "validation", "test"]):
        raise RuntimeError("Una partición quedó vacía")

    print("Variables predictoras: 3")
    print("Objetivo: post_change_pct")
    print("Auditoría terminada. No se modificaron los datos originales.")


if __name__ == "__main__":
    main()
