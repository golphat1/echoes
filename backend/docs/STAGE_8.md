# Stage 8: The full player toolkit in the client

**Goal:** everything the backend can do, a player can now do from the game window.

| New in the client | Uses (existing since) |
| --- | --- |
| **Vote** on the Water Decision, see live counts; facilitator **closes** the vote | `vote` command, `GET /charters/{id}/decisions`, `POST …/close` (Stage 4) |
| **Community projects**: start, give materials, progress bars, contributor counts | `start_project` / `contribute`, `GET /colonies/{id}/projects` (Stage 4) |
| **Structures & repair**: condition bars, broken ones flagged, one-click repair | `repair` command (Stage 4), structures in `GET /colonies/{id}` |
| **Archive with cause and effect**: click a memory, see what caused it and what it led to, jump along the chain | `GET /memory-seeds/{id}` (Stage 2) |
| **Drawn map**: trees, rocks, a river whose colour follows its health, structure icons, broken ones crossed out | `river_health` + structures |

**The backend did not change** (only this guide and the README index). No migration, no new tests.

---

## 1. Install (VS Code terminal)

```powershell
cd C:\Users\HP\Documents\GitHub\echoes\backend
.venv\Scripts\Activate.ps1

Get-ChildItem $HOME\Downloads -Filter "echoes-stage8*"     # check the exact name

Expand-Archive -Path "$HOME\Downloads\echoes-stage8.zip" -DestinationPath "$HOME\Downloads\echoes-stage8" -Force

# backend (only docs changed, but keep everything in step)
Copy-Item -Path "$HOME\Downloads\echoes-stage8\echoes-backend\*" -Destination "." -Recurse -Force

# client: into the REPO's client folder
Copy-Item -Path "$HOME\Downloads\echoes-stage8\echoes-client\*" -Destination "..\client" -Recurse -Force
```

**Check:** in VS Code's Explorer, `client/scripts/` now has `catalog.gd`, `map_art.gd`, `archive_view.gd`
and a `panels/` folder with three scripts.

Godot notices changed files automatically. If it's open, click back into its window. If it asks
to reload changed scripts, choose **Reload**.

---

## 2. Run

1. Backend: `python -m uvicorn app.main:app --reload --port 8001` (Docker running).
2. Godot: **F5**.

**Expected:** after logging in, the map has trees, rocks, a river and ruins, and the right panel has tabs:
**Build · Society · Colony · History** (and **Facilitator** if you are one).

---

## 3. Architecture

### Client files

```
client/scripts/
├── api.gd, session.gd, ui.gd, main.gd          (Stage 7; session.gd: + votes)
├── login_screen.gd, settle_screen.gd           (Stage 7, unchanged)
├── catalog.gd            NEW  names, costs, effects, policies (display copy of server rules)
├── map_art.gd            NEW  the drawn map (_draw), river colour, structure icons
├── archive_view.gd       NEW  archive dialog with cause → effect navigation
├── game_screen.gd        REWRITTEN  tabs; wires panels; same HUD, map clicks, toasts
└── panels/
    ├── decision_panel.gd    NEW  vote buttons, live tally, facilitator close
    ├── projects_panel.gd    NEW  start, progress bars, "Give N stone"
    └── structures_panel.gd  NEW  condition bars, repair
```

### Design decisions

| Decision | Why |
| --- | --- |
| **Panels are separate scripts** | `game_screen.gd` was growing toward 600 lines. Each panel owns its controls and its commands; the screen only lays them out and reacts. |
| **One signal for every panel: `acted(result, kind)`** | The screen handles every panel the same way: show memories and missions, show errors, refresh. Adding a panel means emitting this signal. |
| **Panels receive data, they don't fetch it** | `game_screen._refresh()` fetches once and calls `show_state(...)` on each panel. One place decides when the world is reloaded. |
| **`catalog.gd` is the only copy of costs and names** | Stage 7 had costs typed into `game_screen.gd`. Now the map, build buttons, projects and repair all read one table. The server still decides; a drift shows as a clear server error. |
| **The map is drawn, not imported** | `_draw()` with circles, rectangles and polygons: no image files to license or import, and the art reacts to the world (a dying river goes brown). A fixed random seed (2147) keeps trees in place. |
| **"Give N" = everything useful in one click** | The button offers `min(what you have, what the project still needs)`. The server caps it again, so a stale button can't overfill. |
| **The archive jumps by link, not by search** | History in this game is a graph. Walking cause → effect is how a new cohort learns *why* their world is the way it is. |
| **Only the newest archive lookup may update the view** | `_request_counter` stops a slow response from overwriting a faster, later click. |
| **The client remembers your vote only for display** | The server has the real record. If you restart the game, the server's `already_voted` still stops a second vote, and the panel then shows it as cast. |

### How a panel action flows

