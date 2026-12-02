# Stage 3: Sealing and inheritance

**Goal:** complete the central invention. A Charter can now be **sealed**: the
world is frozen and recorded, the cohort's characters stop acting, and a new
Charter opens on the **inherited** world. Structures have aged, environment
values are exactly as left, decisions stay binding, and the new cohort is told
what they inherited and *why*, with links back to the Memory Seeds that explain it.

After this stage you can run the first real experiment: Group A plays Charter 1,
you seal it, and Group B plays Charter 2 in the world Group A left behind.

---

## 1. Install it in VS Code

The zip contains the **complete** backend (Stages 1 + 2 + 3). If you skipped
installing Stage 2, this installs both; the migrations run in order.

### 1.1 Open the project

1. Open VS Code → **File → Open Folder** → `C:\Users\HP\Documents\GitHub\echoes` (the repo root).
2. Open a terminal: **Terminal → New Terminal** (or **Ctrl + `**).
3. Go to the backend and activate the venv:

```powershell
cd backend
.venv\Scripts\Activate.ps1
```

The prompt should start with `(.venv)`.

### 1.2 Copy the Stage 3 files over your backend

```powershell
Expand-Archive -Path "$HOME\Downloads\echoes-backend-stage3.zip" -DestinationPath "$HOME\Downloads\echoes-stage3" -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage3\echoes-backend\*" -Destination "." -Recurse -Force
```

Code files are overwritten; your `.env` and `.venv` are not in the zip, so they're kept.
If the download got a name like `echoes-backend-stage3 (1).zip`, use that exact name in the first line.

**Check:** the VS Code Explorer (left sidebar) now shows these under `backend`:

```
app/rules/inheritance.py
app/services/charter_service.py
app/api/routes_charters.py
alembic/versions/0003_charter_seal_and_inheritance.py
docs/STAGE_3.md
```

### 1.3 See what changed (optional, recommended)

Click the **Source Control** icon in the left sidebar (the branching icon, or **Ctrl+Shift+G**).
VS Code lists every new (**U**) and modified (**M**) file. Click a modified file to see
the old and new versions side by side. This is the best way to study what each stage adds.

### 1.4 Update the database

```powershell
docker compose up -d
python -m alembic upgrade head
```

**Expected** (both lines if you skipped Stage 2, only the second otherwise):
```
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, Memory Engine tables...
INFO  [alembic.runtime.migration] Running upgrade 0002 -> 0003, Charter sealing and inheritance...
```

Check:
```powershell
python -m alembic current
```
**Expected:** `0003 (head)`

### 1.5 Run the tests

```powershell
python -m pytest -v
```

**Expected:** `73 passed`.

Or use the **Testing** panel (flask icon). If it doesn't list the tests, create
`echoes\.vscode\settings.json` (repo root, not inside `backend`):

```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/backend/.venv/Scripts/python.exe",
  "python.testing.pytestEnabled": true,
  "python.testing.cwd": "${workspaceFolder}/backend",
  "python.testing.pytestArgs": ["tests"],
  "python.analysis.extraPaths": ["${workspaceFolder}/backend"]
}
```

Then click the refresh icon in the Testing panel.

### 1.6 Commit

In **Source Control**: type `Stage 3: sealing and inheritance` in the message box → **Commit** → **Sync Changes**.
Or in the terminal, from the repo root:

```powershell
cd ..
git status            # .venv and .env must NOT be listed
git add .
git commit -m "Stage 3: sealing and inheritance"
git push
cd backend
```

---

## 2. Architecture rationale

| Decision | Why |
| --- | --- |
| **Sealing is one transaction** | Snapshot, seal, new Charter, decay and conditions all happen or none do. A half-sealed world (Charter 1 sealed, no Charter 2) would leave players with nowhere to play. |
| **The snapshot is taken before decay** | The snapshot is the *historical record*: the world exactly as the cohort left it. Decay is the *inheritance*. Keeping them separate means you can always compare "what they left" with "what the next group got". |
| **Decay is a fixed rule, never random** | Stage 0: "structures may degrade by defined rules, never randomly". 90% per Charter; below 50% a structure stops working. Players can always understand why something broke. |
| **A failed structure loses its effect** | If a Well stops working, its +10 water disappears. Inherited problems must have real weight, or inheritance is just decoration. |
| **Inherited conditions are plain language plus data** | `title` and `description` are for players; `data` is for the client and later systems (missions in Stage 4). |
| **Conditions link to Memory Seeds** | "1 Well from Charter 1" points to "The first Well". The new cohort can ask *why*, and the archive answers. |
| **The seal itself is a Memory Seed** | "The end of Charter 1" has no source event (the Stage 2 nullable column was for this). The archive shows where each era ended. |
| **Decisions carry over** | `unlocks` are copied to the next Charter: an Industrial vote stays binding until a later cohort overturns it (Stage 4). |
| **Descendants, not resurrection** | Characters belong to one Charter. A returning player may create a *descendant* (`ancestor_id`) in a later Charter of the same colony. |
| **Bootstrap returns the current Charter** | After a seal, `POST /dev/bootstrap` returns Charter 2, not the sealed Charter 1. |

### Seal flow

```
POST /charters/{id}/seal
  1  lock charter (must be open) + colony + structures
  2  CharterSnapshot  ← colony values + structures exactly as left
  3  MemorySeed "The end of Charter N"  (source_event_id = None)
  4  charter.status = sealed            → its characters get 409 from now on
  5  new Charter N+1 (unlocks copied)
  6  every structure: condition × 0.9 (rounded down)
       fell below 50? → remove its effects from the colony
  7  InheritedConditions for Charter N+1 (linked to Memory Seeds)
  8  commit
