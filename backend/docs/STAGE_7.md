# Stage 7: The Godot client begins

**Goal:** the first playable game. A Godot 4 window where you:

1. **log in** (or create an account)
2. **settle** in the colony's open Charter, as a newcomer or as a **descendant** of an earlier character
3. see the **map**: Forest, Quarry, Riverbank, Ruins around the Colony
4. **click a zone** to send your settler to gather there
5. **build** from the side panel
6. watch the **HUD**: day, stage, water, food, river
7. see **"The Witness recorded…"** the moment something becomes history
8. follow **inherited missions** and read the **archive**
9. as a **facilitator**: advance days and seal the Charter from inside the game

The backend gets two small additions the client needs. Everything else is new client code.

---

## 1. Folder layout

Your repo gets a second top-level folder:

```
echoes/
├── backend/          ← FastAPI (Stages 1–6, plus two small Stage 7 additions)
└── client/           ← NEW: Godot 4 project
```

The zip contains both, as `echoes-backend/` and `echoes-client/`.

---

## 2. Install the backend changes (VS Code)

From `echoes\backend`, venv active:

```powershell
Expand-Archive -Path "$HOME\Downloads\echoes-stage7.zip" -DestinationPath "$HOME\Downloads\echoes-stage7" -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage7\echoes-backend\*" -Destination "." -Recurse -Force
python -m pytest -v
```

**Expected:** `165 passed`. No migration this stage.

### What changed in the backend

| File | Change |
| --- | --- |
| `app/api/routes_world.py` | NEW `GET /colonies`: public list with each colony's open Charter. The client calls this before settling |
| `app/schemas/world.py` | NEW `ColonySummary` |
| `app/schemas/auth.py`, `app/services/legacy_service.py` | `LegacyCharacter` now has `colony_id` and `charter_id`, so the client can find your character in the current Charter |
| `tests/test_client_support_api.py` | NEW: 3 tests |

---

## 3. Install the client

### 3.1 Copy the client folder

From `echoes\backend` (same terminal):

```powershell
New-Item -ItemType Directory -Force ..\client | Out-Null
Copy-Item -Path "$HOME\Downloads\echoes-stage7\echoes-client\*" -Destination "..\client" -Recurse -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage7\echoes-client\.gitignore" -Destination "..\client" -Force
Get-ChildItem ..\client -Force
```

**Expected:** `.gitignore`, `icon.svg`, `project.godot`, `README.md`, `scenes`, `scripts`.

### 3.2 Install Godot

1. Download **Godot 4** (standard edition, not .NET) from the official site, godotengine.org. Version 4.3 or newer.
2. It's a single `.exe`, with no installer. Put it somewhere stable, e.g. `C:\Tools\Godot\`.
3. Run it.

### 3.3 Open the project

1. In the Godot Project Manager: **Import** → browse to `C:\Users\HP\Documents\GitHub\echoes\client\project.godot` → **Import & Edit**.
2. If Godot asks to convert or upgrade the project for a newer 4.x version, accept.
3. Godot creates a hidden `.godot/` cache folder. It's in `client/.gitignore`, so it won't be committed.

### 3.4 Edit scripts in VS Code (optional)

You can keep editing in Godot's built-in editor, or use VS Code:

1. In VS Code, install the extension **godot-tools** (by Geequlim).
2. In Godot: **Editor → Editor Settings → Text Editor → External** → enable **Use External Editor**,
   set **Exec Path** to your `Code.exe`, and **Exec Flags** to `{project} --goto {file}:{line}:{col}`.
3. Keep Godot open while editing in VS Code; the extension uses it for autocompletion.

### 3.5 Run it

1. Start the backend in a terminal (from `echoes\backend`):
   ```powershell
   docker compose up -d
   python -m uvicorn app.main:app --reload --port 8001
   ```
2. In Godot press **F5** (Run Project).

**Expected:** a dark window, **ECHOES OF TOMORROW**, server address `http://127.0.0.1:8001`, username and password fields.

---

## 4. Play the first session

### As the facilitator (solo test)

1. Log in as the facilitator you created in Stage 6 (`golphat`).
2. If no colony exists you'll see **"Found the colony"**. Click it.
3. Name your settler, pick a background, **Settle**.
4. The map appears. Click **Quarry** twice and **Forest** once: the yellow square walks out and back, and `+5 stone`, `+5 timber` appear.
5. Click **Well** in the Build list. HUD water: 30 → 40. Toast: **"The Witness recorded: The first Well"**.
6. **Advance 5 days** (facilitator tools): food falls 60 → 10.
7. **Seal this Charter.** The panel shows **"This Charter has been sealed"**. Click **Settle in the new Charter**.
8. Settle again. **Family line** defaults to **"Descendant of …"**.
9. **Inherited missions** now show "Close the water gap" and "Feed the colony".
   Build a Well → **"Mission complete: Close the water gap"**.
10. **Open the full archive**: two Charters of history.

### As a player

