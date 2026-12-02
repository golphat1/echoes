# Stage 4: Decisions, projects, repair and missions

**Goal:** make the inheritance something players can *act on*. In Stage 3 the
next cohort could only look at what they inherited. Now they can:

- **vote** on the colony's water policy, and **overturn** an earlier Charter's vote
- **fund structures together** as community projects, and **finish** projects a
  previous Charter abandoned
- **repair** structures that stopped working between Charters
- complete **inherited missions** generated from the world they received

Every one of these is linked into the Memory Archive, so the history reads as
cause and effect across generations: *"A Well stopped working" → repaired →
"The Well restored"*.

---

## 1. Install it in VS Code

The zip contains the **complete** backend (Stages 1–4). Missing migrations run in order.

### 1.1 Open the project

1. VS Code → **File → Open Folder** → `C:\Users\HP\Documents\GitHub\echoes`
2. **Terminal → New Terminal** (or **Ctrl + `**)

```powershell
cd backend
.venv\Scripts\Activate.ps1
```

### 1.2 Copy the Stage 4 files over your backend

```powershell
Expand-Archive -Path "$HOME\Downloads\echoes-backend-stage4.zip" -DestinationPath "$HOME\Downloads\echoes-stage4" -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage4\echoes-backend\*" -Destination "." -Recurse -Force
```

`.env` and `.venv` are kept. If the download is named `echoes-backend-stage4 (1).zip`, use that name.

**Check in the Explorer** (refresh it if needed):

```
app/rules/decisions.py
app/rules/projects.py
app/rules/missions.py
app/services/society_actions.py
app/services/decision_service.py
app/services/mission_service.py
alembic/versions/0004_decisions_projects_missions.py
```

### 1.3 Review the changes (recommended)

Open **Source Control** (**Ctrl+Shift+G**). New files show **U** and changed files show **M**.
Click `app/services/command_service.py` to see how the six commands are now dispatched.

### 1.4 Update the database

```powershell
docker compose up -d
python -m alembic upgrade head
python -m alembic current
```

**Expected:**
```
INFO  [alembic.runtime.migration] Running upgrade 0003 -> 0004, Decisions, votes, projects, contributions, missions...
0004 (head)
```

### 1.5 Run the tests

```powershell
python -m pytest -v
```

**Expected:** `111 passed`.

### 1.6 Commit

**Source Control** → message `Stage 4: decisions, projects, repair, missions` → **Commit** → **Sync Changes**.

---

## 2. Architecture rationale

| Decision | Why |
| --- | --- |
| **All player actions still go through `POST /commands`** | Voting, contributing and repairing get validation, locking, idempotency, world events, the Witness and mission checks for free. |
| **Stage 4 handlers live in `society_actions.py`** | `command_service.py` stays a readable dispatcher. Every handler has one shape: `(action, ctx) -> effects`. |
| **The first vote opens a decision; the facilitator closes it** | No clock or login exists yet. Closing is a deliberate act between playtest phases, like sealing. |
| **Decisions store `applied_effects`** | A later Charter can overturn a vote and reverse *exactly* what it did. Share's −9 demand becomes +9 when overturned. Reaffirming carries the effects forward, so a future overturn still works. |
| **Projects never overfill** | A contribution is capped at what's still needed, so nobody loses materials into a finished pile. |
| **Projects survive seals** | Contributions are stored per settler and per Charter. A project finished by Charter 2 credits Charter 1's contributors too: one structure, built by two generations. |
| **Partial contributions aren't history** | Only the contribution that completes a structure changes the shared world, so only it can become a memory. |
| **Repairs cost half the build cost, rounded up** | Fixing should be cheaper than rebuilding, so inherited problems are worth taking on. |
| **Failures become memories at seal; repairs link to them** | The archive shows *why* a repair mattered: the failure is the repair's cause (`repaired` link). |
| **Missions are derived, never invented** | Each one comes from a real inherited fact (a water gap, a broken structure, an unfinished project) and completes when the world actually changes. |

### A command's flow now

```
POST /commands  (gather | build | vote | start_project | contribute | repair)
  ├─ lock charter, colony, inventory; snapshot colony ("before")
  ├─ handler(action, ctx) → effects        ← rules decide, handler applies
  ├─ insert WorldEvent
  ├─ witness.observe()                      ← memories + links
  ├─ mission_service.check_missions()       ← NEW: completes inherited missions
  └─ commit (all or nothing)
  ▼
CommandResult { ..., memories: [...], missions_completed: [...] }
```

### The seal, extended

```
Stage 3 steps, plus:
  6b  each structure that just failed  → Memory Seed "A Well stopped working"
  6c  active projects carry over; ≥25% funded → Memory Seed "Unfinished: Cistern"
  6d  votes still open in the sealed Charter → status "expired"
  7   conditions now include "An unfinished Cistern"
  7b  Missions for the next Charter: close the water gap, repair X, finish Y
```

---

## 3. What changed (file locations)

```
backend/
├── app/
│   ├── rules/
│   │   ├── decisions.py           NEW  validate_vote, tally, decision_effects, reverse, replace_unlocks
│   │   ├── projects.py            NEW  plan_contribution, progress, remaining, is_complete
│   │   ├── missions.py            NEW  plan_missions, is_complete
│   │   ├── structures.py          CHANGED  check_available, missing_resources, repair_cost, plan_repair
│   │   ├── memory.py              CHANGED  project completions, repairs, links to existing seeds
│   │   └── inheritance.py         CHANGED  structure ids, unfinished projects, failure text
│   ├── models/
│   │   ├── society.py             NEW  Decision, Vote, Project, ProjectContribution, Mission
│   │   └── memory.py              CHANGED  MemorySeed.structure_id
│   ├── schemas/
│   │   ├── commands.py            CHANGED  4 new actions; missions_completed
│   │   ├── society.py             NEW  DecisionOut, ProjectOut, MissionOut, ...
│   │   └── charters.py            CHANGED  SealResult.missions
│   ├── services/
│   │   ├── command_service.py     CHANGED  dispatches 6 actions; checks missions
│   │   ├── society_actions.py     NEW  vote, start_project, contribute, repair handlers
│   │   ├── decision_service.py    NEW  close_decision (overturn logic)
│   │   ├── mission_service.py     NEW  create_missions, check_missions
│   │   ├── witness.py             CHANGED  contributors, structure_id, repair→failure link
│   │   └── charter_service.py     CHANGED  seal steps 6b–6d, 7b
│   ├── api/routes_society.py      NEW  decisions, projects, missions endpoints
│   └── main.py                    CHANGED
├── alembic/versions/0004_decisions_projects_missions.py   NEW
├── tests/
│   ├── test_stage4_rules.py       NEW  22 pure tests
│   └── test_stage4_api.py         NEW  16 end-to-end tests
└── docs/STAGE_4.md                NEW
```

---

## 4. The new commands

All are sent to `POST /commands` like gather and build, with a new `client_command_id` each time.

| `action` | Example | Notes |
| --- | --- | --- |
| `vote` | `{"type":"vote","decision":"water_policy","option":"industrial"}` | One vote per settler per Charter. Options: `industrial`, `conserve`, `share` |
| `start_project` | `{"type":"start_project","structure":"cistern"}` | Free to start; the structure must be unlocked |
| `contribute` | `{"type":"contribute","project_id":"<uuid>","resource":"stone","amount":10}` | Capped at what's still needed. Completing it builds the structure |
| `repair` | `{"type":"repair","structure_id":"<uuid>"}` | Costs half the build cost (Well: 5 stone, 3 timber). Restores condition to 100 and, if it had failed, its effects |

### Water Decision results

| Result | Effect |
| --- | --- |
| Industrial | Unlocks the **Pump House** (+40 water, −2 river health per day) |
| Conserve | Unlock recorded (`decision:conserve`); Filtration research arrives in a later stage |
| Share | Rationing: **water demand −20%** immediately (45 → 36) |
| Tie | **Conserve** wins |

---

## 5. New endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /charters/{id}/decisions` | Votes in this Charter, with live counts while open |
| `POST /charters/{id}/decisions/water_policy/close` | Facilitator: count votes, apply the result, record the memory |
| `GET /colonies/{id}/projects` | All projects with `progress`, `remaining`, `contributor_count` |
| `GET /charters/{id}/missions` | Inherited missions, open and completed |

New error codes:

| Code | Status | When |
| --- | --- | --- |
| `unknown_decision` / `invalid_option` | 400 | Bad vote |
| `already_voted` | 409 | Second vote by the same settler |
| `decision_closed` | 409 | Voting after close, or closing twice |
| `decision_not_found` | 404 | Closing a vote nobody started |
| `no_votes` | 400 | (Safety net; a decision only exists after a vote) |
| `project_not_found` | 404 | Unknown project, or one in another colony |
| `project_completed` | 409 | Contributing to a finished project |
| `resource_not_needed` | 400 | The project needs no more of that resource |
| `structure_not_found` | 404 | Repairing an unknown structure |
| `structure_intact` | 400 | Repairing a structure at 100% |

---

## 6. Play the two-generation scenario by hand

Start clean and run the API:

```powershell
docker compose down -v
docker compose up -d
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8001
```

In http://127.0.0.1:8001/docs:

**Charter 1: Group A**
1. `POST /dev/bootstrap`. Note `colony_id` and `charter_id`.
2. Create **Wanjiru** in Charter 1.
3. **Vote** `share` → **close** the vote. `water_demand` drops 45 → 36. Memory: "The colony chose Share".
4. **Start a project** `cistern`. Copy `effects.project.id`.
5. Gather `quarry` ×2, then **contribute** 10 stone. Progress 33%. No memory yet.
6. Build a **Well** (quarry ×2, forest ×1, build). Water 30 → 40, which meets demand 36 → memories "The first Well" and "Water supply met demand for the first time".
7. **Seal** Charter 1. Look at:
   - `inherited_conditions`: "1 Well from Charter 1", "Enough water", "An unfinished Cistern"
   - `missions`: "Finish the Cistern"
   - `next_charter.unlocks`: `["decision:share"]`

**Charter 2: Group B**
8. Create **Wanjiru II** in Charter 2 with `ancestor_id` = Wanjiru.
9. `GET /charters/{charter 2}/missions`: the inherited goal.
10. Gather quarry ×2 and forest ×2; **contribute** 10 stone, then 10 timber to the Cistern.
    → memory "The first Cistern" ("2 settlers completed … together") and `missions_completed: ["Finish the Cistern"]`.
11. **Vote** `industrial` → **close**. "The colony overturned Share for Industrial"; `water_demand` back to 45; the Pump House is now unlocked.
12. `GET /colonies/{id}/archive`: two generations of history, linked.

To try **repair**: in step 7, the Well is only at 90% after one seal, so it still works.
Repairing it now is routine maintenance (no memory). A failed structure needs condition
below 50, which takes 7 seals at 90% per seal; the test `test_repairing_a_failed_well...`
shortcuts this by setting the condition directly.

---

## 7. Tests

| File | Tests |
| --- | --- |
| `test_rules.py` | 13 |
| `test_commands_api.py` | 13 |
| `test_memory_rules.py` | 11 |
| `test_witness_api.py` | 8 |
| `test_inheritance_rules.py` | 11 |
| `test_inheritance_api.py` | 17 |
| `test_stage4_rules.py` | 22 |
| `test_stage4_api.py` | 16 |
| **Total** | **111** |

Key Stage 4 tests:

| Test | Proves |
| --- | --- |
| `test_next_charter_can_overturn_and_reverse_effects` | An overturned Share restores demand exactly |
| `test_two_settlers_build_a_well_together` | Projects credit every contributor in the memory |
| `test_unfinished_project_is_inherited_and_finished_by_the_next_cohort` | Abandoned → seed → condition → mission → finished by heirs, credited across Charters |
| `test_repairing_a_failed_well_restores_water_and_links_the_failure` | Repair restores effects, completes the mission, and links failure → repair |
| `test_routine_maintenance_is_not_history` | The significance threshold still filters noise |
| `test_water_gap_mission_is_inherited_and_completed` | Missions complete from real world changes |

---

## 8. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `Can't locate revision identified by '0004'` | The migration file didn't copy. Redo step 1.2 |
| `column memory_seeds.structure_id does not exist` | Migration not applied: `python -m alembic upgrade head`, then restart uvicorn |
| `422` on a contribute or repair command | `project_id` / `structure_id` must be full UUIDs; `amount` must be 1–1000 |
| `decision_not_found` when closing | Nobody has voted in *this* Charter. Votes from a sealed Charter don't count |
| Pump House still `structure_locked` after an Industrial vote | The vote wasn't **closed**. Voting alone changes nothing until the facilitator closes it |
| Missions list is empty | Missions are only created when a Charter is **sealed**, and only for the next Charter. Charter 1 never has missions |
| A mission didn't complete when expected | Missions are checked after player **commands**. Closing a vote is not a command, so a mission it satisfies completes on the next command |
| Tests fail with `ImportError ... society_actions` | Partial copy; redo step 1.2 with `-Force` |

---

## 9. Stage 4 checklist

- [ ] `python -m alembic current` → `0004 (head)`
- [ ] `python -m pytest -v` → 111 passed
- [ ] Two-generation scenario (section 6) works: overturn, finished Cistern, completed mission
- [ ] Committed and pushed

## Next: Stage 5, time passes

The backend is now feature-complete for the Water Project's core loop, except that
**the day never advances**. Stage 5 adds a day tick: water shortfalls drain storage,
food is produced and eaten, river health drifts (the Pump House's −2 per day finally
bites), settlement stages are gained and lost, and the Witness records those
environmental turning points. After that come accounts (JWT) and then the Godot client.
