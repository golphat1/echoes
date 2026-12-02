# Echoes of Tomorrow — Backend

## Stage 1: Backend foundation

**Goal:** a FastAPI + PostgreSQL server that owns the world. A client can create
a character, gather resources and build structures. Every accepted action is
recorded as a world event. Invalid actions are rejected and change nothing.

There is no game client, no login and no Memory Engine yet. Those come in later
stages, and all of them build on the world events recorded here.

---

## 1. Architecture rationale

| Decision | Why |
| --- | --- |
| **The server is the only authority** | The Stage 0 rule: the client asks, the server decides. A modified client can never give itself resources. |
| **One write endpoint: `POST /commands`** | Every world change goes through one path. That path is where validation, locking and event recording happen, and the Memory Engine will hook in there later. |
| **Pure rules in `app/rules/`** | Costs, yields and unlock checks are plain Python with no database. They are tested in milliseconds and easy to rebalance. |
| **Services own transactions** | A command either fully succeeds (inventory, colony, structure and event all saved) or fully fails. Half-applied actions would corrupt history. |
| **Idempotent commands** | The client sends a `client_command_id`. If a request is retried after a network glitch, the server returns the original result instead of applying it twice. |
| **Immutable world events** | Events are the raw history that Memory Seeds will be built from in Stage 2. The code only ever inserts them. |
| **Portable column types** | `Uuid` and `JSON` work in PostgreSQL and SQLite, so the API tests run on in-memory SQLite with no Docker. |
| **Synchronous SQLAlchemy 2.0** | Simpler to reason about while learning. FastAPI runs sync endpoints in a thread pool. |
| **Port 5434 for PostgreSQL** | So it can run alongside other projects' databases on 5432. |

### Request flow for a command

```
Client ── POST /commands ──► routes_commands.py
                               │
                               ▼
                        command_service.execute_command
                               │ 1. already applied? → return stored result
                               │ 2. load + lock charter, colony, inventory
                               │ 3. rules.plan_gather / rules.plan_build  ──► RuleViolation → 4xx, rollback
                               │ 4. apply effects
                               │ 5. insert WorldEvent
                               │ 6. commit (all or nothing)
                               ▼
                        CommandResult (inventory + colony state)
```

---

## 2. Folder structure

