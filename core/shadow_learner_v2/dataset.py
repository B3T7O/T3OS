import json
import math
from datetime import datetime
from pathlib import Path

from . import config


def read_jsonl(path):
    rows = []

    with path.open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"JSON inválido en {path}:{line_number}"
                ) from exc

    return rows


def build_dataset():
    signals = read_jsonl(config.SIGNALS)
    outcomes = read_jsonl(config.OUTCOMES)

    signal_map = {x["signal_id"]: x for x in signals}

    if len(signal_map) != len(signals):
        raise ValueError("Hay señales duplicadas")

    outcome_ids = [x["signal_id"] for x in outcomes]

    if len(set(outcome_ids)) != len(outcome_ids):
        raise ValueError("Hay resultados duplicados")

    rows = []

    for outcome in outcomes:
        sid = outcome.get("signal_id")
        signal = signal_map.get(sid)

        if signal is None:
            continue

        fields = [
            signal.get("change_pct"),
            signal.get("hashrate_GHs"),
            signal.get("baseline_hashrate_GHs"),
            signal.get("hashRate_1m_GHs"),
            outcome.get("post_change_pct"),
        ]

        if not all(
            isinstance(x, (int, float))
            and not isinstance(x, bool)
            and math.isfinite(x)
            for x in fields
        ):
            continue

        baseline = float(signal["baseline_hashrate_GHs"])

        if baseline <= 0:
            continue

        start = datetime.fromisoformat(signal["timestamp"])
        end = datetime.fromisoformat(outcome["evaluated_at"])

        if end < start:
            raise ValueError(f"Resultado temporal inválido: {sid}")

        # Variables derivadas disponibles al producirse la señal.
        rows.append({
            "signal_id": sid,
            "start": start,
            "end": end,
            "features": [
                float(signal["change_pct"]),
                float(signal["hashRate_1m_GHs"]) / baseline - 1.0,
                math.log1p(baseline),
            ],
            "target": float(outcome["post_change_pct"]),
        })

    rows.sort(key=lambda x: x["start"])

    return rows


def temporal_split(rows):
    n = len(rows)

    train_end = int(n * config.TRAIN_RATIO)
    validation_end = int(
        n * (config.TRAIN_RATIO + config.VALIDATION_RATIO)
    )

    train_boundary = rows[train_end]["start"]
    test_boundary = rows[validation_end]["start"]

    train = [
        x for x in rows[:train_end]
        if x["end"] < train_boundary
    ]

    validation = [
        x for x in rows[train_end:validation_end]
        if x["end"] < test_boundary
    ]

    test = rows[validation_end:]

    return {
        "train": train,
        "validation": validation,
        "test": test,
        "purged_train": train_end - len(train),
        "purged_validation": validation_end - train_end - len(validation),
    }
