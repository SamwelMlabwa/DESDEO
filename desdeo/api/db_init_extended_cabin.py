"""Put the extended summer cabin (Idea A) into the DESDEO database, so it can be solved in the web interface.

For every Excel belief form in the folder `beliefs/` (next to this file) it adds one problem,
"Extended summer cabin - <name>", with its 12-scenario model and the probabilities from that form.
It also adds one problem with no beliefs (every scenario equally likely), for comparison.

Each problem gets:
    * the scenario model (so CUMULUS offers the uncertainty measures, e.g. E_f_1, E_f_3, robust_f_3);
    * Gurobi as its solver;
    * a short description of a solution (battery, panels, costs, hours without power).

Run from desdeo/api/:
    python db_init_extended_cabin.py            # makes a NEW database (clears the old one)
    python db_init_extended_cabin.py --add      # adds the problems to the existing database

Then start the server and the web interface as usual and log in as analyst / analyst.
"""
# ruff: noqa: T201

import argparse
import warnings
from pathlib import Path

from sqlalchemy_utils import database_exists
from sqlmodel import Session, SQLModel, select

from desdeo.api.config import ServerConfig, SettingsConfig
from desdeo.api.db import engine
from desdeo.api.models import ProblemDB, User, UserRole
from desdeo.api.models.beliefs import BeliefEvent, BeliefOutcome, BeliefQuestionsDB, BeliefQuestionSpec
from desdeo.api.models.problem import (
    DescriptionPart,
    ProblemMetaDataDB,
    SolutionDescriptionMetaData,
    SolverSelectionMetadata,
)
from desdeo.api.models.scenario import ScenarioModelDB
from desdeo.api.routers.user_authentication import get_password_hash
from desdeo.problem.testproblems.summer_cabin_extended import (
    extended_cabin_base_problem,
    extended_cabin_from_excel,
    extended_cabin_scenario_model,
)

BELIEFS_FOLDER = Path(__file__).resolve().parent / "beliefs"
SOLVER = "gurobipy"  # Gurobi only

# The belief questions of the extended cabin. Outcome codes match the scenario names (e.g. "C10").
CABIN_QUESTIONS = BeliefQuestionSpec(
    title="What do you expect next summer?",
    intro="Think of 10 summers like the next one. There are no right answers.",
    unit="summers",
    events=[
        BeliefEvent(
            id="summer", type="which",
            question="Out of 10 summers, how many will be cold, normal or warm?",
            help="Cold = about 3 °C colder than normal in every hour; warm = about 3 °C warmer.",
            outcomes=[
                BeliefOutcome(code="C", label="Cold", help="About 3 °C colder than normal"),
                BeliefOutcome(code="N", label="Normal", help="Like the data DESDEO uses"),
                BeliefOutcome(code="W", label="Warm", help="About 3 °C warmer than normal"),
            ],
        ),
        BeliefEvent(
            id="cut_july", type="yes_no",
            question="Out of 10 summers, in how many will there be a power cut in July?",
            help="A cut of about 8 hours at the start of July.",
            yes_label="Cut in July", no_label="No cut in July",
        ),
        BeliefEvent(
            id="cut_august", type="yes_no",
            question="Out of 10 summers, in how many will there be a power cut in August?",
            help="A cut of about 8 hours at the start of August.",
            yes_label="Cut in August", no_label="No cut in August",
        ),
    ],
)

DESCRIPTION_PARTS = [
    DescriptionPart(text="Investment decisions:"),
    DescriptionPart(label="  Battery installed (1 = yes)", symbol="y", format_spec=".0f"),
    DescriptionPart(label="  Battery capacity", symbol="E", format_spec=".1f", suffix=" kWh"),
    DescriptionPart(label="  Solar panels", symbol="n", format_spec=".0f"),
    DescriptionPart(label="  Investment cost", symbol="f_2", format_spec=".0f", suffix=" €"),
    DescriptionPart(text="Expected performance (with the decision maker's beliefs):"),
    DescriptionPart(label="  Expected electricity cost", symbol="E_f_1", format_spec=".2f", suffix=" €"),
    DescriptionPart(label="  Expected hours without power", symbol="E_f_3", format_spec=".2f", suffix=" h"),
    DescriptionPart(text="Worst case:"),
    DescriptionPart(label="  Worst-case hours without power", symbol="robust_f_3", format_spec=".0f", suffix=" h"),
]


