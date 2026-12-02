# Stage 9: Ready for the first playtest

**Goal:** run the Stage 0 experiment with real people and learn something from it.

| Piece | What it does |
| --- | --- |
| **IWER metric** | `GET /charters/{id}/metrics`: of the settlers who inherited a world, how many actively engaged with it, and how |
| **Client telemetry** | The game reports the things the server can't see: archive opened, memory read, cause/effect link followed, tab viewed |
| **MARA's intro** | Every new settler is welcomed; Charter 2+ settlers are told exactly what they inherited |
| **Facilitator metrics view** | In-game: Facilitator tab → **Playtest metrics** |
| **CSV export** | `python -m app.scripts.export_playtest` for analysis afterwards |
| **LAN play + Windows build** | Testers play on their own PCs, no Godot needed |
| **Protocol** | [PLAYTEST.md](PLAYTEST.md): consent, timings, what to watch, interview questions |

---

## 1. Install (VS Code terminal)

```powershell
cd C:\Users\HP\Documents\GitHub\echoes\backend
.venv\Scripts\Activate.ps1
Expand-Archive -Path "$HOME\Downloads\echoes-stage9.zip" -DestinationPath "$HOME\Downloads\echoes-stage9" -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage9\echoes-backend\*" -Destination "." -Recurse -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage9\echoes-client\*" -Destination "..\client" -Recurse -Force

docker compose up -d
python -m alembic upgrade head      # 0006 -> 0007: telemetry_events
python -m pytest -v                 # expected: 179 passed
```

---

## 2. How IWER is measured

Stage 0 defined it as:

```latex
\text{IWER} = \frac{\text{settlers who engaged with inherited conditions}}{\text{settlers exposed to inherited conditions}} \times 100
```

- **Exposed:** every settler in Charter 2 or later. Charter 1 inherits nothing, so its IWER is "not applicable".
- **Engaged:** at least one *active* interaction with what earlier Charters left:

| Reason | How it's detected | Source |
| --- | --- | --- |
| `repaired_inherited` | Repaired a structure built in an earlier Charter | Server: world events |
| `continued_inherited_project` | Contributed to a project started in an earlier Charter | Server: contributions |
| `completed_inherited_mission` | Completed a mission handed down at the seal | Server: missions |
| `viewed_inherited_memory` | Clicked an earlier Charter's memory in the archive | Client telemetry |
| `followed_history_link` | Followed a cause/effect link in the archive | Client telemetry |

**Seeing MARA's intro is not engagement.** It's shown to everyone automatically, so it's recorded
separately (`inheritance_viewed`) and never raises IWER. The archive opening on its newest memory
isn't counted either; only memories the player *clicks* are.

### Why most reasons come from the server

Repairs, contributions and missions are verified world events: a modified client can't fake them.
Only reading history is reported by the client, because nothing in the world changes when you read.
Telemetry is validated (known event types, size limit, your own character only) but is still
self-reported: treat `viewed_inherited_memory` as softer evidence than a repair.

---

## 3. What changed

### Backend

```
backend/
├── app/
│   ├── rules/metrics.py             NEW  ENGAGEMENT_REASONS, TELEMETRY_EVENTS, iwer(), summarise_engagement()
│   ├── models/telemetry.py          NEW  TelemetryEvent
│   ├── services/metrics_service.py  NEW  record_event(), charter_metrics(), engagement detection
│   ├── api/routes_playtest.py       NEW  POST /telemetry, GET /charters/{id}/metrics
│   ├── scripts/export_playtest.py   NEW  CSV + JSON export
│   └── main.py                      CHANGED  mounts routes_playtest
├── alembic/versions/0007_telemetry.py   NEW
├── tests/
│   ├── test_metrics_rules.py        NEW  5 pure tests
│   └── test_playtest_api.py         NEW  9 end-to-end tests
├── docs/PLAYTEST.md                 NEW  the protocol
└── .gitignore                       CHANGED  playtest_exports/
```

| Endpoint | Who | Purpose |
| --- | --- | --- |
| `POST /telemetry` | any logged-in player | `{"event_type", "character_id"?, "data"}`, 201 |
| `GET /charters/{id}/metrics` | facilitator | settlers, actions, memories, missions, telemetry counts, IWER with reasons and names |

### Client

```
client/scripts/
├── api.gd               CHANGED  track(): background, failures ignored
├── session.gd           CHANGED  intro_seen
├── intro_dialog.gd      NEW  MARA's welcome; inherited conditions for Charter 2+
├── metrics_dialog.gd    NEW  facilitator: metrics for every Charter
├── archive_view.gd      CHANGED  tracks archive_opened, memory_viewed (clicks only), link_followed
└── game_screen.gd       CHANGED  intro on arrival, "?" button, tab tracking, metrics button
```

