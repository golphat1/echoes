# Echoes of Tomorrow — Backend

FastAPI + PostgreSQL server for the Echoes of Tomorrow Memory Prototype.
The server is the only authority over the world: clients send commands, the
server validates them, applies them, records history and replies.

## Stages

| Stage | What it adds | Guide |
| --- | --- | --- |
| 1 | World tables, commands (gather, build), world events, idempotency | [docs/STAGE_1.md](docs/STAGE_1.md) |
| 2 | The Witness: Memory Seeds, significance scoring, causal links, Memory Archive | [docs/STAGE_2.md](docs/STAGE_2.md) |
| 3 | Sealing a Charter, snapshots, decay, inherited conditions, descendants | [docs/STAGE_3.md](docs/STAGE_3.md) |
| 4 | Water Decision vote, community projects, repair, inherited missions | [docs/STAGE_4.md](docs/STAGE_4.md) |
| 5 | Time passes: daily water, food, river and stage simulation; turning-point memories | [docs/STAGE_5.md](docs/STAGE_5.md) |
| 6 | Accounts and roles: JWT login, ownership, facilitator role, Legacy record | [docs/STAGE_6.md](docs/STAGE_6.md) |
| 7 | The Godot client begins (`../client`); `GET /colonies`; legacy ids | [docs/STAGE_7.md](docs/STAGE_7.md) |
| 8 | Client: voting, community projects, repair, causal archive, drawn map | [docs/STAGE_8.md](docs/STAGE_8.md) |
| 9 | Playtest readiness: IWER metrics, telemetry, MARA intro, exports, LAN, Windows build | [docs/STAGE_9.md](docs/STAGE_9.md) · [docs/PLAYTEST.md](docs/PLAYTEST.md) |

## Quick start (PowerShell, from this folder)

```powershell
.venv\Scripts\Activate.ps1
docker compose up -d
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8001
```

API docs: http://127.0.0.1:8001/docs · Tests: `python -m pytest -v`

PostgreSQL runs on host port **5434**.