def add_problem_with_scenarios(session: Session, user: User, scenario_model, name: str, description: str) -> int:
    """Store the base problem, its scenario model, Gurobi as solver and the solution description."""
    base = scenario_model.base_problem.model_copy(update={"name": name, "description": description})

    problem_db = ProblemDB.from_problem(base, user)
    session.add(problem_db)
    session.commit()
    session.refresh(problem_db)

    scenario_db = ScenarioModelDB.from_scenario_model(scenario_model, user=user, base_problem_id=problem_db.id)
    session.add(scenario_db)
    session.commit()

    metadata_db = ProblemMetaDataDB(problem_id=problem_db.id, problem=problem_db)
    session.add(metadata_db)
    session.commit()
    session.refresh(metadata_db)
    session.add(SolverSelectionMetadata(metadata_id=metadata_db.id, solver_string_representation=SOLVER))
    session.add(
        SolutionDescriptionMetaData(
            metadata_id=metadata_db.id, parts=[p.model_dump() for p in DESCRIPTION_PARTS], separator="\n"
        )
    )
    session.commit()
    return problem_db.id


def add_scenario_descriptions(session: Session, problem_id: int) -> None:
    """Readable descriptions of the 12 scenarios (e.g. 'N11' -> 'Normal · Cut in July · Cut in August')."""
    from desdeo.api.models.scenario_descriptions import ScenarioDescriptionsDB  # noqa: PLC0415
    from desdeo.api.routers.scenario_descriptions import describe_from_spec  # noqa: PLC0415

    problem = session.get(ProblemDB, problem_id)
    tree = problem.scenario_models[0].scenario_tree
    session.add(ScenarioDescriptionsDB(problem_id=problem_id, descriptions=describe_from_spec(CABIN_QUESTIONS, tree)))
    session.commit()


def fresh_database():
    """Delete all tables and make them again (debug database only)."""
    if not database_exists(engine.url):
        SQLModel.metadata.create_all(engine)
    else:
        warnings.warn("Database already exists. Clearing it.", stacklevel=1)
        SQLModel.metadata.reflect(bind=engine)
        SQLModel.metadata.drop_all(bind=engine)
        SQLModel.metadata.create_all(engine)


def get_or_make_analyst(session: Session) -> User:
    """The analyst user (made if it does not exist yet)."""
    name = ServerConfig.test_user_analyst_name
    user = session.exec(select(User).where(User.username == name)).first()
    if user is None:
        user = User(
            username=name,
            password_hash=get_password_hash(ServerConfig.test_user_analyst_password),
            role=UserRole.analyst,
            group="test",
        )
        session.add(user)
        session.commit()
        session.refresh(user)
    return user


def main(add_only: bool, beliefs_folder: Path, uniform: bool = True):
    if not SettingsConfig.debug:
        print("This script is for the debug (local) database only.")
        return
    if add_only:
        SQLModel.metadata.create_all(engine)  # makes missing tables, keeps the data
    else:
        fresh_database()

    forms = sorted(beliefs_folder.glob("*.xlsx"))
    forms = [f for f in forms if not f.name.startswith("~$") and "template" not in f.name.lower()]
    print(f"Belief forms found in {beliefs_folder}: {[f.name for f in forms] or 'none'}")

    print("Building the base problem (this may take a moment)...")
    base = extended_cabin_base_problem()  # built once, shared by all problems

    with Session(engine) as session:
        user = get_or_make_analyst(session)

        if uniform:
            model = extended_cabin_scenario_model(base_problem=base)
            pid = add_problem_with_scenarios(
                session, user, model,
                name="Extended summer cabin - template (answer the belief questions)",
                description="Twelve scenarios (kind of summer x power cut in July x power cut in August), "
                "every scenario equally likely (1/12).",
            )
            session.add(BeliefQuestionsDB(problem_id=pid, spec=CABIN_QUESTIONS.model_dump()))
            session.commit()
            add_scenario_descriptions(session, pid)
            print(f"Added: template with belief questions (uniform)  (problem id={pid})")

        for path in forms:
            model, answers = extended_cabin_from_excel(path, base_problem=base)
            name = str(answers["name"])
            pid = add_problem_with_scenarios(
                session, user, model,
                name=f"Extended summer cabin - {name}",
                description=(
                    f"Twelve scenarios with the beliefs of {name} (from {path.name}): "
                    f"summer cold/normal/warm = {answers['cold']}/{answers['normal']}/{answers['warm']} out of 10, "
                    f"power cut in July {answers['july']}/10, in August {answers['august']}/10."
                ),
            )
            add_scenario_descriptions(session, pid)
            print(f"Added: {name}  (problem id={pid})")
    print("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--add", action="store_true", help="add to the existing database instead of clearing it")
    parser.add_argument("--beliefs", type=Path, default=BELIEFS_FOLDER, help="folder with the Excel belief forms")
    parser.add_argument("--no-uniform", action="store_true", help="do not add the 'no beliefs' problem")
    args = parser.parse_args()
    main(args.add, args.beliefs, uniform=not args.no_uniform)