```

---

## 3. What changed (file locations)

```
backend/
├── app/
│   ├── rules/
│   │   └── inheritance.py         NEW  decay, effects_lost, plan_conditions, summarise_charter
│   ├── models/
│   │   ├── inheritance.py         NEW  CharterSnapshot, InheritedCondition
│   │   ├── character.py           CHANGED  ancestor_id
│   │   └── __init__.py            CHANGED  registers new models
│   ├── schemas/
│   │   ├── charters.py            NEW  CharterOut, SealResult, InheritanceOut, ...
│   │   └── world.py               CHANGED  ancestor_id on create/out
│   ├── services/
│   │   ├── charter_service.py     NEW  seal_charter(), current_charter()
│   │   └── setup_service.py       CHANGED  ancestor checks; bootstrap returns current Charter
│   ├── api/
│   │   ├── routes_charters.py     NEW  list, get, seal, inheritance
│   │   └── routes_world.py        CHANGED  passes ancestor_id
│   └── main.py                    CHANGED  mounts routes_charters
├── alembic/versions/
│   └── 0003_charter_seal_and_inheritance.py   NEW
├── tests/
│   ├── test_inheritance_rules.py  NEW  11 pure tests
│   └── test_inheritance_api.py    NEW  17 end-to-end tests
└── docs/STAGE_3.md                NEW  this guide
```

---

## 4. The code, explained

### 4.1 `app/rules/inheritance.py`

| Function | Does |
| --- | --- |
| `decay(condition)` | `int(condition × 0.9)`: 100 → 90 → 81 → 72 → 64 → 57 → 51 → **45** (stops working in Charter 8) |
| `is_working(condition)` | `condition >= 50` |
| `StructureChange.newly_failed` | True only when it crosses from working to broken, so effects are removed **once**, not every Charter |
| `effects_lost(changes)` | The colony deltas to undo: a failed Well gives `{"water_supply": -10}` |
| `plan_conditions(...)` | Turns the post-decay world into `ConditionPlan`s: grouped structures, water shortage or security, sick river, untouched land |
| `summarise_charter(...)` | Title and summary for "The end of Charter N" |

All pure: they take values in and return values out. The tests in
`test_inheritance_rules.py` check exact wording and numbers.

### 4.2 `app/services/charter_service.py`

`seal_charter()` wraps `_seal()` in try/commit/rollback. Read `_seal()` top to
bottom; the numbered comments match the flow above. Two details worth noticing:

- **`_first_seed_by_type()`** finds each structure type's "The first X" seed by
  reading the `structure.type` stored in that seed's source event's `effects`.
  That's why Stage 1 stored `effects` so carefully.
- **`colony_snapshot(colony)`** is called twice: once before decay (for the
  snapshot) and once after (for the conditions).

### 4.3 New and changed endpoints

| Endpoint | Purpose |
| --- | --- |
| `POST /charters/{charter_id}/seal` | Seal an open Charter; returns snapshot, seal memory, next Charter, conditions |
| `GET /charters/{charter_id}` | One Charter |
| `GET /charters/{charter_id}/inheritance` | What this Charter received: previous snapshot and conditions |
| `GET /colonies/{colony_id}/charters` | All Charters, oldest first; the `open` one is current |
| `POST /characters` | Now accepts optional `ancestor_id` |

New error codes:

| Code | Status | When |
| --- | --- | --- |
| `charter_sealed` | 409 | Sealing twice, or acting in a sealed Charter |
| `ancestor_not_found` | 404 | `ancestor_id` doesn't exist |
| `ancestor_invalid` | 400 | Ancestor isn't from an earlier, sealed Charter of the same colony |
| `no_open_charter` | 409 | Bootstrap found a colony with Charters but none open (shouldn't happen normally) |

**No login yet:** anyone can call seal. In playtests, you (the facilitator)
seal between groups. It becomes admin-only when accounts are added.

---

## 5. Run the first inheritance experiment by hand

Start the API:

```powershell
python -m uvicorn app.main:app --reload --port 8001
```

To start from a clean world (deletes all Echoes data):

```powershell
docker compose down -v
docker compose up -d
python -m alembic upgrade head
```

Then in http://127.0.0.1:8001/docs:

**Group A (Charter 1)**
1. `POST /dev/bootstrap`. Copy `colony_id` and `charter_id`.
2. `POST /characters` with that `charter_id`, `"name": "Wanjiru"`. Copy her `id`.
3. Gather `quarry`, `quarry`, `forest`, then build `well`. Memory: **"The first Well"**. Water 30 → 40.

**Seal**
4. `POST /charters/{charter_id}/seal`. Read the response:
   - `snapshot.colony_state.water_supply` = 40
   - `seal_memory.title` = "The end of Charter 1"
   - `next_charter.number` = 2. **Copy `next_charter.id`.**
   - `inherited_conditions`: "1 Well from Charter 1" and "Water shortage … needs 5 more per day"
5. Try gathering with Wanjiru again: **409 `charter_sealed`**. Her time is over.

**Group B (Charter 2)**
6. `POST /characters` with the **new** charter id, `"name": "Wanjiru II"`, `"ancestor_id": "<Wanjiru's id>"`.
7. `GET /charters/{new charter id}/inheritance`: what Group B is told.
8. Gather and build a Well with Wanjiru II. Memories: **"Another Well"** (not "first": it remembers Group A's) and **"Water supply met demand for the first time"**.
9. `GET /colonies/{colony_id}`: Group A's Well at condition **90**, Group B's at 100, water 50.
10. `GET /colonies/{colony_id}/archive`: the whole story across both Charters.

That's the Causal Inheritance Mechanic working end to end.

---

## 6. Tests

| File | Tests | Covers |
| --- | --- | --- |
| `test_rules.py` | 13 | Stage 1 rules |
| `test_commands_api.py` | 13 | Stage 1 API |
| `test_memory_rules.py` | 11 | Stage 2 rules |
| `test_witness_api.py` | 8 | Stage 2 API |
| `test_inheritance_rules.py` | 11 | Decay, effects lost, conditions, summary text |
| `test_inheritance_api.py` | 17 | Seal, snapshot, decay, failing structures, unlocks, next cohort, descendants |
| **Total** | **73** | |

Key Stage 3 tests:

| Test | Proves |
| --- | --- |
| `test_snapshot_records_world_before_decay` | History records what was left, not what decayed |
| `test_structure_that_falls_below_50_stops_working` | A failed Well removes its +10 water |
| `test_new_cohort_builds_on_inherited_history` | Group B's Well is "Another Well": the world remembers Group A |
| `test_inherited_structures_point_to_their_first_memory` | Conditions link to the seeds that explain them |
| `test_unlocks_carry_over` | Decisions stay binding across Charters |
| `test_ancestor_must_come_from_a_sealed_charter` | No descendants of living characters |

---

## 7. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `Expand-Archive: ... does not exist` | Check the real file name: `Get-ChildItem $HOME\Downloads -Filter "echoes-backend*"` |
| VS Code doesn't show the new files | Click the refresh icon at the top of the Explorer, or check you copied into `echoes\backend`, not `echoes` |
| `Can't locate revision identified by '0003'` | `alembic\versions\0003_...py` is missing; redo step 1.2 |
| `column characters.ancestor_id does not exist` | Migration not applied: `python -m alembic upgrade head`, then restart uvicorn |
| `alembic current` shows `0001` | Stage 2 was never applied; `upgrade head` runs 0002 and 0003 together |
| Tests: `ImportError ... charter_service` | Partial copy. Redo step 1.2 with `-Force` |
| `422` on `/characters` with `ancestor_id` | It must be a full UUID copied from a character |
| Seal returns 409 straight away | That Charter is already sealed; use `GET /colonies/{id}/charters` to find the open one |
| Group B's first Well says "The first Well" | You reset the database between groups (`down -v`), which wipes Group A's history. Only reset before Group A |
| `password authentication failed` | `.env` must use port **5434** |

---

## 8. Stage 3 checklist

- [ ] Files copied; Explorer shows `charter_service.py` and `0003_...py`
- [ ] `python -m alembic current` → `0003 (head)`
- [ ] `python -m pytest -v` → 73 passed
- [ ] Manual experiment (section 5) works: Group B sees "Another Well"
- [ ] Committed and pushed

## What Stage 3 doesn't do yet

- **Abandoned projects.** Stage 0 lists them as seal-time seeds, but they need a
  project system first (shared builds several players contribute to). They move to Stage 4.
- **Repairs.** Failed structures can't be repaired yet. Stage 4.
- **Time passing.** The day never advances, so river health and food don't change on their own yet.

## Next: Stage 4, decisions, projects and repair

- The Water Decision vote (Industrial / Conserve / Share) that sets Charter unlocks
- Community projects with multiple contributors; unfinished ones become abandoned-project seeds at seal
- A `repair` command for inherited structures
- Inherited missions generated from inherited conditions
