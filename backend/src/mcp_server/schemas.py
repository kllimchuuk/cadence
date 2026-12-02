from pydantic import BaseModel

MAX_SKILL_KEYS = 10


class ActiveWeakness(BaseModel):
    category: str
    skill_key: str
    state: str
    clean_streak: int


class PersonaMemoryView(BaseModel):
    facts: list[str]


class ScenarioContent(BaseModel):
    title: str
    content: str
    distance: float


class GrammarRuleView(BaseModel):
    skill_key: str
    title: str
    content: str
