# Playtest protocol: the first inheritance test

**The question (from Stage 0):** does inheriting the verified consequences of
real previous players make the game more interesting than a world with static
history?

**What this first playtest can answer:** whether players *notice*, *understand*
and *engage with* an inheritance. With 2–8 players per group, it can't prove a
statistical difference. Treat it as an observed, interviewed playtest. IWER is a
number to watch, not a verdict.

---

## 1. Who and when

| Item | Plan |
| --- | --- |
| Group A (Charter 1) | 2–4 players, one 60–75 minute session |
| Group B (Charter 2) | 2–4 **different** players who haven't seen the game, a day or more later |
| Optional Group C (Charter 3) | Repeat with new players to see a third generation |
| You | Facilitator account; one screen showing the Facilitator tab |
| Venue | Same room or a call with screen sharing. You need to **watch** them play |

Don't tell Group B anything about Group A beyond "others played before you."

## 2. Consent (read aloud, get a yes)

> This is a test of a game I'm building, not a test of you. I'll watch you play
> and take notes. The game records what you do in it (actions, which screens you
> open) and the name you give your settler, to help me improve it. Your username
> and settler name appear in the game's history, which later players will read.
> Choose a username you're comfortable with. Afterwards I'll ask a few questions.
> You can stop at any time, and you can ask me to delete your data.

Exported data (`playtest_exports/`) contains usernames: keep it private, and delete it when you're done.

## 3. Before each session (15 minutes)

- [ ] `python -m pytest -v` passes on the machine that runs the server
- [ ] Docker running; `python -m uvicorn app.main:app --host 0.0.0.0 --port 8001` (see the Stage 9 guide for LAN play)
- [ ] Each tester's PC can open `http://<server-ip>:8001/health`
- [ ] Testers have the exported game (`EchoesOfTomorrow.exe`) and can register
- [ ] **Group A only:** fresh world: `docker compose down -v`, `up -d`, `alembic upgrade head`, recreate your facilitator, then **Found the colony** in the game
- [ ] **Group B:** do **not** reset anything. Check the Facilitator tab shows Charter 2 open
- [ ] Notebook ready: the observation sheet (section 6)

## 4. Group A script (Charter 1)

| Time | What you do |
| --- | --- |
| 0:00 | Consent. "Register, settle, and do whatever you think the colony needs." Nothing more |
| 0:05 | They play. **Don't help** unless they're stuck for 2+ minutes; note every time you help |
| 0:20 | Facilitator: **Advance 1 day** |
| 0:25 | If nobody has voted, say once: "There's a vote in the Society tab." |
| 0:30 | **Advance 1 day** |
| 0:40 | **Close the vote** (if anyone voted). **Advance 1 day** |
| 0:50 | "Ten minutes left. Whatever you leave unfinished, the next group inherits." |
| 1:00 | **Advance 2 days**, then **Seal this Charter** |
| 1:05 | Interview (section 7) |

Telling Group A that others will inherit their world is deliberate: it's part of the game's promise.

## 5. Group B script (Charter 2)

| Time | What you do |
| --- | --- |
| 0:00 | Consent. "Register, settle, and do whatever you think the colony needs." |
| 0:02 | MARA's intro appears. **Note how long they read it** and whether they mention anything in it |
| 0:05–1:00 | Same timeline as Group A: advance days at 0:20, 0:30, 0:40; vote reminder at 0:25 |
| 0:50 | Same ten-minute warning |
| 1:00 | Do **not** seal unless you're running a Group C |
| 1:00 | Facilitator tab → **Playtest metrics**. Screenshot Charter 2's IWER |
| 1:05 | Interview (section 7, both parts) |

Afterwards: `python -m app.scripts.export_playtest` and keep the folder with your notes.

## 6. Observation sheet (one per player)

| Minute | What they did or said | Inheritance-related? |
| --- | --- | --- |
| | | |

Note especially:
- the first time they open the **History** tab or the **archive**
- anything they say about the previous group ("who built this?", "why is the river…")
- repairing, finishing or overturning something they inherited
- confusion: what they clicked that did nothing, and what they expected

## 7. Interview (5–10 minutes, record answers word for word)

**Everyone**
1. In one sentence, what was this game about?
2. What did you spend most of your time doing? Why?
3. What was confusing?
4. Would you play again? What would make you come back?

**Group A only**
5. Did knowing someone would inherit your colony change anything you did?
6. What do you hope the next group notices?

**Group B only**
7. Did you feel the world was shaped by real players? What told you that?
8. Did anything the previous group did help you? Get in your way?
9. Did you read the archive? Was there a moment where you understood *why* something was the way it was?
10. If you could leave one message for the next group, what would it be?

Question 10 is a hint for future design: players may want a way to speak to their heirs.

## 8. After both groups: what to look at

| Evidence | Where |
| --- | --- |
| IWER and its reasons per Charter | Facilitator tab → Playtest metrics, or `metrics.json` |
| What Group B actually did with inherited things | `world_events.csv` (repair / contribute), `missions.csv` |
| Whether they read history | `telemetry.csv` (`archive_opened`, `memory_viewed`, `link_followed`) |
| What the world remembered | `memory_seeds.csv`, `memory_links.csv` |
| Why they did it | Your observation sheets and interview answers |

### Reading the result honestly

- **High IWER, positive interviews:** promising. Next, run the **control** comparison
  (a world with developer-written history) before claiming the mechanic is the reason.
- **High IWER, flat interviews:** players engage because missions tell them to, not
  because they care. Look at question 7.
- **Low IWER:** the inheritance may be invisible. Did they open MARA's intro? The History tab?
  That's a design problem to fix, not proof that the idea fails.
- **Any result with 2–4 players** is a signal to investigate, never a conclusion.
