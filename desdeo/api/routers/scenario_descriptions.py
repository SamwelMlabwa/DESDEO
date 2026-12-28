"""Readable scenario descriptions.

    GET /scenarios/descriptions/{problem_id}   descriptions (and chances) of the scenarios of a problem
    PUT /scenarios/descriptions/{problem_id}   set them by hand

A combined CUMULUS problem points to the problem it was built from (parent_problem_id), so the
GET walks up that chain until it finds a problem with stored descriptions, belief questions or a
scenario model, and answers from there.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from desdeo.api.db import get_session
from desdeo.api.models import ProblemDB, User
from desdeo.api.models.beliefs import BeliefAnswersDB, BeliefQuestionsDB, BeliefQuestionSpec
from desdeo.api.models.scenario_descriptions import (
    ScenarioDescriptionsDB,
    ScenarioDescriptionsResponse,
    ScenarioDescriptionsSetRequest,
    ScenarioInfo,
)
from desdeo.api.routers.beliefs import parse_node
from desdeo.api.routers.user_authentication import get_current_user

router = APIRouter(prefix="/scenarios", tags=["Scenarios"])


def describe_from_spec(spec: BeliefQuestionSpec, scenario_tree: dict) -> dict[str, str]:
    """Description of every node of the tree from the outcome labels, e.g. 'C10' -> 'Cold · Cut in July · No cut in August'."""
    labels = {e.id: {o.code: o.label for o in e.outcome_list()} for e in spec.events}
    nodes = (set(scenario_tree) | {c for ch in scenario_tree.values() for c in ch}) - {"ROOT"}
    out = {}
    for node in nodes:
        parts = parse_node(node, spec)
        if parts is not None:
            out[node] = " · ".join(labels[e][c] for e, c in parts)
    return out


def _questions_for(session: Session, problem_id: int) -> BeliefQuestionSpec | None:
    """The belief questions of a problem, or of the template a decision maker's problem was made from."""
    q = session.exec(select(BeliefQuestionsDB).where(BeliefQuestionsDB.problem_id == problem_id)).first()
    if q is None:
        a = session.exec(select(BeliefAnswersDB).where(BeliefAnswersDB.created_problem_id == problem_id)).first()
        if a is not None:
            q = session.exec(
                select(BeliefQuestionsDB).where(BeliefQuestionsDB.problem_id == a.template_problem_id)
            ).first()
    return BeliefQuestionSpec.model_validate(q.spec) if q is not None else None


def store_descriptions_from_questions(session: Session, problem_id: int) -> dict[str, str] | None:
    """Make and store the descriptions of a problem that has belief questions (directly or via its template)."""
    problem = session.get(ProblemDB, problem_id)
    spec = _questions_for(session, problem_id)
    if problem is None or spec is None or not problem.scenario_models:
        return None
    descriptions = describe_from_spec(spec, problem.scenario_models[0].scenario_tree)
    old = session.exec(select(ScenarioDescriptionsDB).where(ScenarioDescriptionsDB.problem_id == problem_id)).first()
    if old is not None:
        old.descriptions = descriptions
        session.add(old)
    else:
        session.add(ScenarioDescriptionsDB(problem_id=problem_id, descriptions=descriptions))
    session.commit()
    return descriptions


def _leaves_in_order(tree: dict) -> list[str]:
    out, stack = [], ["ROOT"]
    while stack:
        node = stack.pop(0)
        children = tree.get(node) or []
        if not children and node != "ROOT":
            out.append(node)
        stack = list(children) + stack
    return out


@router.get("/descriptions/{problem_id}")
def get_descriptions(
    problem_id: int,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ScenarioDescriptionsResponse:
    """Descriptions and chances of the scenarios of a problem (or of the problem it was built from)."""
    current = session.get(ProblemDB, problem_id)
    if current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Problem {problem_id} not found.")
    descriptions: dict[str, str] = {}
    tree, probabilities, source = None, {}, None
    seen = set()
    while current is not None and current.id not in seen:
        seen.add(current.id)
        if not descriptions:
            stored = session.exec(
                select(ScenarioDescriptionsDB).where(ScenarioDescriptionsDB.problem_id == current.id)
            ).first()
            if stored is not None:
                descriptions, source = dict(stored.descriptions), current.id
        if tree is None and current.scenario_models:
            sm = current.scenario_models[0]
            tree, probabilities = sm.scenario_tree, dict(sm.scenario_probabilities or {})
            if not descriptions:
                spec = _questions_for(session, current.id)
                if spec is not None:
                    descriptions, source = describe_from_spec(spec, tree), current.id
        if descriptions and tree is not None:
            break
        current = session.get(ProblemDB, current.parent_problem_id) if current.parent_problem_id else None

    leaves = _leaves_in_order(tree) if tree else sorted(descriptions)
    if not probabilities and leaves:  # no probabilities given: every scenario equally likely
        probabilities = {leaf: 1 / len(leaves) for leaf in leaves}
    scenarios = [
        ScenarioInfo(code=leaf, description=descriptions.get(leaf, leaf), probability=probabilities.get(leaf))
        for leaf in leaves
    ]
    return ScenarioDescriptionsResponse(
        problem_id=problem_id, source_problem_id=source, scenarios=scenarios, descriptions=descriptions
    )


@router.put("/descriptions/{problem_id}")
def set_descriptions(
    problem_id: int,
    request: ScenarioDescriptionsSetRequest,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ScenarioDescriptionsResponse:
    """Store descriptions written by hand (replaces earlier ones)."""
    if session.get(ProblemDB, problem_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Problem {problem_id} not found.")
    old = session.exec(select(ScenarioDescriptionsDB).where(ScenarioDescriptionsDB.problem_id == problem_id)).first()
    if old is not None:
        old.descriptions = request.descriptions
        session.add(old)
    else:
        session.add(ScenarioDescriptionsDB(problem_id=problem_id, descriptions=request.descriptions))
    session.commit()
    return get_descriptions(problem_id, user, session)