**Design note: `Api.track()` is never awaited by callers.** It runs in the background and ignores
failures, because measurement must never slow down or interrupt play.

---

## 4. Playing over your local network

The testers' PCs talk to the server on **your** PC.

1. **Start the server listening on the network** (not just your own PC):
   ```powershell
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8001
   ```
   Drop `--reload` during a playtest: a file save would restart the server mid-session.

2. **Find your PC's address:**
   ```powershell
   ipconfig
   ```
   Use the **IPv4 Address** of your Wi-Fi or Ethernet adapter, e.g. `192.168.1.23`.

3. **Allow it through Windows Firewall** (PowerShell **as Administrator**, once):
   ```powershell
   New-NetFirewallRule -DisplayName "Echoes backend 8001" -Direction Inbound -Protocol TCP -LocalPort 8001 -Action Allow -Profile Private
   ```
   Your Wi-Fi must be set to a **Private** network (Settings → Network → your network → Private).

4. **On each tester's PC:** open `http://192.168.1.23:8001/health` in a browser. It should show `{"status":"ok"}`.

5. **In the game's login screen:** set **Server** to `http://192.168.1.23:8001`.

**Security note:** this is fine on a home or office network you trust. Don't expose port 8001 to
the internet: there's no HTTPS yet, so passwords would travel unencrypted. Set your own
`JWT_SECRET` in `.env` before anyone else plays (Stage 6).

---

## 5. Exporting the game for Windows

Testers shouldn't need Godot.

1. In Godot: **Editor → Manage Export Templates → Download and Install**. This is a one-time download, about 1 GB, matching your 4.7.2.
2. **Project → Export… → Add… → Windows Desktop.**
3. Set **Export Path** to `build/EchoesOfTomorrow.exe` (inside `client/`, which is git-ignored via `/build/`).
4. Click **Export Project**, untick **Export With Debug** for testers, then **Save**.
5. Godot writes `EchoesOfTomorrow.exe` (and possibly a `.pck` file next to it). Copy **both** to each tester, e.g. zipped on a USB stick.

Windows SmartScreen may warn that the app is from an unknown publisher, because it isn't code-signed.
Testers click **More info → Run anyway**. Tell them before the session.

Godot also creates `export_presets.cfg` in `client/`. Commit it, so future exports reuse the same settings.

---

## 6. Try the metrics yourself first

A solo dry run, with two Godot windows (**Debug → Customize Run Instances → 2**) or the exe plus the editor:

1. Facilitator window: fresh world, found the colony, settle, build a Well, **Seal**.
2. Register a **player** in the second window, settle in Charter 2. **MARA lists what you inherited.**
3. As the player: **History → Open the archive**, click **"The first Well"**.
4. Facilitator: **Facilitator → Playtest metrics**. Charter 2 should show **IWER 100.0%, 1 of 1, read an earlier Charter's memory**.
5. `python -m app.scripts.export_playtest` → check the CSVs open in Excel.

---

## 7. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `relation "telemetry_events" does not exist` | `python -m alembic upgrade head` |
| Metrics show 0 telemetry | The client is older than Stage 9, or the player has no settler yet (events without a character have no Charter) |
| IWER `null` for Charter 2 | Nobody has settled in Charter 2 yet |
| Tester's game: "Can't reach the server" | Check `http://<ip>:8001/health` from their browser; then `--host 0.0.0.0`, the firewall rule, and that the network is Private |
| Works on your PC only | You started uvicorn without `--host 0.0.0.0` |
| Export: "No export template found" | Step 5.1, matching your Godot version exactly |
| Exported game shows a grey window | Copy the `.pck` next to the `.exe`, or re-export with "Embed PCK" enabled |
| `export_playtest` → `password authentication failed` | `.env` must use port 5434 |

---

## 8. Stage 9 checklist

- [ ] `python -m alembic current` → `0007 (head)`
- [ ] `python -m pytest -v` → 179 passed
- [ ] MARA's intro appears for a new settler; the inherited list appears in Charter 2
- [ ] Dry run (section 6) shows IWER 100% for the reading player
- [ ] Export script writes the CSVs
- [ ] Another PC on your network can play
- [ ] Windows export runs on a PC without Godot
- [ ] Read [PLAYTEST.md](PLAYTEST.md), print the observation sheet, run Group A

## After the playtest

Bring back the metrics screenshot, the exported folder's `metrics.json`, and your interview notes.
The next stage should be decided **by what you observe**, not planned in advance. Likely directions:

- the inheritance was invisible → make it louder (map markers on inherited structures, MARA reacting to them)
- players wanted to speak to their heirs → a "message to the next Charter" mechanic
- engagement was high → build the **control** world and run the real comparison from Stage 0