Create a second account with **Create account** on the login screen. As a player you won't see facilitator tools,
and you can only have one settler per Charter. Run the facilitator in a second Godot window with **Debug → Run Multiple Instances**
to play both roles at once.

---

## 5. Client architecture

| Decision | Why |
| --- | --- |
| **The client never decides rules** | It sends commands and draws what the server returns. A modified client gains nothing (Stage 0 authority rule). |
| **`Api` autoload: one result shape** | `{"ok", "status", "data"}` or `{"ok": false, "code", "message", "details"}`. Every screen handles success and failure the same way. |
| **One `HTTPRequest` per call** | Created, awaited, freed. Several requests can be in flight; nothing is shared between them. |
| **UUIDs generated in the client** | `Api.new_uuid()` makes a v4 UUID from `Crypto` random bytes. A command keeps its id if retried, so a network blip can't build two Wells. |
| **One automatic retry on network errors only** | Rule errors (400/403/409) are never retried, because they would just fail again. |
| **UI built in code, not `.tscn` files** | Every layout decision is readable in one script while the design is changing. Screens can move into the editor once the design settles. |
| **Costs on buttons are a display copy** | `STRUCTURES` in `game_screen.gd` only labels buttons. If it drifts from the server, the server's error message wins. |
| **401 anywhere → back to login** | An expired token is handled in one place (`_check`). |
| **Archive text is escaped** | Settler names are player-chosen; `[` would otherwise start a BBCode tag in the archive dialog. |

### Script by script

**`api.gd`**
- `_send()`: builds headers (adds `Authorization: Bearer` when logged in), sends, awaits `request_completed`, parses JSON.
- `_error_from()`: turns `{"detail": {"code", "message"}}` (game errors) and `{"detail": [ … ]}` (FastAPI 422) into one format.
- `command()`: wraps an action with `client_command_id` + `character_id`; retries once on `network_error` with the **same** id.

**`session.gd`**: `account`, `colony`, `charter_id`, `character`, set as you log in and settle; `clear()` on logout.

**`main.gd`**: three screens and the signals between them:
```
Login --logged_in--> Settle --ready_to_play--> Game
Game --needs_new_settler--> Settle      Game/Settle --logged_out--> Login
```

**`settle_screen.gd`**: `GET /colonies` → open Charter → `GET /accounts/me/legacy` → already settled? play : show form.
"Family line" lists your characters from **sealed** Charters of the same colony.

**`game_screen.gd`**:
- `_build_map()`: colored zones with invisible buttons; clicking calls `_gather(source, zone_center)`.
- `_gather()`: tweens the settler out, sends the command, tweens back, shows the result.
- `_handle()`: applies a command result: inventory, HUD, memory and mission toasts; refreshes when history changed.
- `_refresh()`: reloads colony, structures, inventory, Charter status, missions and archive.
- `_advance()` / `_seal()`: facilitator tools.

---

## 6. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| "Can't reach the server at http://127.0.0.1:8001" | Start uvicorn (section 3.5). Check http://127.0.0.1:8001/health in a browser |
| Login works, then "Not Found" errors | The backend is older than Stage 7 (no `GET /colonies`). Redo section 2 and restart uvicorn |
| "No colony has been founded yet" as a player | Log in as the facilitator once and click **Found the colony** |
| Clicking a zone does nothing | A request is still in progress (`_busy`). Wait for the settler to return. If it never returns, check the uvicorn terminal for an error |
| Godot error: `Parse Error` in a script | Copy the exact message (it gives a file and line). Godot 4.3+ is required |
| Godot: "Identifier 'Api' not declared" | Autoloads missing: **Project → Project Settings → Globals/Autoload** should list `Api` and `Session`. Re-copy `project.godot` |
| Window is blank / grey | Check the **Output** and **Debugger** panels at the bottom of the Godot editor for the first error |
| Every action says "Log in first" | The token expired (2 hours by default). You'll be sent to the login screen; log in again |
| A Pump House says "not available yet" | Expected: it needs an Industrial vote, which has no client UI yet (Stage 8). Use /docs to vote and close |
| Two Godot windows both logged in as the same user | Fine for the facilitator. Players are limited to one settler per Charter |

---

## 7. Commit

From the repo root:

```powershell
cd ..
git status        # client/.godot must NOT be listed; .env must NOT be listed
git add .
git commit -m "Stage 7: Godot client begins"
git push
```

## 8. Stage 7 checklist

- [ ] Backend `python -m pytest -v` → 165 passed
- [ ] Godot opens `client/project.godot` with no parse errors
- [ ] Log in, settle, gather, build a Well, see "The Witness recorded: The first Well"
- [ ] Facilitator: advance days, seal, settle as a descendant, complete an inherited mission
- [ ] Committed (no `.godot/`, no `.env`)

## Next: Stage 8, the full player toolkit in the client

- **Vote** on the Water Decision and see live counts; facilitator closes it in-game
- **Community projects**: start, contribute, progress bars, contributor credit
- **Repair** broken structures from the colony view
- **Archive view** with causal links: click a memory to see what caused it and what it led to
- Simple placeholder art in place of colored rectangles
