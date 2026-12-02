"""Export a playtest's data to CSV files for analysis (spreadsheet, pandas…).

Usage (from the backend folder, venv active):

    python -m app.scripts.export_playtest

Writes a timestamped folder under playtest_exports/ containing:
    characters.csv      who played, in which Charter, descended from whom
    world_events.csv    every accepted player action
    memory_seeds.csv    everything the Witness remembered
    memory_links.csv    cause -> effect links
    missions.csv        inherited missions and who completed them
    telemetry.csv       client engagement events (archive, memories, links)
    metrics.json        per-Charter metrics, including IWER

playtest_exports/ is git-ignored: it contains player names. Treat it as
private research data and delete it when you no longer need it.
"""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Account, Character, Charter, MemoryLink, MemorySeed, Mission, TelemetryEvent, WorldEvent
from app.services.metrics_service import charter_metrics

EXPORT_ROOT = Path("playtest_exports")


def _write(path: Path, header: list[str], rows: list[list]) -> int:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    return len(rows)


def _j(value) -> str:
    return json.dumps(value, default=str, ensure_ascii=False)


def main() -> int:
    folder = EXPORT_ROOT / datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)

    with SessionLocal() as db:
        charters = {c.id: c for c in db.scalars(select(Charter)).all()}
        accounts = {a.id: a.username for a in db.scalars(select(Account)).all()}

        counts = {}
        counts["characters"] = _write(
            folder / "characters.csv",
            ["character_id", "username", "name", "background", "charter_number", "ancestor_id", "created_at"],
            [[c.id, accounts.get(c.account_id, ""), c.name, c.background,
              charters[c.charter_id].number, c.ancestor_id or "", c.created_at]
             for c in db.scalars(select(Character).order_by(Character.created_at)).all()],
        )
        counts["world_events"] = _write(
            folder / "world_events.csv",
            ["event_id", "charter_number", "character_id", "day", "command_type", "payload", "effects", "created_at"],
            [[e.id, charters[e.charter_id].number, e.character_id, e.day, e.command_type,
              _j(e.payload), _j(e.effects), e.created_at]
             for e in db.scalars(select(WorldEvent).order_by(WorldEvent.created_at)).all()],
        )
        counts["memory_seeds"] = _write(
            folder / "memory_seeds.csv",
            ["seed_id", "charter_number", "day", "seed_type", "category", "title", "summary",
             "significance", "participants", "source_event_id", "created_at"],
            [[s.id, charters[s.charter_id].number, s.day, s.seed_type, s.category, s.title, s.summary,
              s.significance, _j(s.participants), s.source_event_id or "", s.created_at]
             for s in db.scalars(select(MemorySeed).order_by(MemorySeed.created_at)).all()],
        )
        counts["memory_links"] = _write(
            folder / "memory_links.csv",
            ["from_seed_id", "to_seed_id", "link_type"],
            [[link.from_seed_id, link.to_seed_id, link.link_type] for link in db.scalars(select(MemoryLink)).all()],
        )
        counts["missions"] = _write(
            folder / "missions.csv",
            ["mission_id", "charter_number", "mission_type", "title", "status", "completed_by", "completed_at"],
            [[m.id, charters[m.charter_id].number, m.mission_type, m.title, m.status,
              m.completed_by_character_id or "", m.completed_at or ""]
             for m in db.scalars(select(Mission).order_by(Mission.created_at)).all()],
        )
        counts["telemetry"] = _write(
            folder / "telemetry.csv",
            ["event_id", "username", "character_id", "charter_number", "event_type", "data", "created_at"],
            [[t.id, accounts.get(t.account_id, ""), t.character_id or "",
              charters[t.charter_id].number if t.charter_id in charters else "", t.event_type, _j(t.data), t.created_at]
             for t in db.scalars(select(TelemetryEvent).order_by(TelemetryEvent.created_at)).all()],
        )

        metrics = [charter_metrics(db, c.id) for c in sorted(charters.values(), key=lambda c: c.number)]
        (folder / "metrics.json").write_text(_j(metrics), encoding="utf-8")

    print(f"Exported to {folder.resolve()}")
    for name, n in counts.items():
        print(f"  {name + '.csv':20s} {n} rows")
    print(f"  metrics.json         {len(metrics)} Charters")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