```
echoes-backend/
├── app/
│   ├── main.py                  # FastAPI app, error handler, router wiring
│   ├── core/
│   │   ├── config.py            # Settings from .env
│   │   └── database.py          # engine, SessionLocal, get_db dependency
│   ├── models/                  # SQLAlchemy tables
│   │   ├── base.py              # Base, UUID id + created_at mixin
│   │   ├── world.py             # World, Colony, Charter
│   │   ├── character.py         # Character, InventoryItem
│   │   ├── structure.py         # Structure
│   │   └── event.py             # WorldEvent (immutable history)
│   ├── rules/                   # pure game rules — no DB, no HTTP
│   │   ├── errors.py            # RuleViolation
│   │   ├── resources.py         # sources, yields, metal limit
│   │   └── structures.py        # costs, effects, unlocks
│   ├── schemas/                 # Pydantic request/response models
│   │   ├── world.py
│   │   └── commands.py          # discriminated union of actions
│   ├── services/
│   │   ├── setup_service.py     # bootstrap world, create character
│   │   └── command_service.py   # validate + apply + record
│   └── api/
│       ├── routes_dev.py        # POST /dev/bootstrap
│       ├── routes_world.py      # characters, colonies, events
│       └── routes_commands.py   # POST /commands
├── alembic/
│   ├── env.py
│   └── versions/0001_initial_world_tables.py
├── tests/
│   ├── conftest.py              # SQLite test DB + helpers
│   ├── test_rules.py            # 13 pure rule tests
│   └── test_commands_api.py     # 13 end-to-end API tests
├── alembic.ini
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

---

## 3. The files that matter most

### `app/rules/structures.py`
`STRUCTURES` holds the Stage 0 Water Project values. `plan_build()` checks, in order:
1. Does the structure exist? Otherwise `unknown_structure`.
2. Is it unlocked for this Charter? Otherwise `structure_locked`. Pump House and Filter Bed stay locked until the vote and research systems exist.
3. Can the player afford it? Otherwise `insufficient_resources`, which lists exactly what is missing.

To rebalance the game, edit this file and `resources.py`, then run `pytest tests/test_rules.py`.

### `app/services/command_service.py`
The heart of Stage 1. Read `execute_command()` top to bottom; it follows the six steps in the diagram.
- `with_for_update()` makes PostgreSQL lock the charter, colony and inventory rows until commit, so two commands arriving at once cannot spend the same stone twice.
- On `RuleViolation` the session is rolled back, so nothing persists.
- On `IntegrityError` (two identical retries racing), the loser looks up the winner's event and returns it.

### `app/models/event.py`
`payload` stores what was asked (`{"type": "build", "structure": "well"}`).
`effects` stores what actually changed (`{"inventory": {"stone": -10, "timber": -5}, "colony": {"water_supply": 10}, ...}`).
Stage 2 reads these two fields to decide what becomes a Memory Seed.

### `app/schemas/commands.py`
`Action = Annotated[GatherAction | BuildAction, Field(discriminator="type")]`.
Pydantic looks at `action.type` and validates against the matching model. An unknown type fails with 422 before any game code runs.

### Error format
Every game rejection has the same shape, so the Godot client needs one parser:
```json
{"detail": {"code": "insufficient_resources",
            "message": "Not enough materials to build a Well.",
            "details": {"missing": {"stone": 6}, "cost": {"stone": 10, "timber": 5}}}}
```
| Status | Meaning |
| --- | --- |
| 400 | Rule violation (can't afford it, unknown source, locked) |
| 404 | Character, colony or Charter not found |
| 409 | Charter is sealed |
| 422 | Request shape is invalid (Pydantic) |

---

## 4. Setup (Windows, Git Bash)

```bash
cd echoes-backend

# 1. Virtual environment
python -m venv .venv
source .venv/Scripts/activate

# 2. Dependencies
pip install -r requirements.txt

# 3. Environment file
cp .env.example .env

# 4. Start PostgreSQL (Docker Desktop must be running)
docker compose up -d
docker compose ps          # wait until STATUS shows "healthy"

# 5. Create the tables
alembic upgrade head

# 6. Run the API
uvicorn app.main:app --reload --port 8001
```

**Expected after step 5:**
```
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, Initial world tables...
```

**Expected after step 6:** `Uvicorn running on http://127.0.0.1:8001`. Open
<http://127.0.0.1:8001/docs> to see the interactive API.

---

## 5. Try it by hand

In a second Git Bash window:

```bash
# Create Aurelia, the colony and Charter 1
curl -s -X POST localhost:8001/dev/bootstrap
# → {"world_id":"...","colony_id":"...","charter_id":"..."}

# Save the IDs (replace with your values)
CHARTER=<charter_id>
COLONY=<colony_id>

# Create a character
curl -s -X POST localhost:8001/characters \
  -H "Content-Type: application/json" \
  -d "{\"charter_id\":\"$CHARTER\",\"name\":\"Wanjiru\",\"background\":\"builder\"}"
# → {"id":"...","inventory":{"timber":0,"stone":0,"fibre":0,"metal":0},...}

CHAR=<character id>

# Try to build a well with no materials → rejected
curl -s -X POST localhost:8001/commands -H "Content-Type: application/json" \
  -d "{\"client_command_id\":\"$(python -c 'import uuid;print(uuid.uuid4())')\",\"character_id\":\"$CHAR\",\"action\":{\"type\":\"build\",\"structure\":\"well\"}}"
# → {"detail":{"code":"insufficient_resources",...,"missing":{"stone":10,"timber":5}}}

# Gather: quarry twice, forest once
for SRC in quarry quarry forest; do
  curl -s -X POST localhost:8001/commands -H "Content-Type: application/json" \
    -d "{\"client_command_id\":\"$(python -c 'import uuid;print(uuid.uuid4())')\",\"character_id\":\"$CHAR\",\"action\":{\"type\":\"gather\",\"source\":\"$SRC\"}}"
  echo
done

# Build the well → water_supply goes from 30 to 40
curl -s -X POST localhost:8001/commands -H "Content-Type: application/json" \
  -d "{\"client_command_id\":\"$(python -c 'import uuid;print(uuid.uuid4())')\",\"character_id\":\"$CHAR\",\"action\":{\"type\":\"build\",\"structure\":\"well\"}}"

# The history the Witness will read in Stage 2
curl -s localhost:8001/charters/$CHARTER/events
```

