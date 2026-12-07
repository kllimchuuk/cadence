import uuid

from itsdangerous import BadSignature, URLSafeTimedSerializer

from mcp_server.exceptions import MissingCallerError

CALLER_TOKEN_SALT = "cadence-mcp-caller"
CALLER_TOKEN_MAX_AGE_SECONDS = 60


class CallerTokens:
    def __init__(self, key: str, max_age_seconds: int) -> None:
        self._serializer = URLSafeTimedSerializer(key, salt=CALLER_TOKEN_SALT)
        self._max_age_seconds = max_age_seconds

    def issue(self, user_id: uuid.UUID) -> str:
        return self._serializer.dumps(str(user_id))

    def verify(self, token: str) -> uuid.UUID:
        return self._parse(self._unsign(token))

    def _unsign(self, token: str) -> str:
        try:
            return self._serializer.loads(token, max_age=self._max_age_seconds)
        except BadSignature as error:
            raise MissingCallerError() from error

    @staticmethod
    def _parse(value: str) -> uuid.UUID:
        try:
            return uuid.UUID(value)
        except ValueError as error:
            raise MissingCallerError() from error
