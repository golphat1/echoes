"""End-to-end tests for Stage 6: accounts, roles and ownership."""
import uuid

from tests.conftest import ANONYMOUS

GATHER_FOREST = {"type": "gather", "source": "forest"}


def command(client, headers, character_id, action):
    return client.post("/commands", headers=headers, json={
        "client_command_id": str(uuid.uuid4()), "character_id": character_id, "action": action,
    })


def new_character(client, headers, charter_id, name="Amani", ancestor_id=None):
    body = {"charter_id": charter_id, "name": name, "background": "builder"}
    if ancestor_id:
        body["ancestor_id"] = ancestor_id
    return client.post("/characters", headers=headers, json=body)


# --------------------------------------------------------------- accounts --

def test_register_login_and_me(client, player):
    headers = player("amani")
    me = client.get("/auth/me", headers=headers).json()
    assert me["username"] == "amani"
    assert me["role"] == "player"


def test_default_test_client_is_a_facilitator(client):
    assert client.get("/auth/me").json()["role"] == "facilitator"


def test_usernames_are_unique_ignoring_case(client, player):
    player("Amani")
    response = client.post("/auth/register", headers=ANONYMOUS,
                           json={"username": "amani", "password": "another-password"})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "username_taken"


def test_bad_login_never_reveals_which_part_was_wrong(client, player):
    player("amani")
    wrong_password = client.post("/auth/login", headers=ANONYMOUS, json={"username": "amani", "password": "nope-nope"})
    unknown_user = client.post("/auth/login", headers=ANONYMOUS, json={"username": "ghost", "password": "nope-nope"})
    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()


def test_registration_validation(client):
    short = client.post("/auth/register", headers=ANONYMOUS, json={"username": "amani", "password": "short"})
    symbols = client.post("/auth/register", headers=ANONYMOUS, json={"username": "am ani!", "password": "long-enough"})
    assert short.status_code == symbols.status_code == 422


# ----------------------------------------------------------- authentication --

def test_commands_need_a_login(client, world, character):
    response = command(client, ANONYMOUS, character["id"], GATHER_FOREST)
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "not_authenticated"


def test_garbage_token_is_rejected(client, world, character):
    response = command(client, {"Authorization": "Bearer not.a.token"}, character["id"], GATHER_FOREST)
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_token"


def test_history_stays_public(client, world):
    response = client.get(f"/colonies/{world['colony_id']}/archive", headers=ANONYMOUS)
    assert response.status_code == 200


# ------------------------------------------------------------ facilitators --

def test_players_cannot_run_the_playtest(client, world, player):
    headers = player("amani")
    attempts = [
        client.post("/dev/bootstrap", headers=headers),
        client.post(f"/charters/{world['charter_id']}/seal", headers=headers),
        client.post(f"/charters/{world['charter_id']}/decisions/water_policy/close", headers=headers),
        client.post(f"/colonies/{world['colony_id']}/advance", headers=headers),
    ]
    assert [r.status_code for r in attempts] == [403, 403, 403, 403]
    assert {r.json()["detail"]["code"] for r in attempts} == {"facilitator_only"}


def test_facilitator_may_run_several_characters_in_one_charter(client, world):
    assert new_character(client, {}, world["charter_id"], "One").status_code == 201
    assert new_character(client, {}, world["charter_id"], "Two").status_code == 201


# --------------------------------------------------------------- ownership --

def test_player_character_belongs_to_the_player(client, world, player):
    headers = player("amani")
    created = new_character(client, headers, world["charter_id"]).json()
    me = client.get("/auth/me", headers=headers).json()
    assert created["account_id"] == me["id"]
    assert command(client, headers, created["id"], GATHER_FOREST).status_code == 200


def test_one_character_per_player_per_charter(client, world, player):
    headers = player("amani")
    new_character(client, headers, world["charter_id"])
    response = new_character(client, headers, world["charter_id"], name="Second")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "already_settled"


def test_cannot_command_someone_elses_character(client, world, player):
    amani = player("amani")
    wanjiru = player("wanjiru")
    her_character = new_character(client, wanjiru, world["charter_id"], "Wanjiru").json()

    response = command(client, amani, her_character["id"], GATHER_FOREST)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "not_your_character"


def test_you_can_only_continue_your_own_family_line(client, world, player):
    amani, wanjiru = player("amani"), player("wanjiru")
    hers = new_character(client, wanjiru, world["charter_id"], "Wanjiru").json()
    mine = new_character(client, amani, world["charter_id"], "Amani").json()
    next_charter = client.post(f"/charters/{world['charter_id']}/seal").json()["next_charter"]["id"]

    stolen = new_character(client, amani, next_charter, "Usurper", ancestor_id=hers["id"])
    assert stolen.status_code == 400
    assert stolen.json()["detail"]["code"] == "ancestor_invalid"

    heir = new_character(client, amani, next_charter, "Amani II", ancestor_id=mine["id"])
    assert heir.status_code == 201


# ------------------------------------------------------------------ legacy --

def test_legacy_record_and_titles(client, world, player):
    headers = player("amani")
    founder = new_character(client, headers, world["charter_id"], "Amani").json()
    for action in ({"type": "gather", "source": "quarry"}, {"type": "gather", "source": "quarry"},
                   GATHER_FOREST, {"type": "build", "structure": "well"}):
        assert command(client, headers, founder["id"], action).status_code == 200

    next_charter = client.post(f"/charters/{world['charter_id']}/seal").json()["next_charter"]["id"]
    heir = new_character(client, headers, next_charter, "Amani II", ancestor_id=founder["id"]).json()
    command(client, headers, heir["id"], {"type": "vote", "decision": "water_policy", "option": "conserve"})

    legacy = client.get("/accounts/me/legacy", headers=headers).json()
    assert [(c["name"], c["charter_number"]) for c in legacy["characters"]] == [("Amani", 1), ("Amani II", 2)]
    assert "The first Well" in legacy["memories"]
    assert "The end of Charter 1" in legacy["memories"]
    assert [t["title"] for t in legacy["titles"]] == ["Founder", "Heir", "Voice of the Colony"]
    assert legacy["stats"]["structures_built"] == 1


def test_new_player_has_an_empty_legacy(client, player):
    legacy = client.get("/accounts/me/legacy", headers=player("amani")).json()
    assert legacy["characters"] == []
    assert legacy["titles"] == []
