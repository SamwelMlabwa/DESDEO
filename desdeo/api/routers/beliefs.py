"""Belief elicitation endpoints.

    GET  /beliefs/templates        problems that have belief questions (with their question specs)
    POST /beliefs/preview          what the answers mean (scenario probabilities), nothing is stored
    POST /beliefs/create-problem   make the decision maker's own copy of the problem with these probabilities

One problem per decision maker: the template problem is never changed; each set of answers gives
a new problem (same model, same metadata) whose scenario model carries the decision maker's
probabilities. CUMULUS is then used on that problem as usual.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from desdeo.api.db import get_session
from desdeo.api.models import ProblemDB, User
from desdeo.api.models.beliefs import (
    BeliefAnswersDB,
    BeliefAnswersRequest,
    BeliefCreateResponse,
    BeliefPreviewResponse,
    BeliefQuestionsDB,
    BeliefQuestionSpec,
    BeliefTemplateInfo,
    BeliefStatusResponse,
    ScenarioChance,
)
from desdeo.api.models.scenario import ScenarioModelDB
from desdeo.api.routers.user_authentication import get_current_user
from desdeo.api.routers.utils import copy_problem_metadata
from desdeo.problem import Problem
from desdeo.problem.scenario import ScenarioModel

router = APIRouter(prefix="/beliefs", tags=["Beliefs"])


# ----------------------------------------------------------------------------- the maths (no database)


def event_probabilities(spec: BeliefQuestionSpec, answers: dict) -> dict[str, dict[str, float]]:
    """Turn the answers into a probability for every outcome of every event.

    'which':  tokens / total tokens   (no answer = equal chances)
    'yes_no': k / 10 for yes, 1 - k/10 for no   (no answer = 5 / 10)
    """
    result = {}
    for event in spec.events:
        outcomes = event.outcome_list()
        answer = answers.get(event.id)
        if event.type == "which":
            if answer is None:
                counts = [1.0] * len(outcomes)
            else:
                if not isinstance(answer, list) or len(answer) != len(outcomes):
                    raise ValueError(f"'{event.id}': give one number per outcome ({len(outcomes)}).")
                if any(c < 0 for c in answer) or sum(answer) == 0:
                    raise ValueError(f"'{event.id}': the numbers must be 0 or more and not all 0.")
                counts = [float(c) for c in answer]
            total = sum(counts)
            result[event.id] = {o.code: c / total for o, c in zip(outcomes, counts, strict=True)}
        else:
            k = 5 if answer is None else answer
            if not isinstance(k, (int, float)) or not 0 <= k <= 10:
                raise ValueError(f"'{event.id}': the answer must be a number from 0 to 10.")
            result[event.id] = {outcomes[0].code: k / 10, outcomes[1].code: 1 - k / 10}
    return result


def parse_node(name: str, spec: BeliefQuestionSpec) -> list[tuple[str, str]] | None:
    """Split a scenario name into (event id, outcome code) pairs, following the order of the events.

    'C10' -> [('summer', 'C'), ('cut_july', '1'), ('cut_august', '0')]. Returns None if it does not fit.
    """
    parts, rest = [], name
    for event in spec.events:
        if not rest:
            break
        codes = sorted((o.code for o in event.outcome_list()), key=len, reverse=True)
        code = next((c for c in codes if rest.startswith(c)), None)
        if code is None:
            return None
        parts.append((event.id, code))
        rest = rest[len(code) :]
    return parts if not rest else None


def tree_probabilities(spec: BeliefQuestionSpec, answers: dict, scenario_tree: dict) -> BeliefPreviewResponse:
    """Probability of every node of the scenario tree: the product of its outcomes' probabilities."""
    ev = event_probabilities(spec, answers)
    labels = {e.id: {o.code: o.label for o in e.outcome_list()} for e in spec.events}
    nodes = set(scenario_tree) | {c for children in scenario_tree.values() for c in children}
    nodes.discard("ROOT")
    probabilities, leaves = {"ROOT": 1.0}, []
    for node in sorted(nodes):
        parts = parse_node(node, spec)
        if parts is None:
            raise ValueError(f"Scenario '{node}' does not follow the question spec (outcome codes in event order).")
        p = 1.0
        for event_id, code in parts:
            p *= ev[event_id][code]
        probabilities[node] = p
        if not scenario_tree.get(node):  # a leaf
            leaves.append(
                ScenarioChance(scenario=node, labels=[labels[e][c] for e, c in parts], probability=p)
            )
    leaves.sort(key=lambda s: -s.probability)
    return BeliefPreviewResponse(probabilities=probabilities, leaves=leaves, event_probabilities=ev)


