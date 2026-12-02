from starlette.testclient import TestClient

from config import Settings
from mcp_server.main import create_app
from tests.helpers import settings_kwargs


def test_the_server_built_from_settings_requires_the_service_token() -> None:
    settings = Settings(_env_file=None, **settings_kwargs())
    client = TestClient(create_app(settings))

    anonymous = client.post("/mcp", json={})
    wrong = client.post("/mcp", json={}, headers={"authorization": "Bearer nope"})

    assert anonymous.status_code == 401
    assert wrong.status_code == 401
