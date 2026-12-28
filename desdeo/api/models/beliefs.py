"""Belief elicitation: question specs stored with a problem, and the decision makers' answers.

A *question spec* describes the uncertain events of a scenario problem once, so that any
problem with a scenario tree can ask its decision makers for their beliefs in the same way.

Two kinds of question cover most cases:

    * "which":  one of several outcomes happens (e.g. a cold, normal or warm summer).
                The decision maker places 10 tokens on the outcomes.
    * "yes_no": something happens or not (e.g. a power cut in July).
                The decision maker says in how many of 10 cases it happens.

Scenario names follow one rule: a node of the scenario tree is named by the outcome codes of the
events, in the order of the spec (e.g. "C10" = cold summer, cut in July, no cut in August).
"""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field as PydanticField
from sqlmodel import JSON, Column, Field, SQLModel


class BeliefOutcome(BaseModel):
    """One possible outcome of an event."""

    code: str = PydanticField(description="Code of the outcome in the scenario names, e.g. 'C'.")
    label: str = PydanticField(description="Short name shown to the decision maker, e.g. 'Cold'.")
    help: str | None = PydanticField(default=None, description="Optional explanation of the outcome.")


class BeliefEvent(BaseModel):
    """One uncertain event, asked as one question."""

    id: str = PydanticField(description="Identifier, e.g. 'summer'.")
    type: Literal["which", "yes_no"]
    question: str = PydanticField(description="The question as the decision maker reads it.")
    help: str | None = PydanticField(default=None, description="Definitions shown under the question.")
    outcomes: list[BeliefOutcome] = PydanticField(
        default_factory=list,
        description="'which': two or more outcomes. 'yes_no': leave empty for codes '1' (yes) and '0' (no).",
    )
    yes_label: str = "Yes"
    no_label: str = "No"

    def outcome_list(self) -> list[BeliefOutcome]:
        """The outcomes, with the default yes/no outcomes filled in."""
        if self.type == "yes_no" and not self.outcomes:
            return [BeliefOutcome(code="1", label=self.yes_label), BeliefOutcome(code="0", label=self.no_label)]
        return self.outcomes


class BeliefQuestionSpec(BaseModel):
    """All questions for one problem."""

    title: str = "What do you expect?"
    intro: str = "Think of 10 cases like the coming one. There are no right answers."
    unit: str = PydanticField(default="cases", description="What is counted out of 10, e.g. 'summers'.")
    events: list[BeliefEvent]


class BeliefQuestionsDB(SQLModel, table=True):
    """The question spec of a (template) problem."""

    id: int | None = Field(primary_key=True, default=None)
    problem_id: int = Field(foreign_key="problemdb.id", index=True)
    spec: dict = Field(sa_column=Column(JSON))


class BeliefAnswersDB(SQLModel, table=True):
    """One decision maker's answers and the problem made from them."""

    id: int | None = Field(primary_key=True, default=None)
    user_id: int | None = Field(foreign_key="user.id", default=None)
    template_problem_id: int = Field(foreign_key="problemdb.id")
    created_problem_id: int | None = Field(foreign_key="problemdb.id", default=None)
    answers: dict = Field(sa_column=Column(JSON))
    probabilities: dict = Field(sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


# ----------------------------------------------------------------------------- requests / responses


class BeliefTemplateInfo(BaseModel):
    """A problem that has belief questions."""

    problem_id: int
    name: str
    description: str | None
    spec: BeliefQuestionSpec


class BeliefAnswersRequest(BaseModel):
    """The answers of one decision maker.

    answers[event_id]:
        'which'  -> list of token counts, one per outcome, summing to 10 (or null = "I don't know");
        'yes_no' -> number 0..10 (or null = "I don't know").
    """

    problem_id: int
    answers: dict[str, list[int] | int | None]
    name: str | None = None


class ScenarioChance(BaseModel):
    """The chance of one scenario (a leaf of the tree)."""

    scenario: str
    labels: list[str]
    probability: float


class BeliefPreviewResponse(BaseModel):
    """What the answers mean: probabilities of every node and the leaves, most likely first."""

    probabilities: dict[str, float]
    leaves: list[ScenarioChance]
    event_probabilities: dict[str, dict[str, float]]


class BeliefCreateResponse(BeliefPreviewResponse):
    """The decision maker's new problem."""

    problem_id: int
    problem_name: str


class BeliefStatusResponse(BaseModel):
    """Whether a problem asks for beliefs, or was made from a decision maker's answers."""

    problem_id: int
    is_template: bool
    template_problem_id: int | None = None
    answers: dict | None = None
