"""Readable descriptions of the scenarios of a problem.

Scenario names such as "N11" are short codes. For the decision maker each one gets a description,
e.g. "Normal · Cut in July · Cut in August", stored with the problem. When a problem has belief
questions, the descriptions are made from the questions' outcome labels, so nobody writes them by hand.
"""

from pydantic import BaseModel
from sqlmodel import JSON, Column, Field, SQLModel


class ScenarioDescriptionsDB(SQLModel, table=True):
    """Scenario code -> description, for one problem."""

    id: int | None = Field(primary_key=True, default=None)
    problem_id: int = Field(foreign_key="problemdb.id", index=True)
    descriptions: dict = Field(sa_column=Column(JSON))


class ScenarioInfo(BaseModel):
    """One scenario as the decision maker sees it."""

    code: str
    description: str
    probability: float | None = None


class ScenarioDescriptionsResponse(BaseModel):
    """The scenarios of a problem (leaves of the scenario tree), in tree order."""

    problem_id: int
    source_problem_id: int | None
    scenarios: list[ScenarioInfo]
    descriptions: dict[str, str]


class ScenarioDescriptionsSetRequest(BaseModel):
    """Set descriptions by hand (for problems without belief questions)."""

    descriptions: dict[str, str]
