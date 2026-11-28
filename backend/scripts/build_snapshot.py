"""Fetch live Elexon data and write backend/data/snapshot.json.

Run from the repo root: `python -m backend.scripts.build_snapshot`
or directly: `python backend/scripts/build_snapshot.py`.
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app import config, elexon  # noqa: E402


def _row(record: elexon.Actual | elexon.Forecast) -> dict:
    return {
        "startTime": elexon.format_utc(record.start_time),
        "publishTime": elexon.format_utc(record.publish_time),
        "generation": record.generation,
    }


def main() -> None:
    """Build the snapshot file and print row counts."""
    actuals, forecasts = elexon.fetch_all()
    payload = {
        "fetched_at": elexon.format_utc(datetime.now(UTC)),
        "actuals": [_row(a) for a in actuals],
        "forecasts": [_row(f) for f in forecasts],
    }
    config.SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.SNAPSHOT_PATH.write_text(json.dumps(payload, separators=(",", ":")))
    print(f"actuals: {len(actuals)}  forecasts: {len(forecasts)}  -> {config.SNAPSHOT_PATH}")


if __name__ == "__main__":
    main()