```
[Give 10 stone] (projects_panel.gd)
   └─ Api.command(character, {"type": "contribute", ...})
        └─ acted.emit(result, "command")
             └─ game_screen._on_panel_acted()
                  ├─ _handle(): inventory, HUD, "The Witness recorded…", "Mission complete…"
                  ├─ _describe_effects(): "Cistern project: 66% funded."
                  └─ _refresh(): reload colony, panels, missions, archive
```

---

## 4. Play it: a two-generation session using everything

Log in as your facilitator. If the world is from an earlier test and you want a clean start:
`docker compose down -v`, `docker compose up -d`, `python -m alembic upgrade head`,
recreate the facilitator with the script, then **Found the colony** in the game.

**Charter 1**
1. **Society tab → Vote Share.** Then **Close the vote**. Toasts: *"The colony chose Share."* and
   *"The Witness recorded: The colony chose Share"*. HUD demand: 45 → 36.
2. **Society → Start "Cistern".** Gather stone (Quarry ×2) → **Give 10 stone**. Bar: 33%.
3. Gather and build a **Well** (Build tab). Water 30 → 40, now meeting demand 36.
   Two memories: the first Well, and water meeting demand.
4. **Facilitator → Advance 5 days.** Watch the food fall in the HUD.
5. **Facilitator → Seal this Charter** → **Build → Settle in the new Charter**.

**Charter 2** (as a descendant)

6. **History tab:** missions *"Finish the Cistern"* and *"Feed the colony"*.
7. **Colony tab:** the Well at **90%**. Gather 5 stone and 5 timber, then **Repair**. No memory,
   because routine maintenance isn't history.
8. **Society:** the Cistern project shows 33% with 1 contributor. Gather and **Give** the rest:
   *"Project complete: Cistern!"*, *"Mission complete: Finish the Cistern"*, and the memory
   *"2 settlers completed the colony's first Cistern together"*, crediting both generations.
9. **Society → Vote Industrial → Close.** *"The colony overturned Share for Industrial"*;
   demand goes back to 45. The Pump House build button now works (if you can afford it).
10. **History → Open the archive.** Select *"Water supply met demand for the first time"* →
    **← Caused by: The first Well**. Click it to jump there.

### See a broken structure and the repair link

Structures only break below 50%, which takes 7 seals. To see it sooner:
**Advance** isn't enough (time doesn't age buildings, only seals do). Seal and resettle 7 times with
one Well and you'll see it crossed out in red on the map and flagged **not working** in the Colony tab.
Repairing it records *"The Well restored"*, and in the archive it shows **← Repairs: A Well stopped working**.

---

## 5. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| Godot: `Parse Error` naming a script and line | Send me the exact message. Note Godot 4.3+ is needed (you have 4.7.2) |
| Godot: "Could not preload resource script … panels/…" | The `panels` folder didn't copy. Check `client/scripts/panels/` exists; redo the client copy line |
| Tabs show but are empty | Check the **Debugger** panel for the first error; usually a missing field from an old backend. Make sure uvicorn is running the Stage 7+ backend |
| Vote buttons are greyed out | You already voted this Charter, the vote is closed, or the Charter is sealed. The status line above the buttons says which |
| "Close the vote" is greyed out | Nobody has voted yet in this Charter, or it's already closed |
| "Give …" buttons say "No stone to give" | Gather that resource first; buttons update after a refresh (automatic when the Society or Colony tab is open) |
| Repair button greyed out at 90% | Not enough materials. Hover for the hint. A Well repair needs 5 stone and 3 timber |
| Archive link button is greyed out | That memory belongs to a different colony, which can't happen in the prototype. Report it if you see it |
| The river stays blue after building a Pump House | Correct: the drift happens per **day**. Advance days (facilitator) and watch it turn brown as health falls |

---

## 6. Commit

```powershell
cd ..
git status        # no client/.godot, no backend/.env
git add .
git commit -m "Stage 8: voting, projects, repair, causal archive, drawn map"
git push
```

## 7. Stage 8 checklist

- [ ] Godot runs with no errors in the Debugger panel
- [ ] Map shows drawn zones; river colour changes after Pump House + advancing days
- [ ] Vote, close, and see the policy change in the Society tab
- [ ] A project finished across two Charters credits both settlers
- [ ] Repair works from the Colony tab
- [ ] The archive jumps from an effect to its cause
- [ ] Committed and pushed

## Next: Stage 9, the first real playtest

The prototype can now run the Stage 0 experiment: Group A plays Charter 1, Group B inherits it.
Stage 9 prepares that:

- a **playtest script** for you as facilitator (timings, what to say, when to seal)
- a short **onboarding** in the client: MARA's first lines and a "what is the Witness?" panel
- **event logging for measurement**: how often players open inherited memories, interact with
  inherited structures, and complete inherited missions (the IWER metric from Stage 0)
- a **Windows export** of the client, so testers don't need Godot
