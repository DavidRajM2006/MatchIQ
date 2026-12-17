"""Save and load the trained models.

Security: joblib files are pickles, and loading a pickle can run code. Models are only
ever loaded from the configured MODEL_DIR with fixed file names, never from user input
or uploads, and are only produced by our own training command.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import sklearn

from app.core.errors import AppError

MODEL_FILE = "cricket_t20.joblib"
CARD_FILE = "cricket_t20.json"


class ModelUnavailableError(AppError):
    status_code = 503


@dataclass(frozen=True)
class TrainedModels:
    projection: dict[str, Any]  # "low" | "median" | "high" -> regressor
    chase: Any  # classifier
    card: dict[str, Any]


def save(models: dict[str, Any], card: dict[str, Any], directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    joblib.dump(models, directory / MODEL_FILE, compress=3)
    (directory / CARD_FILE).write_text(json.dumps(card, indent=2), encoding="utf-8")


_cache: dict[tuple[Path, float], TrainedModels] = {}


def load(directory: Path) -> TrainedModels:
    """Load (and cache) the models; reloads automatically after a retrain."""
    model_path, card_path = directory / MODEL_FILE, directory / CARD_FILE
    if not model_path.is_file() or not card_path.is_file():
        raise ModelUnavailableError(
            "Prediction models have not been trained yet. Run: python -m app.cricket.ml"
        )
    key = (model_path, model_path.stat().st_mtime)
    if key not in _cache:
        card = json.loads(card_path.read_text(encoding="utf-8"))
        if card.get("sklearn_version") != sklearn.__version__:
            raise ModelUnavailableError(
                "The saved models were trained with a different scikit-learn version; "
                "retrain them with: python -m app.cricket.ml"
            )
        models = joblib.load(model_path)
        _cache.clear()
        _cache[key] = TrainedModels(models["projection"], models["chase"], card)
    return _cache[key]
