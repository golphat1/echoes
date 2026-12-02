# Stage 6: Accounts and roles

**Goal:** stop trusting whoever calls the API. Until now anyone could command
any character, seal a Charter or advance time. Stage 6 adds:

- **accounts** with passwords and **JWT login**
- **ownership**: you can only command your own characters
- **one character per player per Charter**, so one vote each
- you can only continue **your own** family line (`ancestor_id`)
- a **facilitator** role that alone can bootstrap, seal, close votes and advance time
- the **Legacy record**: your characters across Charters, the memories they
  appear in, and cosmetic **titles** earned from verified history

After this stage the backend is ready for a game client.

---

## 1. Install it in VS Code

The zip contains the **complete** backend (Stages 1–6).

### 1.1 Open the project

1. VS Code → **File → Open Folder** → `C:\Users\HP\Documents\GitHub\echoes`
2. **Terminal → New Terminal** (**Ctrl + `**)

```powershell
cd backend
.venv\Scripts\Activate.ps1
```

### 1.2 Copy the Stage 6 files over your backend

```powershell
Expand-Archive -Path "$HOME\Downloads\echoes-backend-stage6.zip" -DestinationPath "$HOME\Downloads\echoes-stage6" -Force
Copy-Item -Path "$HOME\Downloads\echoes-stage6\echoes-backend\*" -Destination "." -Recurse -Force
```

**Check in the Explorer:**

```
app/core/security.py
app/api/deps.py
app/api/routes_auth.py
app/services/account_service.py
app/services/legacy_service.py
app/scripts/create_facilitator.py
alembic/versions/0006_accounts.py
```

### 1.3 Install the one new package

```powershell
python -m pip install -r requirements.txt
```

This adds **PyJWT** (token signing). Password hashing uses Python's built-in `hashlib.scrypt`, so there's nothing else to install.

### 1.4 Set your token secret

Generate a secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Add it to `backend\.env` (open it in VS Code; it's your file, not in the zip):

```
JWT_SECRET=<paste the long string here>
ACCESS_TOKEN_MINUTES=120
```

Anyone who knows this secret can create tokens for any account, so never commit `.env`.
Without it, the server uses a development secret and prints a warning at startup.

### 1.5 Update the database

```powershell
docker compose up -d
python -m alembic upgrade head
python -m alembic current
```

**Expected:** `Running upgrade 0005 -> 0006, Accounts and roles...` then `0006 (head)`.

### 1.6 Create your facilitator account

```powershell
python -m app.scripts.create_facilitator golphat <your-password>
```

**Expected:** `Created facilitator 'golphat' (…).`

Facilitators can't be created through the API, because then anyone could make themselves one.
The script needs access to the server's database, which only you have.

### 1.7 Run the tests

```powershell
python -m pytest -v
```

**Expected:** `162 passed`.

### 1.8 Commit

**Source Control** → `Stage 6: accounts and roles` → **Commit** → **Sync Changes**.
Check the file list first: `.env` must **not** appear.

---

## 2. Architecture rationale

| Decision | Why |
| --- | --- |
| **scrypt from the standard library** | Slow and memory-hard by design, so stolen hashes are expensive to crack. No third-party hashing library to install or keep compatible. |
| **Each hash stores its own parameters** | `scrypt$16384$8$1$salt$hash`: the cost can be raised later without breaking existing passwords. |
| **Constant-time comparison** | `hmac.compare_digest` takes the same time wherever the bytes differ, so response timing leaks nothing. |
| **Same error for unknown user and wrong password** | And the same amount of hashing work for both, so attackers can't discover which usernames exist. |
| **JWT signed with HS256; algorithm pinned on decode** | Tokens can't be forged or edited. Pinning `algorithms=["HS256"]` blocks the "alg: none" trick. A test proves both. |
| **Security functions take the secret as an argument** | `core/security.py` is pure and unit-tested without settings or a server. |
| **The role is read from the database, not the token** | Demoting a facilitator takes effect immediately, not when their token expires. |
| **`HTTPBearer`, not an OAuth2 password form** | Login takes JSON like every other endpoint, and `/docs` gets an **Authorize** box for pasting the token. |
| **Ownership is checked before the retry lookup** | Otherwise someone could replay another player's `client_command_id` and read their result. |
| **One character per player per Charter** | One person, one vote. Facilitators are exempt so they can run demos and fill small playtests. |
| **Facilitators come from a CLI script** | Privilege comes from access to the server, not from an API anyone can call. |
| **History stays public** | The archive, colonies, charters and missions are readable without login. The world's history is meant to be shared. |
| **Titles are computed, never stored** | They're derived from the archive every time, so they can never disagree with history. They're cosmetic only (Stage 0 rule). |

### Who can do what

| Action | Anonymous | Player | Facilitator |
| --- | --- | --- | --- |
| Read archive, colonies, charters, missions, projects | ✓ | ✓ | ✓ |
| Register, log in | ✓ | ✓ | ✓ |
| `/auth/me`, `/accounts/me/legacy` | | ✓ | ✓ |
| Create a character | | one per Charter | several per Charter |
| `POST /commands` | | own characters only | own characters only |
| `POST /dev/bootstrap` | | | ✓ |
| Seal a Charter | | | ✓ |
| Close a vote | | | ✓ |
| Advance time | | | ✓ |

### How a protected request is checked

```
Authorization: Bearer eyJhbGciOi...
        │
        ▼
deps.current_account
  ├─ no header          → 401 not_authenticated
  ├─ bad / expired token → 401 invalid_token
  ├─ account deleted     → 401 invalid_token
  └─ Account
        │
        ▼ (facilitator-only routes)
deps.require_facilitator
  └─ role != facilitator → 403 facilitator_only
```

---

## 3. What changed (file locations)

```
backend/
├── app/
│   ├── core/
│   │   ├── security.py            NEW  hash_password, verify_password, create/decode token
│   │   └── config.py              CHANGED  jwt_secret, access_token_minutes
│   ├── rules/legacy.py            NEW  LegacyStats, TITLES, earned_titles
│   ├── models/
│   │   ├── account.py             NEW  Account (username, password_hash, role)
│   │   └── character.py           CHANGED  account_id
│   ├── schemas/
│   │   ├── auth.py                NEW  Register/Login/Token/Account/Legacy shapes
│   │   └── world.py               CHANGED  CharacterOut.account_id
│   ├── services/
│   │   ├── account_service.py     NEW  register, authenticate, issue_token, make_facilitator
│   │   ├── legacy_service.py      NEW  build_legacy
│   │   ├── setup_service.py       CHANGED  one per Charter; own ancestors only
│   │   └── command_service.py     CHANGED  ownership check first
│   ├── api/
│   │   ├── deps.py                NEW  current_account, require_facilitator
│   │   ├── routes_auth.py         NEW  /auth/register, /auth/login, /auth/me, /accounts/me/legacy
│   │   └── routes_*.py            CHANGED  protected
│   ├── scripts/create_facilitator.py   NEW
│   └── main.py                    CHANGED  auth router, dev-secret warning
├── alembic/versions/0006_accounts.py   NEW
├── tests/
│   ├── conftest.py                CHANGED  facilitator login by default; `player` fixture
│   ├── test_security_rules.py     NEW  11 pure tests
│   └── test_auth_api.py           NEW  16 end-to-end tests
├── requirements.txt               CHANGED  PyJWT
└── .env.example                   CHANGED  JWT_SECRET
```

### How the old tests keep passing

`conftest.py` now creates a facilitator account and logs every test request in as
that facilitator. Stages 1–5 tests needed **no changes**: the facilitator owns the
characters it creates, may create several per Charter, and may seal, close and advance.
Permission tests pass their own `headers=` to act as a player or anonymously.

---

## 4. Use it in /docs

Start the API:

```powershell
python -m uvicorn app.main:app --reload --port 8001
```

At http://127.0.0.1:8001/docs:

1. **Log in as the facilitator:** `POST /auth/login` with
   `{"username": "golphat", "password": "<yours>"}` → copy `access_token`.
2. Click **Authorize** (padlock, top right), paste the token, **Authorize**, **Close**.
   Every request from /docs now carries it.
3. `POST /dev/bootstrap` → works (facilitator).
4. **Make a player** in a second browser window (or log out via Authorize → Logout):
   `POST /auth/register` `{"username": "amani", "password": "a-good-password"}`, then log in and authorize with that token.
5. As Amani: create a character, gather, build. Then try `POST /charters/{id}/seal` → **403 `facilitator_only`**.
6. Try creating a second character in the same Charter → **409 `already_settled`**.
7. `GET /accounts/me/legacy` → Amani's characters, memories and titles.

Tokens expire after `ACCESS_TOKEN_MINUTES` (default 120). Log in again when you get `invalid_token`.

### Titles

| Title | Earned when |
| --- | --- |
| Founder | A character from Charter 1 appears in a memory |
| Heir | A character continues an ancestor's line |
| Builder | 3+ structures built |
| Many Hands | Contributed to a completed community project |
| Restorer | Brought a failed structure back into service |
| Voice of the Colony | Voted on a colony decision |
| Witnessed | Appears in 5+ memories |

---

## 5. Tests

| File | Tests |
| --- | --- |
| Stages 1–5 | 135 |
| `test_security_rules.py` | 11 |
| `test_auth_api.py` | 16 |
| **Total** | **162** |

Key Stage 6 tests:

| Test | Proves |
| --- | --- |
| `test_edited_token_is_rejected` | Changing a token's payload (e.g. to facilitator) breaks it |
| `test_unsigned_alg_none_token_is_rejected` | The classic unsigned-token attack fails |
| `test_bad_login_never_reveals_which_part_was_wrong` | Usernames can't be discovered by login errors |
| `test_players_cannot_run_the_playtest` | Bootstrap, seal, close and advance are facilitator-only |
| `test_cannot_command_someone_elses_character` | Ownership is enforced |
| `test_you_can_only_continue_your_own_family_line` | No claiming other players' ancestors |
| `test_legacy_record_and_titles` | Titles come from real history across Charters |

---

## 6. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `ModuleNotFoundError: No module named 'jwt'` | Step 1.3: `python -m pip install -r requirements.txt` |
| `column characters.account_id does not exist` | `python -m alembic upgrade head`, restart uvicorn |
| Every request returns `401 not_authenticated` in /docs | Click **Authorize** and paste the token (no `Bearer ` prefix; /docs adds it) |
| `401 invalid_token` after it worked | The token expired, or you changed `JWT_SECRET` (which invalidates all tokens). Log in again |
| Warning `JWT_SECRET is the development default` | Step 1.4. Restart uvicorn after editing `.env` |
| `403 not_your_character` on your old characters | Characters made before Stage 6 have no owner, so nobody can command them. Start a fresh world: `docker compose down -v`, `up -d`, `alembic upgrade head`, recreate the facilitator |
| `create_facilitator` says `password authentication failed` | `.env` must point at port **5434** |
| Tests: `ImportError ... account_service` | Partial copy. Redo step 1.2 with `-Force` |
| Tests fail only in `test_auth_api.py` with `ModuleNotFoundError: tests` | Run pytest from the `backend` folder: `python -m pytest -v` |

---

## 7. Stage 6 checklist

- [ ] `pip install` done; `python -c "import jwt"` works
- [ ] `JWT_SECRET` set in `.env`, no startup warning
- [ ] `python -m alembic current` → `0006 (head)`
- [ ] Facilitator created with the script
- [ ] `python -m pytest -v` → 162 passed
- [ ] /docs walkthrough (section 4): player gets 403 on seal, 409 on a second character
- [ ] Committed and pushed, `.env` **not** included

## The backend is now complete for the Memory Prototype

| Stage | The world can now… |
| --- | --- |
| 1 | accept validated, retry-safe player actions |
| 2 | remember what mattered, and why |
| 3 | be sealed and inherited by the next generation |
| 4 | be voted on, built together, repaired, and given missions |
| 5 | move through time, with consequences that unfold |
| 6 | know who is playing, and who may run the playtest |

## Next: Stage 7, the Godot client begins

- Godot 4 project in `echoes/client/`
- Login screen → token stored in memory
- An HTTP client wrapper that speaks the command format and the error format
- A 2D top-down map: colony, forest, quarry, riverbank, ruins
- Click a place to gather; a build menu; a HUD showing water, food, river, stage
- "The Witness recorded…" notifications from `memories` in command results