# ----------------------------------------------------------------------------- endpoints


def _template(session: Session, problem_id: int) -> tuple[ProblemDB, BeliefQuestionSpec, ScenarioModelDB]:
    problem_db = session.get(ProblemDB, problem_id)
    questions = session.exec(select(BeliefQuestionsDB).where(BeliefQuestionsDB.problem_id == problem_id)).first()
    if problem_db is None or questions is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Problem {problem_id} has no belief questions.")
    if not problem_db.scenario_models:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Problem {problem_id} has no scenario model.")
    return problem_db, BeliefQuestionSpec.model_validate(questions.spec), problem_db.scenario_models[0]


@router.get("/templates")
def get_templates(
    user: Annotated[User, Depends(get_current_user)], session: Annotated[Session, Depends(get_session)]
) -> list[BeliefTemplateInfo]:
    """Problems that have belief questions, with their questions."""
    out = []
    for q in session.exec(select(BeliefQuestionsDB)).all():
        p = session.get(ProblemDB, q.problem_id)
        if p is not None:
            out.append(
                BeliefTemplateInfo(
                    problem_id=p.id, name=p.name, description=p.description, spec=BeliefQuestionSpec.model_validate(q.spec)
                )
            )
    return out


@router.post("/preview")
def preview(
    request: BeliefAnswersRequest,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> BeliefPreviewResponse:
    """What the answers mean, without storing anything."""
    _, spec, sm_db = _template(session, request.problem_id)
    try:
        return tree_probabilities(spec, request.answers, sm_db.scenario_tree)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e)) from e


@router.post("/create-problem")
def create_problem(
    request: BeliefAnswersRequest,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> BeliefCreateResponse:
    """Make the decision maker's own problem: a copy of the template with their scenario probabilities."""
    template_db, spec, sm_db = _template(session, request.problem_id)
    try:
        result = tree_probabilities(spec, request.answers, sm_db.scenario_tree)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e)) from e

    count = len(session.exec(select(BeliefAnswersDB).where(BeliefAnswersDB.user_id == user.id)).all()) + 1
    base_name = template_db.name.split(" - template")[0]
    name = request.name or f"{base_name} - beliefs of {user.username} ({count})"

    base = Problem.from_problemdb(template_db)
    base = base.model_copy(update={"name": name, "description": f"{base.description or ''} Beliefs: {request.answers}"})
    scenario_model = sm_db.to_scenario_model(base_problem=base)
    fields = {f: getattr(scenario_model, f) for f in ScenarioModel.model_fields if f != "scenario_probabilities"}
    scenario_model = ScenarioModel(**fields, scenario_probabilities=dict(result.probabilities))

    new_problem = ProblemDB.from_problem(base, user)
    session.add(new_problem)
    session.commit()
    session.refresh(new_problem)
    session.add(ScenarioModelDB.from_scenario_model(scenario_model, user=user, base_problem_id=new_problem.id))
    session.commit()
    copy_problem_metadata(template_db, new_problem, session)
    session.add(
        BeliefAnswersDB(
            user_id=user.id,
            template_problem_id=template_db.id,
            created_problem_id=new_problem.id,
            answers=request.answers,
            probabilities=result.probabilities,
        )
    )
    session.commit()
    from desdeo.api.routers.scenario_descriptions import store_descriptions_from_questions  # noqa: PLC0415

    store_descriptions_from_questions(session, new_problem.id)
    return BeliefCreateResponse(**result.model_dump(), problem_id=new_problem.id, problem_name=name)


@router.get("/status/{problem_id}")
def get_status(
    problem_id: int,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> BeliefStatusResponse:
    """Is this a problem that asks for beliefs (a template), or one made from a decision maker's answers?"""
    is_template = (
        session.exec(select(BeliefQuestionsDB).where(BeliefQuestionsDB.problem_id == problem_id)).first() is not None
    )
    answers = session.exec(select(BeliefAnswersDB).where(BeliefAnswersDB.created_problem_id == problem_id)).first()
    return BeliefStatusResponse(
        problem_id=problem_id,
        is_template=is_template,
        template_problem_id=answers.template_problem_id if answers else None,
        answers=answers.answers if answers else None,
    )
