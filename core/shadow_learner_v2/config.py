from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SIGNALS = ROOT / "data/processed/prospective_signals.jsonl"
OUTCOMES = ROOT / "data/processed/prospective_outcomes.jsonl"

DATA = ROOT / "data/processed/shadow_learner_v2"
LOGS = ROOT / "logs/shadow_learner_v2"

BATCH_SIZE = 100
TRAIN_RATIO = 0.70
VALIDATION_RATIO = 0.15

VERSION = "shadow_learner_v2"
