# Stage 5: Time passes

**Goal:** make the world move on its own. Until now the colony's day stayed at 1:
a Pump House said "−2 river health per day" but no day ever came. Stage 5 adds a
**daily simulation**:

- water surplus fills the Cisterns; a deficit drains them; what they can't cover is a **shortfall**
- crops grow **only if watered**; the colony **eats 10 food a day**
- the river drifts (the Pump House finally hurts it)
- a Shelter becomes a **Village**, and a Village can fall back
- every **turning point** (cisterns run dry, food runs out, the river crosses a threshold,
  a stage is gained or lost) becomes a Memory Seed, linked to its cause where there is one

Choices now have consequences that unfold over days, and the next Charter inherits them.

---

## 1. Install it in VS Code

The zip contains the **complete** backend (Stages 1–5).

### 1.1 Open the project

1. VS Code → **File → Open Folder** → `C:\Users\HP\Documents\GitHub\echoes`
2. **Terminal → New Terminal** (**Ctrl + `**)

```powershell
cd backend
.venv\Scripts\Activate.ps1
```

### 1.2 Copy the Stage 5 files over your backend

```powershell
Expand-Archive -Path "$HOME\Downloads\echoes-backend-stage5.zip" -DestinationPath "$HOME\Downloads\echoes-stage5" -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage5\echoes-backend\*" -Destination "." -Recurse -Force
```

`.env` and `.venv` are kept. Use the exact file name if the download added ` (1)`.

**Check in the Explorer:**

```
app/rules/simulation.py
app/services/time_service.py
app/api/routes_time.py
alembic/versions/0005_colony_time.py
tests/test_simulation_rules.py
tests/test_time_api.py
```

### 1.3 Review the changes

**Source Control** (**Ctrl+Shift+G**). Start with `app/rules/simulation.py`: the whole day
in about 100 lines of plain Python.

### 1.4 Update the database

```powershell
docker compose up -d
python -m alembic upgrade head
python -m alembic current
```

**Expected:**
```
INFO  [alembic.runtime.migration] Running upgrade 0004 -> 0005, Time passes: colonies.water_stored and colonies.water_secure_days.
0005 (head)
```

Existing colonies get `water_stored = 0` and `water_secure_days = 0` automatically (`server_default`).

### 1.5 Run the tests

```powershell
python -m pytest -v
```

**Expected:** `135 passed`.

### 1.6 Commit

**Source Control** → `Stage 5: time passes` → **Commit** → **Sync Changes**.

---

## 2. Architecture rationale

| Decision | Why |
| --- | --- |
| **The whole day is one pure function** | `simulate_day(ColonyDay) -> DayResult`. No database, no clock. Every rule is unit-tested with exact numbers, and balancing is editing constants. |
| **`ColonyDay` is a frozen dataclass** | The simulation can't accidentally change the input; it returns a new state with `dataclasses.replace`. |
| **Days advance on request, not by a clock** | `POST /colonies/{id}/advance?days=N`. Playtests need control ("skip a week now"). A scheduler can call the same service later. |
| **N days = one transaction** | Advancing 10 days either fully happens or doesn't. No half-simulated weeks. |
| **Time only passes in an open Charter** | A sealed world is frozen history. The colony's *open* Charter receives any memories. |
| **Turning points, not daily logs** | Recording "food fell by 10" every day would bury history. Only *changes of state* are memories: the day the cisterns run dry, not every dry day. |
| **Turning points are always kept** | They're rare by construction, so no significance threshold is needed. |
| **River memories link to their cause** | "The river fell below 50" links (`worsened`) to the newest Pump House memory. The archive answers *why* the river is dying. |
| **`water_storage` stays the capacity** | Renaming a column used since Stage 1 would break the API. `water_stored` is the new amount actually held. |
| **Missions can complete with no player** | `check_missions` now accepts no character and no event: time itself can satisfy a mission. |

### One day, step by step (`app/rules/simulation.py`)

```
1  WATER   net = supply − demand
           net ≥ 0 → stored += net (up to capacity)
           net < 0 → draw from stored; the rest is the SHORTFALL
2  FOOD    grown = food_production if no shortfall, else 0   (dry crops fail)
           food = food + grown − 10   (never below 0; if it would be: HUNGRY)
3  RIVER   river += drift, kept within 0–100
4  STREAK  secure days = +1 if net ≥ 0, else back to 0
5  STAGE   Shelter → Village: 3 secure days AND crops grew AND a Cistern exists
           Village → Shelter: any shortfall or hunger
6  DAY     day + 1
```

### Turning points

| Seed type | When | Linked cause |
| --- | --- | --- |
| `storage_ran_dry` | Stored water hits 0 *and* the colony is still short | none |
| `food_ran_out` | The day the food stock reaches 0 | none |
| `river_declined` | River crosses 80, 50 or 30 downward | newest Pump House memory (`worsened`) |
| `river_recovered` | River crosses 80, 50 or 30 upward | newest Filter Bed memory (`caused`) |
| `stage_gained` | Shelter → Village | none |
| `stage_lost` | Village → Shelter | none |

### At the seal (new in Stage 5)

| Inherited | Rule |
| --- | --- |
| Condition **"Food is running low"** | Under 30 food (3 days) and crops grow less than 10 a day |
| Mission **"Feed the colony"** | Same rule. Completes when food production reaches 10 a day (two irrigated plots) |
| Snapshot | Now records `day`, `food_stock`, `water_stored`, `water_secure_days` |

---

## 3. What changed (file locations)

```
backend/
├── app/
│   ├── rules/
│   │   ├── simulation.py        NEW  ColonyDay, simulate_day, TurningPoint, constants
│   │   ├── inheritance.py       CHANGED  food_running_low + condition
│   │   ├── missions.py          CHANGED  feed_colony mission; WorldState.food_production
│   │   └── memory.py            CHANGED  snapshot includes food_stock, water_stored
│   ├── models/world.py          CHANGED  Colony.water_stored, Colony.water_secure_days
│   ├── schemas/world.py         CHANGED  ColonyState has both new fields
│   ├── services/
│   │   ├── time_service.py      NEW  advance_days()
│   │   ├── witness.py           CHANGED  record_turning_points()
│   │   ├── mission_service.py   CHANGED  character/event optional
│   │   └── charter_service.py   CHANGED  snapshot columns
│   ├── api/routes_time.py       NEW  POST /colonies/{id}/advance
│   └── main.py                  CHANGED
├── alembic/versions/0005_colony_time.py   NEW
├── tests/
│   ├── test_simulation_rules.py NEW  15 pure tests
│   └── test_time_api.py         NEW  9 end-to-end tests
└── docs/STAGE_5.md              NEW
```

---

## 4. The endpoint

`POST /colonies/{colony_id}/advance?days=N` (N from 1 to 30, default 1)

```json
{
  "colony": { "day": 4, "stage": "village", "water_stored": 3, "food_stock": 54, ... },
  "days": [
    { "day": 1, "water_shortfall": 0, "food_grown": 8, "hungry": false, "memories": [], "missions_completed": [] },
    { "day": 2, ... },
    { "day": 3, ..., "memories": [ { "title": "The colony became a Village", ... } ] }
  ]
}
```

| Error | Status | When |
| --- | --- | --- |
| validation error | 422 | `days` outside 1–30 |
| `colony_not_found` | 404 | Unknown colony |
| `no_open_charter` | 409 | The colony has no open Charter |

---

## 5. Try it: three stories

Start clean and run the API:

```powershell
docker compose down -v
docker compose up -d
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8001
```

Bootstrap and create a character in http://127.0.0.1:8001/docs, then:

### Story 1: the starving shelter
1. `POST /colonies/{id}/advance` with `days=7`.
2. Day 6: **"The food ran out"**. Day 7: `hungry: true`.
   With no crops, 60 food lasts exactly 6 days.

### Story 2: becoming a Village
1. Gather 40 stone (quarry ×8), 30 timber (forest ×6), 5 fibre (riverbank ×1).
2. Build **well**, **well**, **cistern**, **irrigated_plot**.
   Supply 50, demand 49, storage capacity 100, food +8 a day.
3. Advance `days=3` → day 3: **"The colony became a Village"**.
   Food 60 → 54 (grows 8, eats 10), stored water 0 → 3.
4. Food still falls 2 a day. A second plot would fix it, but needs +4 more water (demand 53 > supply 50).
   That's the kind of trade-off the game is about.

### Story 3: the Pump House's price
1. Vote `industrial`, close the vote.
2. Gather 30 metal (ruins ×10) and 20 stone (quarry ×4). Build the **pump_house**. Water 30 → 70.
3. Advance `days=11`. Day 6: "The food ran out". Day 11: **"The river fell below 50"**.
4. Open that memory with `GET /memory-seeds/{id}`: its cause is **"The first Pump House"** (`worsened`).
5. Seal: the next Charter inherits a dying river and plenty of water.

---

## 6. Tests

| File | Tests |
| --- | --- |
| Stages 1–4 | 111 |
| `test_simulation_rules.py` | 15 |
| `test_time_api.py` | 9 |
| **Total** | **135** |

Key Stage 5 tests:

| Test | Proves |
| --- | --- |
| `test_crops_need_water` | Watered plots grow food; dry ones don't |
| `test_deficit_draws_from_storage_before_shortfall` | Cisterns buffer a deficit, then run out |
| `test_village_after_three_secure_days_with_crops_and_storage` | All three village conditions are needed |
| `test_village_falls_back_when_water_runs_short` | A stage can be lost |
| `test_pump_house_river_decline_is_linked_to_the_pump_house` | Time-caused memories link to player-caused ones |
| `test_low_food_is_inherited_and_the_heirs_can_fix_it` | A hungry colony is inherited as a condition plus a mission, and building plots completes it |

---

## 7. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `Can't locate revision identified by '0005'` | The migration didn't copy; redo step 1.2 |
| `column colonies.water_stored does not exist` | `python -m alembic upgrade head`, then restart uvicorn |
| `ResponseValidationError` mentioning `water_stored` | uvicorn is running old code against the new schema, or the reverse: stop it (**Ctrl+C**) and start it again |
| Advance returns `no_open_charter` | Shouldn't happen after a normal seal. Check `GET /colonies/{id}/charters` for an `open` Charter |
| Village never comes | All three are needed: supply ≥ demand **3 days in a row**, an **irrigated plot** that got water, and a **cistern** |
| River memory has no cause | It only links if a Pump House (decline) or Filter Bed (recovery) memory exists in that colony |
| "The food ran out" appears only once | By design: only the day the stock *reaches* 0 is a turning point, not every hungry day after |

---

## 8. Stage 5 checklist

- [ ] `python -m alembic current` → `0005 (head)`
- [ ] `python -m pytest -v` → 135 passed
- [ ] Stories 1–3 behave as described
- [ ] Committed and pushed

## The backend so far

| Stage | The world can now… |
| --- | --- |
| 1 | accept validated, retry-safe player actions |
| 2 | remember what mattered, and why |
| 3 | be sealed and inherited by the next generation |
| 4 | be voted on, built together, repaired, and given missions |
| 5 | move through time, with consequences that unfold |

## Next: Stage 6, accounts and roles

Everything so far trusts whoever calls the API. Before any real playtest:

- player **accounts** with JWT login (the same pattern as your other projects)
- characters belong to an account; you can only command your own
- a **facilitator** role for seal, close vote and advance; dev routes off in production
- the Legacy record: an account's history across Charters

After Stage 6, the backend is ready for the **Godot client**.
