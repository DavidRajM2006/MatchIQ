"""Train the T20 models from the imported data: python -m app.cricket.ml"""

import json
import logging
import sys

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.cricket.ml import features, store, train

log = logging.getLogger("app.cricket.ml")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    session = get_sessionmaker()()
    try:
        log.info("loading ball-by-ball data for eligible T20 matches...")
        deliveries = features.load_deliveries(session)
    finally:
        session.close()
    if deliveries.empty:
        log.error("no eligible T20 matches imported; import Cricsheet T20 data first")
        return 1
    log.info("%d deliveries from %d matches", len(deliveries), deliveries["match_id"].nunique())
    models, card = train.train_all(deliveries)
    directory = get_settings().model_dir
    store.save(models, card, directory)
    log.info("saved to %s", directory)
    summary = {k: card[k]["metrics"] for k in ("projection", "chase")}
    for v in summary.values():
        v.pop("calibration", None)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
