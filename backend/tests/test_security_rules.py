"""Pure tests for password hashing, tokens and legacy titles."""
import time

import jwt
import pytest

from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.rules.legacy import LegacyStats, earned_titles

SECRET = "test-secret-that-is-long-enough-for-hs256"


# --------------------------------------------------------------- passwords --

def test_password_round_trip():
    stored = hash_password("correct horse")
    assert stored.startswith("scrypt$16384$8$1$")
    assert verify_password("correct horse", stored) is True
    assert verify_password("wrong horse", stored) is False


def test_same_password_gets_different_hashes():
    assert hash_password("same-password") != hash_password("same-password")


def test_malformed_hash_is_rejected_not_crashed():
    assert verify_password("anything", "not-a-hash") is False
    assert verify_password("anything", "bcrypt$1$2$3$4$5") is False


# ------------------------------------------------------------------ tokens --

def test_token_round_trip():
    token = create_access_token(account_id="abc", role="player", secret=SECRET, minutes=5)
    claims = decode_access_token(token, secret=SECRET)
    assert claims["sub"] == "abc"
    assert claims["role"] == "player"


def test_token_signed_with_another_secret_is_rejected():
    token = create_access_token(account_id="abc", role="player", secret="another-secret-also-long-enough-x", minutes=5)
    with pytest.raises(TokenError):
        decode_access_token(token, secret=SECRET)


def test_edited_token_is_rejected():
    token = create_access_token(account_id="abc", role="player", secret=SECRET, minutes=5)
    header, payload, signature = token.split(".")
    forged = jwt.encode({"sub": "abc", "role": "facilitator", "exp": int(time.time()) + 300},
                        "attacker-key-that-is-long-enough-too", algorithm="HS256")
    with pytest.raises(TokenError):
        decode_access_token(".".join([header, forged.split(".")[1], signature]), secret=SECRET)


def test_expired_token_is_rejected():
    token = create_access_token(account_id="abc", role="player", secret=SECRET, minutes=-1)
    with pytest.raises(TokenError) as exc:
        decode_access_token(token, secret=SECRET)
    assert "expired" in str(exc.value)


def test_unsigned_alg_none_token_is_rejected():
    unsigned = jwt.encode({"sub": "abc", "role": "facilitator", "exp": int(time.time()) + 300}, None, algorithm="none")
    with pytest.raises(TokenError):
        decode_access_token(unsigned, secret=SECRET)


# ------------------------------------------------------------------ legacy --

def stats(**overrides) -> LegacyStats:
    base = dict(characters=1, founded=False, heirs=0, memories=0, structures_built=0,
                restorations=0, votes=0, completed_projects=0)
    return LegacyStats(**{**base, **overrides})


def test_new_player_has_no_titles():
    assert earned_titles(stats()) == []


def test_titles_follow_verified_history():
    titles = [t["title"] for t in earned_titles(stats(founded=True, structures_built=3, votes=1, memories=5))]
    assert titles == ["Founder", "Builder", "Voice of the Colony", "Witnessed"]


def test_two_structures_is_not_yet_a_builder():
    assert earned_titles(stats(structures_built=2)) == []
