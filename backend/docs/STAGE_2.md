# Stage 2: The Witness (Memory Engine)

**Goal:** the world starts remembering. After every accepted command, the
Witness checks what changed in the colony and decides whether it was
significant. Significant moments become **Memory Seeds**, and the seeds are
joined by **causal links** ("the second Well *caused* water supply to meet
demand"). A new **Memory Archive** API lets a client read that history.

This is the first half of the central invention: verified, causal history.
Stage 3 is the second half: sealing a Charter and handing that history to the
next cohort.

---

## 1. Architecture rationale

| Decision | Why |
| --- | --- |
| **Seeds are built from verified events only** | The Witness reads `world_events` and real before/after colony values. Nothing is invented, so the archive can never contradict the world. |
| **The Witness runs inside the command's transaction** | The event, its effects and its memories are committed together or not at all. A crash can't leave "a Well with no memory" or "a memory with no Well". |
| **Two-step pure rules: `detect()` then `select_seeds()`** | `detect` says what *might* matter; `select_seeds` decides what *does*. Both are pure functions, tested without a database. |
| **Gathering never creates memories** | It changes one player's inventory, not the shared world. History is about shared consequences. |
| **Milestones are `always` kept** | "The first Well" and "water balance reached" matter regardless of score. Scores handle everything else. |
| **A kept effect keeps its cause** | If "water met demand" is remembered, the build that caused it is remembered too, even if that build scored low on its own. History never says *what* without *why*. |
| **Factor scores are stored on each seed** | The archive can show *why* something was judged significant. That's transparency for players and easy tuning for you. |
| **Summaries come from templates, not AI** | Deterministic, free and testable. AI-written flavour text can come later on top of verified seeds (Stage 6). |
| **Graph in two relational tables** | `memory_seeds` holds the nodes and `memory_links` the edges. PostgreSQL handles this easily at prototype scale, so no graph database. |

### Flow of one command now

```
POST /commands
   │
   ├─ load + lock rows, snapshot colony  ("before")
   ├─ rules: plan_gather / plan_build
   ├─ apply effects                       ("after")
   ├─ insert WorldEvent
   ├─ witness.observe(...)                ◄── NEW
   │     ├─ facts: first of its type? seed types already present?
   │     ├─ rules.memory.detect()        → candidates
   │     ├─ rules.memory.select_seeds()  → kept + scores
   │     └─ insert MemorySeed rows + MemoryLink rows
   └─ commit (all or nothing)
   ▼
CommandResult { ..., memories: [ {title: "The first Well", ...} ] }
```

---

## 2. What changed (file locations)

```
backend/
├── app/
│   ├── rules/
│   │   ├── significance.py      NEW  weights, threshold, score()
│   │   └── memory.py            NEW  detect(), select_seeds(), Facts, SeedCandidate
│   ├── models/
│   │   ├── memory.py            NEW  MemorySeed, MemoryLink
│   │   └── __init__.py          CHANGED  registers the new models
│   ├── schemas/
│   │   ├── memory.py            NEW  archive response shapes
│   │   └── commands.py          CHANGED  CommandResult.memories
│   ├── services/
│   │   ├── witness.py           NEW  snapshot(), observe()
│   │   └── command_service.py   CHANGED  snapshot before, observe after
│   ├── api/
│   │   └── routes_memory.py     NEW  archive + seed detail endpoints
│   ├── core/config.py           CHANGED  default port 5434
│   └── main.py                  CHANGED  mounts routes_memory
├── alembic/versions/
│   └── 0002_memory_seeds_and_links.py   NEW
├── tests/
│   ├── test_memory_rules.py     NEW  11 pure tests
│   └── test_witness_api.py      NEW  8 end-to-end tests
├── docs/
│   ├── STAGE_1.md               MOVED  (was README.md)
│   └── STAGE_2.md               NEW  this guide
├── README.md                    NEW  short index
├── docker-compose.yml           CHANGED  port 5434
└── .env.example                 CHANGED  port 5434
```

Your `.env` and `.venv` are not in the zip and are not touched.

---

## 3. The code, explained

### 3.1 `app/rules/significance.py`: how much does it matter?

The Stage 0 formula, in code:

```
S = 0.25·impact + 0.20·novelty + 0.20·consequence + 0.15·effort + 0.10·participation + 0.10·duration
```

Each factor is 0–100. A candidate needs **S ≥ 40** (`SEED_THRESHOLD`) unless it is a milestone.

| Factor | How it's measured now |
| --- | --- |
| impact | Size of the colony change. `IMPACT_PER_UNIT` converts each value to points (1 water supply = 5 points) |
| novelty | 100 if it's the colony's first of its type, else 10 |
| consequence | 100 if it pushed the colony across a threshold (water balance), else 30 |
| effort | 2 points per material spent |
| participation | 20 for one builder (raised later by community projects) |
| duration | 80 for structures, which outlive the Charter |

Worked examples for Wells (cost 15 materials, +10 water):

| Build | impact | novelty | consequence | effort | part. | dur. | **S** | Kept? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Well 1 (30 → 40) | 50 | 100 | 30 | 30 | 20 | 80 | **53** | yes (also a milestone) |
| Well 2 (40 → 50, meets 45) | 50 | 10 | 100 | 30 | 20 | 80 | **49** | yes |
| Well 3 (50 → 60) | 50 | 10 | 30 | 30 | 20 | 80 | **35** | **no** |

That third row is the point of the threshold: a routine repeat isn't history.

### 3.2 `app/rules/memory.py`: what might matter, and what is kept

**`detect()`** returns `SeedCandidate`s for one event:
- `structure_first` / `structure_built`: the structure itself. Always kept if first.
- `water_balance_reached`: supply rose to meet demand. Always kept. `caused_by=("structure", "caused")`.
- `water_balance_lost`: demand rose above supply (e.g. too many irrigated plots). Always kept. `caused_by=("structure", "worsened")`.

**`select_seeds()`** keeps candidates that are `always`, or score ≥ 40, then repeatedly adds the **causes** of anything kept. The loop runs until nothing changes, so a chain A → B → C is kept whole if C is kept.

**`Facts`** is how the database talks to the pure rules: `first_of_type` and `prior_seed_types`. The rules never query; the Witness asks the questions and passes the answers in.

### 3.3 `app/models/memory.py`: the graph

| `memory_seeds` column | Meaning |
| --- | --- |
| `seed_type`, `category` | What kind of moment (`structure_first`, `environmental`, …) |
| `title`, `summary` | Human-readable record |
| `significance`, `factors` | The score and its six inputs |
| `source_event_id` | The world event it came from. Nullable for Stage 3 seal-time seeds |
| `participants` | Character ids involved |
| `charter_id`, `colony_id`, `day` | When and where |

| `memory_links` column | Meaning |
| --- | --- |
| `from_seed_id` → `to_seed_id` | Direction is cause → effect |
| `link_type` | `caused`, `enabled`, `worsened`, `repaired` |

Two database guards: a link can't point at itself, and the same link can't be stored twice.

### 3.4 `app/services/witness.py`: the bridge

`snapshot()` copies the colony values before the command. `observe()` takes the after-values, asks the facts questions, calls the rules, inserts seeds, `flush()`es to get their ids, then inserts links. It doesn't commit; `command_service` does, once, for everything.

### 3.5 `command_service.py`: three small changes

1. `before = witness.snapshot(colony)` before effects are applied.
2. `witness.observe(...)` after the event is flushed.
3. `_result_from_event` loads the seeds for that event into `memories`, so a **retried** command returns the same memories without creating new ones.

### 3.6 New endpoints

| Endpoint | Returns |
| --- | --- |
| `GET /colonies/{colony_id}/archive` | All seeds (oldest first) and all links: the whole graph |
| `GET /memory-seeds/{seed_id}` | One seed, plus `causes` (what led to it) and `consequences` (what it led to) |

Example seed detail for the balance seed:

```json
{
  "title": "Water supply met demand for the first time",
  "summary": "On day 1, the colony's water supply (50) reached its demand (45).",
  "significance": 66,
  "causes": [
    {"link_type": "caused", "seed": {"title": "Another Well", "seed_type": "structure_built", ...}}
  ],
  "consequences": []
}
```

---

## 4. Install the update (PowerShell)

From `echoes\backend`, with the venv active:

```powershell
# 1. Unpack the Stage 2 zip and copy it over your backend (overwrites code, keeps .env and .venv)
Expand-Archive -Path "$HOME\Downloads\echoes-backend-stage2.zip" -DestinationPath "$HOME\Downloads\echoes-stage2" -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage2\echoes-backend\*" -Destination "." -Recurse -Force

# 2. Make sure the database is up
docker compose up -d
docker compose ps

# 3. Apply the new migration
python -m alembic upgrade head
```

**Expected:**
```
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, Memory Engine tables: memory_seeds and memory_links.
```

Check the tables:

```powershell
docker exec echoes-db psql -U echoes -d echoes -c "\dt"
```

**Expected:** 10 rows: the earlier 8 plus `memory_seeds` and `memory_links`.

---

## 5. Tests

```powershell
python -m pytest -v
```

**Expected:** `45 passed`.

| File | Tests | What they prove |
| --- | --- | --- |
| `test_rules.py` | 13 | Stage 1 rules, unchanged |
| `test_commands_api.py` | 13 | Stage 1 behaviour still works with the Witness attached |
| `test_memory_rules.py` | 11 | Scoring, triggers, threshold, cause-keeping |
| `test_witness_api.py` | 8 | The full path: command → seeds → links → archive |

Key Stage 2 tests:

| Test | Proves |
| --- | --- |
| `test_gathering_creates_no_memories` | Private actions aren't history |
| `test_second_well_records_balance_and_its_cause` | Threshold crossing is detected and linked to its cause |
| `test_third_well_is_not_significant_enough` | The 40-point threshold filters routine repeats |
| `test_rejected_command_creates_no_memories` | Rollback covers memories too |
| `test_retry_returns_same_memories_without_duplicating` | Idempotency extends to memories |
| `test_kept_effect_forces_its_cause_to_be_kept` | History always includes its *why* |

---

## 6. Try it by hand

Start the API:

```powershell
python -m uvicorn app.main:app --reload --port 8001
```

Use http://127.0.0.1:8001/docs:

1. `POST /dev/bootstrap`. Copy `colony_id` and `charter_id`.
2. `POST /characters`. Copy the character `id`.
3. Build **Well 1**: gather `quarry`, `quarry`, `forest`, then build `well`. The response's `memories` contains **"The first Well"**.
4. Build **Well 2** the same way. `memories` now contains **"Another Well"** and **"Water supply met demand for the first time"**.
5. Build **Well 3**. `memories` is `[]`. Not significant.
6. `GET /colonies/{colony_id}/archive`: 3 seeds, 1 link.
7. Copy the balance seed's `id` into `GET /memory-seeds/{seed_id}`. `causes` names "Another Well".

Each time you edit a `client_command_id` in the docs page, make sure it stays a valid UUID (change hex digits 0–9, a–f only).

**If you already played in Stage 1:** your colony may already have Wells but no seeds, because the Witness didn't exist when you built them. The next Well will be "Another Well", not "The first Well". To start clean:

```powershell
docker compose down -v      # deletes ALL Echoes data
docker compose up -d
python -m alembic upgrade head
```

---

## 7. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `Can't locate revision identified by '0002'` | The new migration file didn't copy. Check `alembic\versions\0002_memory_seeds_and_links.py` exists |
| `relation "memory_seeds" does not exist` when building | Migration not run: `python -m alembic upgrade head` |
| `alembic upgrade` says nothing and `\dt` lacks the new tables | Check `python -m alembic current` shows `0002 (head)`. If it shows `0001`, rerun the upgrade and read any error |
| `ImportError: cannot import name 'MemorySeed'` | `app\models\__init__.py` wasn't overwritten. Recopy the zip contents with `-Force` |
| First Well shows no memory | You already have a Well from Stage 1 (see section 6), or the server is running old code: stop uvicorn (Ctrl+C) and start it again |
| `password authentication failed` again | `.env` still points at 5433. It must say `localhost:5434` |
| `422` with `uuid_parsing` | A `client_command_id` you edited isn't a valid UUID |

---

## 8. Stage 2 checklist

- [ ] `python -m alembic current` shows `0002 (head)`
- [ ] `\dt` lists `memory_seeds` and `memory_links`
- [ ] `python -m pytest -v` → 45 passed
- [ ] Manual run: Well 1 → 1 seed, Well 2 → 2 seeds + 1 link, Well 3 → none
- [ ] Commit: `git add . ; git commit -m "Stage 2: the Witness (Memory Engine)" ; git push`

## Next: Stage 3, sealing and inheritance

- `POST /charters/{id}/seal`: freeze the world, take a `charter_snapshot`
- Seal-time seeds: **abandoned projects** (no source event, which is why `source_event_id` is nullable)
- The Inheritance Service: structures at 90% condition, environment values carried over, inherited conditions recorded
- Charter 2 opens on the inherited world; Charter 1 characters can no longer act
- The first real test of the Causal Inheritance Mechanic: Group A plays, seals, Group B inherits