The `/docs` page is easier for this. Expand `POST /commands` and use **Try it out**.

---

## 6. Tests

```bash
pytest -v
```

The tests use in-memory SQLite, so Docker does not need to be running.

**Expected:** `26 passed (Stage 1 only; 45 after Stage 2)`. That is 13 tests in `test_rules.py` and 13 in `test_commands_api.py`.

| Test | What it proves |
| --- | --- |
| `test_build_without_materials_changes_nothing` | A rejected command leaves no event, structure or inventory change |
| `test_build_well_spends_materials_and_raises_water_supply` | Costs are deducted and colony effects applied together |
| `test_retried_command_is_applied_once` | The same `client_command_id` twice gives one event and 5 timber, not 10 |
| `test_sealed_charter_rejects_commands` | A sealed world is read-only (needed for Stage 3) |
| `test_locked_structure_is_rejected` | Pump House needs the Industrial decision |
| `test_every_structure_only_affects_known_colony_columns` | Catches typos in effect names |

---

## 7. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `source: command not found` / venv not active | In Git Bash use `source .venv/Scripts/activate` (not `bin/activate`) |
| `connection refused` on port 5434 | Docker Desktop is not running, or the container is not healthy: `docker compose ps`, `docker compose logs db` |
| `port is already allocated` on `docker compose up` | Something else uses 5434. Change `"5434:5432"` in `docker-compose.yml` and the port in `.env` |
| `password authentication failed for user "echoes"` | An old volume with different credentials. Run `docker compose down -v` (deletes data), then `up -d` and `alembic upgrade head` again |
| `ModuleNotFoundError: No module named 'app'` when running alembic or pytest | Run commands from the `echoes-backend/` folder, the one containing `alembic.ini` |
| `ModuleNotFoundError: psycopg` | `pip install -r requirements.txt` inside the activated venv |
| `relation "worlds" does not exist` | The migration was not run: `alembic upgrade head` |
| `/dev/bootstrap` returns 404 | `ENABLE_DEV_ROUTES=false` in `.env`. Set it to `true` and restart uvicorn |
| 422 on `/commands` | The request shape is wrong. Read `detail` in the response; it names the bad field. `client_command_id` must be a UUID |

---

## 8. Stage 1 checklist

- [ ] `docker compose ps` shows `echoes-db` healthy
- [ ] `alembic upgrade head` creates 7 tables
- [ ] `/docs` loads
- [ ] Manual flow works: bootstrap → character → failed build → gather ×3 → well built → water_supply 40
- [ ] `pytest -v` shows 26 passed (Stage 1 only; 45 after Stage 2)
- [ ] Commit: `git init && git add . && git commit -m "Stage 1: backend foundation"`

## Next: Stage 2 — the Witness (Memory Engine)

- A `memory_seeds` table and a `memory_links` table
- `rules/significance.py`: the scoring formula from Stage 0
- Seed triggers: first structure of each type, river-health thresholds, stage changes
- A hook in `command_service` that evaluates each new event
- `GET /colonies/{id}/archive`: the first version of the Memory Archive
