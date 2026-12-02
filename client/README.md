# Echoes of Tomorrow — Godot client

Godot 4 client for the Memory Prototype. It talks to the FastAPI backend in
`../backend` over HTTP. The server decides everything; the client asks and shows.

```
client/
├── project.godot          # main scene + autoloads (Api, Session)
├── icon.svg
├── scenes/main.tscn       # one Control; main.gd swaps screens
└── scripts/
    ├── api.gd             # every HTTP call; one result format; UUIDs; retry
    ├── session.gd         # who is playing, which colony / Charter / character
    ├── ui.gd              # small helpers for building controls in code
    ├── main.gd            # Login → Settle → Game screen flow
    ├── login_screen.gd
    ├── settle_screen.gd
    └── game_screen.gd     # map, HUD, build, missions, memories, facilitator tools
```

Run: start the backend (`python -m uvicorn app.main:app --reload --port 8001`),
open this folder in Godot 4.3+, press **F5**.

Full guide: `../backend/docs/STAGE_7.md`.
