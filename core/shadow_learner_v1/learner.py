#!/usr/bin/env python3

import json
import math
from collections import Counter

from . import config


def read_jsonl(path):
    records = []
    if not path.exists():
        return records

    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                records.append(json.loads(line))
            except (json.JSONDecodeError, TypeError):
                continue
    return records


def load_state():
    if config.STATE.exists():
        return json.loads(config.STATE.read_text(encoding="utf-8"))

    return {
        "version": config.VERSION,
        "processed_ids": [],
        "class_counts": {
            "positivo": 0,
            "negativo": 0,
            "neutral": 0
        },
        "mean_error_pct": 0.0,
        "updates": 0
    }


def classify(value):
    if value > 3:
        return "positivo"
    if value < -3:
        return "negativo"
    return "neutral"


def save_state(state):
    config.DATA.mkdir(parents=True, exist_ok=True)
    tmp = config.STATE.with_suffix(".tmp")

    tmp.write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8"
    )
    tmp.replace(config.STATE)


def main():
    config.DATA.mkdir(parents=True, exist_ok=True)

    signals = {
        x.get("signal_id"): x
        for x in read_jsonl(config.SIGNALS)
    }

    outcomes = read_jsonl(config.OUTCOMES)
    state = load_state()

    processed = set(state["processed_ids"])
    counts = Counter(state["class_counts"])

    valid = []

    for outcome in outcomes:
        sid = outcome.get("signal_id")
        signal = signals.get(sid)

        if not sid or not signal or sid in processed:
            continue

        change = outcome.get("post_change_pct")

        if not isinstance(change, (int, float)):
            continue

        if not math.isfinite(change):
            continue

        valid.append((sid, signal, outcome, float(change)))

    valid.sort(key=lambda x: str(x[0]))

    batch = valid[:config.MAX_UPDATES_PER_RUN]

    errors = []

    with config.HISTORY.open("a", encoding="utf-8") as history:
        for sid, signal, outcome, change in batch:
            category = classify(change)
            counts[category] += 1

            record = {
                "signal_id": sid,
                "timestamp": signal.get("timestamp"),
                "change_pct": change,
                "class": category,
                "baseline_GHs": signal.get(
                    "baseline_hashrate_GHs"
                ),
                "signal_GHs": signal.get("hashrate_GHs"),
                "evaluated_at": outcome.get("evaluated_at")
            }

            history.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )

            processed.add(sid)
            errors.append(change)

    # Estadística incremental descriptiva.
    previous_mean = state["mean_error_pct"]
    previous_n = state["updates"]

    for error in errors:
        previous_n += 1
        previous_mean += (error - previous_mean) / previous_n

    state["processed_ids"] = sorted(processed)
    state["class_counts"] = dict(counts)
    state["mean_error_pct"] = round(previous_mean, 6)
    state["updates"] = previous_n

    save_state(state)

    metrics = {
        "version": config.VERSION,
        "historical_outcomes": len(outcomes),
        "signals_available": len(signals),
        "processed_total": previous_n,
        "new_updates": len(batch),
        "remaining": len(valid) - len(batch),
        "class_counts": dict(counts),
        "mean_post_change_pct": state["mean_error_pct"]
    }

    config.METRICS.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8"
    )

    print("=== SHADOW LEARNER V1 ===")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    print("Sistema principal: intacto")
    print("Estado independiente:", config.STATE)


if __name__ == "__main__":
    main()
