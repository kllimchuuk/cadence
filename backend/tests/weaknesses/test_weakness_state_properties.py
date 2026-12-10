import asyncio
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

from hypothesis import example, given, settings
from hypothesis import strategies as st

from practice.repository import LearningSessionRepository
from weaknesses.models import WeaknessCategory, WeaknessRecord, WeaknessState
from weaknesses.repository import WeaknessRecordRepository
from weaknesses.service import WeaknessService
from weaknesses.skill_keys import SKILL_VOCABULARY

CATEGORY = WeaknessCategory.GRAMMAR
SKILL_KEY = sorted(SKILL_VOCABULARY[CATEGORY])[0]
USER_ID = uuid.uuid4()
SESSION_IDS = [uuid.uuid4() for _ in range(3)]
CLEAN_USES_TO_PROBATION = 3
CLEAN_USES_TO_MASTERED = 6

events = st.lists(
    st.tuples(st.sampled_from(["error", "clean"]), st.sampled_from(SESSION_IDS)),
    max_size=40,
)


class InMemoryWeaknessRepository(WeaknessRecordRepository):
    def __init__(self) -> None:
        self.record: WeaknessRecord | None = None

    async def create(
        self, user_id: uuid.UUID, category: WeaknessCategory, skill_key: str
    ) -> WeaknessRecord:
        self.record = WeaknessRecord(
            user_id=user_id,
            category=category,
            skill_key=skill_key,
            state=WeaknessState.ACTIVE,
            clean_streak=0,
            last_session_id=None,
        )
        return self.record

    async def get_by_user_and_skill(
        self, user_id: uuid.UUID, category: WeaknessCategory, skill_key: str
    ) -> WeaknessRecord | None:
        return self.record

    async def get_active_for_user(self, user_id: uuid.UUID) -> list[WeaknessRecord]:
        raise NotImplementedError()

    async def get_all_for_user(self, user_id: uuid.UUID) -> list[WeaknessRecord]:
        raise NotImplementedError()

    async def update_state(
        self,
        record: WeaknessRecord,
        state: WeaknessState,
        clean_streak: int,
        last_session_id: uuid.UUID | None,
    ) -> WeaknessRecord:
        record.state = state
        record.clean_streak = clean_streak
        record.last_session_id = last_session_id
        return record


def _known_sessions() -> LearningSessionRepository:
    sessions = AsyncMock(spec=LearningSessionRepository)
    sessions.get_by_id.return_value = SimpleNamespace()
    return sessions


def _snapshot(record: WeaknessRecord | None) -> SimpleNamespace | None:
    if record is None:
        return None
    return SimpleNamespace(
        state=record.state,
        clean_streak=record.clean_streak,
        last_session_id=record.last_session_id,
    )


def _replay(
    sequence: list[tuple[str, uuid.UUID]],
) -> list[tuple[SimpleNamespace | None, int]]:
    repository = InMemoryWeaknessRepository()
    service = WeaknessService(repository, _known_sessions())
    clean_uses = 0
    last_session: uuid.UUID | None = None
    observed: list[tuple[SimpleNamespace | None, int]] = []

    async def run() -> None:
        nonlocal clean_uses, last_session
        for kind, session_id in sequence:
            if kind == "error":
                await service.record_error(USER_ID, CATEGORY, SKILL_KEY, session_id)
                clean_uses = 0
            else:
                existed = repository.record is not None
                await service.record_clean_use(USER_ID, CATEGORY, SKILL_KEY, session_id)
                if existed and last_session != session_id:
                    clean_uses += 1
            last_session = session_id
            observed.append((_snapshot(repository.record), clean_uses))

    asyncio.run(run())
    return observed


MASTERED_THEN_MANY_CLEAN_USES = [
    ("error", SESSION_IDS[0]),
    *[("clean", SESSION_IDS[1 + index % 2]) for index in range(9)],
]


@settings(deadline=None)
@given(events)
@example(MASTERED_THEN_MANY_CLEAN_USES)
def test_state_and_streak_stay_inside_the_machine(
    sequence: list[tuple[str, uuid.UUID]],
) -> None:
    for record, _ in _replay(sequence):
        if record is None:
            continue
        assert record.state in set(WeaknessState)
        if record.state != WeaknessState.MASTERED:
            assert 0 <= record.clean_streak < CLEAN_USES_TO_PROBATION


@settings(deadline=None)
@given(events)
def test_probation_and_mastered_need_clean_uses_in_distinct_sessions(
    sequence: list[tuple[str, uuid.UUID]],
) -> None:
    for record, clean_uses in _replay(sequence):
        if record is None:
            continue
        if record.state == WeaknessState.PROBATION:
            assert clean_uses >= CLEAN_USES_TO_PROBATION
        if record.state == WeaknessState.MASTERED:
            assert clean_uses >= CLEAN_USES_TO_MASTERED


@settings(deadline=None)
@given(events, st.sampled_from(SESSION_IDS))
def test_an_error_always_reopens_the_weakness(
    sequence: list[tuple[str, uuid.UUID]], session_id: uuid.UUID
) -> None:
    *_, (record, _) = _replay([*sequence, ("error", session_id)])

    assert record is not None
    assert record.state == WeaknessState.ACTIVE
    assert record.clean_streak == 0
    assert record.last_session_id == session_id


@settings(deadline=None)
@given(events, st.sampled_from(SESSION_IDS))
def test_a_second_clean_use_in_the_same_session_changes_nothing(
    sequence: list[tuple[str, uuid.UUID]], session_id: uuid.UUID
) -> None:
    once = _replay([*sequence, ("clean", session_id)])[-1][0]
    twice = _replay([*sequence, ("clean", session_id), ("clean", session_id)])[-1][0]

    assert (once is None) == (twice is None)
    if once is not None and twice is not None:
        assert (once.state, once.clean_streak) == (twice.state, twice.clean_streak)


@settings(deadline=None)
@given(events)
def test_a_clean_use_never_creates_a_record(
    sequence: list[tuple[str, uuid.UUID]],
) -> None:
    clean_only = [("clean", session_id) for _, session_id in sequence]

    assert all(record is None for record, _ in _replay(clean_only))
