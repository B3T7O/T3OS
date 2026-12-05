from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SIGNALS = ROOT / "data/processed/prospective_signals.jsonl"
OUTCOMES = ROOT / "data/processed/prospective_outcomes.jsonl"

DATA = ROOT / "data/processed/shadow_learner_v1"
STATE = DATA / "state.json"
METRICS = DATA / "metrics.json"
HISTORY = DATA / "learning_history.jsonl"

LEARNING_RATE = 0.02
MAX_UPDATES_PER_RUN = 500
VERSION = "shadow_learner_v1"
