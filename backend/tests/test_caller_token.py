import uuid

import pytest

from mcp_server.caller_token import CallerTokens
from mcp_server.exceptions import MissingCallerError

KEY = "caller-key"


def test_a_token_carries_the_user_it_was_issued_for() -> None:
    tokens = CallerTokens(KEY, max_age_seconds=60)
    user_id = uuid.uuid4()

    assert tokens.verify(tokens.issue(user_id)) == user_id


def test_a_token_signed_with_another_key_is_rejected() -> None:
    forged = CallerTokens("other-key", max_age_seconds=60).issue(uuid.uuid4())

    with pytest.raises(MissingCallerError):
        CallerTokens(KEY, max_age_seconds=60).verify(forged)


def test_a_tampered_token_is_rejected() -> None:
    tokens = CallerTokens(KEY, max_age_seconds=60)
    issued = tokens.issue(uuid.uuid4())
    other = tokens.issue(uuid.uuid4())
    swapped = f"{other.partition('.')[0]}.{issued.partition('.')[2]}"

    with pytest.raises(MissingCallerError):
        tokens.verify(swapped)


def test_an_expired_token_is_rejected() -> None:
    token = CallerTokens(KEY, max_age_seconds=60).issue(uuid.uuid4())

    with pytest.raises(MissingCallerError):
        CallerTokens(KEY, max_age_seconds=-1).verify(token)


@pytest.mark.parametrize("token", ["", "not-a-token", "a.b.c"])
def test_garbage_is_rejected(token: str) -> None:
    with pytest.raises(MissingCallerError):
        CallerTokens(KEY, max_age_seconds=60).verify(token)


def test_a_signed_value_that_is_not_a_user_id_is_rejected() -> None:
    tokens = CallerTokens(KEY, max_age_seconds=60)
    not_a_user = tokens._serializer.dumps("not-a-uuid")

    with pytest.raises(MissingCallerError):
        tokens.verify(not_a_user)
