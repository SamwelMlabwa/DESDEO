"""Extended summer cabin (Idea A): the summer cabin with 12 scenarios and the decision maker's beliefs.

This file is a copy-and-extend of DESDEO's summer cabin (summer_cabin_electricity.py). It does NOT
change the original problem. It builds:

    * the base problem: DESDEO's split summer cabin (June, July, August), renamed;
    * 12 scenarios: kind of summer (cold / normal / warm) x power cut in July (yes / no)
      x power cut in August (yes / no);
    * the scenario probabilities, from the decision maker's Excel belief form ("out of 10" answers),
      or the same probability for every scenario if no form is given.

Put this file in  desdeo/problem/testproblems/summer_cabin_extended.py  and import it as

    from desdeo.problem.testproblems.summer_cabin_extended import extended_cabin_scenario_model

The main functions are:

    read_beliefs(path)                      -> the answers in one Excel belief form
    answers_to_probabilities(answers)       -> the probability of every node of the scenario tree
    extended_cabin_scenario_model(...)      -> the DESDEO ScenarioModel (base problem + 12 scenarios)
    extended_cabin_from_excel(path)         -> the same, with the probabilities from one Excel form
"""

from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from desdeo.problem import (
    Constraint,
    ConstraintTypeEnum,
    Objective,
    Problem,
    TensorConstant,
    TensorVariable,
    VariableTypeEnum,
)
from desdeo.problem.scenario import Scenario, ScenarioModel
from desdeo.problem.testproblems.summer_cabin_electricity import summer_cabin_battery_problem_split

# ---------------------------------------------------------------------------------------------
# 1. Settings of the real summer
# ---------------------------------------------------------------------------------------------
SEGMENT_HOURS = 736  # hours in each of the three segments (June, July, August): 2208 / 3
FIRST_HOUR = 0  # the model starts at the first hour of 1 June
OUTAGE_HOURS = 8  # a power cut lasts 8 hours, at the start of July and/or August
BIG_M = 15.0  # largest possible unmet electricity in one hour (kWh)

TEMPERATURE_CHANGE = {"cold": -3.0, "normal": 0.0, "warm": 3.0}  # degrees C added to every hour
SUMMERS = {"C": "cold", "N": "normal", "W": "warm"}
JULY_NODES = [s + j for s in SUMMERS for j in "10"]  # C1, C0, N1, N0, W1, W0
SCENARIOS = [node + a for node in JULY_NODES for a in "10"]  # C11, C10, C01, C00, ..., W00

LIN = {"is_linear": True, "is_convex": True, "is_twice_differentiable": True}  # needed by Gurobi


def describe(scenario: str) -> str:
    """Explain a scenario name in words, e.g. 'C10' -> 'cold summer, power cut in July, no power cut in August'."""
    s, j, a = scenario
    july = "power cut" if j == "1" else "no power cut"
    august = "power cut" if a == "1" else "no power cut"
    return f"{SUMMERS[s]} summer, {july} in July, {august} in August"


# ---------------------------------------------------------------------------------------------
# 2. The base problem (a renamed copy of DESDEO's split summer cabin)
# ---------------------------------------------------------------------------------------------
def extended_cabin_base_problem() -> Problem:
    """DESDEO's split summer cabin, renamed. It is the 'normal summer, no power cuts' case."""
    base = summer_cabin_battery_problem_split()
    return base.model_copy(
        update={
            "name": "Extended summer cabin (Idea A)",
            "description": (
                "Summer cabin with battery and solar panels. Twelve scenarios: kind of summer "
                "(cold, normal, warm) x 8-hour power cut in July (yes/no) x in August (yes/no). "
                "Scenario probabilities come from the decision maker's 'out of 10' answers."
            ),
        }
    )


# ---------------------------------------------------------------------------------------------
# 3. Electricity use in a cold, normal or warm summer
# ---------------------------------------------------------------------------------------------
def load_parts(seed: int = 6969) -> pd.DataFrame:
    """DESDEO's hourly electricity use, kept as separate parts (same random numbers as DESDEO).

    Returns one row per hour (1 June - 31 August 2025) with the columns base, daily, cook, noise
    and t_heat (the temperature used for the heating).
    """
    rng = np.random.default_rng(seed)
    hours = pd.date_range("2025-06-01", "2025-08-31 23:00", freq="h")
    month_temperature = {6: 14, 7: 18, 8: 15}

    def temperature(ts):
        return month_temperature[ts.month] + 5 * np.sin((ts.hour - 15) / 24 * 2 * np.pi) + rng.normal(0, 1.5)

    def daily_routine(hour):
        return 0.1 if hour < 6 else 0.8 if hour < 9 else 0.4 if hour < 17 else 1.0 if hour < 22 else 0.3

    rows = []
    for ts in hours:
        temperature(ts)  # DESDEO draws one temperature here (stored, not used for the heating)
        base = rng.uniform(0.2, 0.35)
        daily = daily_routine(ts.hour)
        t_heat = temperature(ts)  # ... and a second one that is used for the heating
        cook = rng.uniform(0.8, 1.8) if (ts.hour in (7, 12, 18) and rng.random() < 0.5) else 0.0
        noise = rng.normal(0, 0.05)
        rows.append({"base": base, "daily": daily, "t_heat": t_heat, "cook": cook, "noise": noise})
    return pd.DataFrame(rows, index=hours)


_PARTS = None


def cabin_load(start: int, end: int, temperature_change: float = 0.0) -> list[float]:
    """Electricity use (kWh) in hours start ... end-1 of the summer, with every temperature changed.

    heating = 0.2 kWh for every degree below 18 C;
    total   = base + daily routine + heating + cooking + noise (at least 0.15 kWh).
    With temperature_change = 0 this is exactly DESDEO's load.
    """
    global _PARTS
    if _PARTS is None:
        _PARTS = load_parts()
    p = _PARTS.iloc[start:end]
    heating = np.maximum(0.0, (18.0 - (p.t_heat.to_numpy() + temperature_change)) * 0.2)
    load = p.base.to_numpy() + p.daily.to_numpy() + heating + p.cook.to_numpy() + p.noise.to_numpy()
    return np.maximum(load, 0.15).tolist()


def summer_load_pool(segment_hours: int, first_hour: int):
    """Loads of July (l_s2) and August (l_s3) in a cold and in a warm summer.

    They have the same symbols as the loads in the base problem, so a scenario that uses them
    REPLACES the normal-summer load. Returns (pool, position) where position[(k, s)] is the index.
    """
    pool, position = [], {}
    for k in (2, 3):
        start = first_hour + (k - 1) * segment_hours
        for s in ("C", "W"):
            position[(k, s)] = len(pool)
            pool.append(
                TensorConstant(
                    name=f"Load segment {k}, {SUMMERS[s]} summer",
                    symbol=f"l_s{k}",
                    shape=[segment_hours],
                    values=cabin_load(start, start + segment_hours, TEMPERATURE_CHANGE[SUMMERS[s]]),
                )
            )
    return pool, position


# ---------------------------------------------------------------------------------------------
# 4. Power cuts
# ---------------------------------------------------------------------------------------------
def power_cut_pool(outage_hours: int, big_m: float = BIG_M):
    """Variables and constraints of a power cut of `outage_hours` hours at the start of July and of August.

    During the cut: no buying or selling, the battery and the panels must cover the load, and
    whatever they cannot cover is 'unmet'. z = 1 marks an hour without power.
    """
    variables, var_position, constraints, con_position = [], {}, [], {}
    for k in (2, 3):
        first = ["Tuple", 1, outage_hours]  # the first hours of the segment
        for v in (
            TensorVariable(
                name=f"Unmet electricity s{k}", symbol=f"unmet_s{k}", shape=[outage_hours],
                variable_type=VariableTypeEnum.real, lowerbounds=0.0, upperbounds=None, initial_values=0.0,
            ),
            TensorVariable(
                name=f"Hour without power s{k}", symbol=f"z_s{k}", shape=[outage_hours],
                variable_type=VariableTypeEnum.binary, lowerbounds=0, upperbounds=1, initial_values=0,
            ),
        ):
            var_position[v.symbol] = len(variables)
            variables.append(v)
        for c in (
            Constraint(
                name=f"No trade during the cut s{k}", symbol=f"outage_trade_s{k}",
                func=["Add", ["Extract", f"buy_s{k}", first], ["Extract", f"sell_s{k}", first]],
                cons_type=ConstraintTypeEnum.EQ, **LIN,
            ),
            Constraint(
                name=f"Balance during the cut s{k}", symbol=f"energy_bal_out_s{k}",
                func=["Add", ["Extract", f"d_s{k}", first], ["Negate", ["Extract", f"c_s{k}", first]],
                      ["Multiply", "n", ["Extract", f"sol_s{k}", first]], f"unmet_s{k}",
                      ["Negate", ["Extract", f"l_s{k}", first]]],
                cons_type=ConstraintTypeEnum.EQ, **LIN,
            ),
            Constraint(  # same symbol as the base balance: replaces it, without the cut hours
                name=f"Balance after the cut s{k}", symbol=f"energy_bal_s{k}",
                func=["Add", ["Exclude", f"buy_s{k}", first], ["Negate", ["Exclude", f"sell_s{k}", first]],
                      ["Exclude", f"d_s{k}", first], ["Negate", ["Exclude", f"c_s{k}", first]],
                      ["Multiply", "n", ["Exclude", f"sol_s{k}", first]], ["Negate", ["Exclude", f"l_s{k}", first]]],
                cons_type=ConstraintTypeEnum.EQ, **LIN,
            ),
            Constraint(
                name=f"Unmet only in hours without power s{k}", symbol=f"bigm_s{k}",
                func=["Subtract", f"unmet_s{k}", ["Multiply", big_m, f"z_s{k}"]],
                cons_type=ConstraintTypeEnum.LTE, **LIN,
            ),
        ):
            con_position[c.symbol] = len(constraints)
            constraints.append(c)
    return variables, var_position, constraints, con_position


def hours_without_power(segments: tuple[int, ...]) -> Objective:
    """Objective f_3 (hours without power) for a scenario with power cuts in the given segments."""
    terms = [["Sum", f"z_s{k}"] for k in segments]
    func = ["Multiply", 0, "y"] if not terms else terms[0] if len(terms) == 1 else ["Add", *terms]
    return Objective(name="Hours without power", symbol="f_3", unit="h", func=func, **LIN)


# ---------------------------------------------------------------------------------------------
# 5. Beliefs: from the Excel form to probabilities
# ---------------------------------------------------------------------------------------------
def read_beliefs(path: str | Path) -> dict:
    """Read the decision maker's answers from the Excel belief form (named cells).

    Returns {"name", "cold", "normal", "warm", "july", "august", "confidence"}.
    Stops with a clear message if an answer is missing or not between 0 and 10.
    """
    wb = load_workbook(path)

    def cell(name):
        sheet, ref = next(iter(wb.defined_names[name].destinations))
        return wb[sheet][ref.replace("$", "")].value

    answers = {
        "name": cell("dm_name") or Path(path).stem,
        "cold": cell("summer_cold"), "normal": cell("summer_normal"), "warm": cell("summer_warm"),
        "july": cell("outage_july"), "august": cell("outage_august"), "confidence": cell("confidence"),
    }
    for key in ("cold", "normal", "warm", "july", "august"):
        value = answers[key]
        if not isinstance(value, (int, float)):
            raise ValueError(f"{path}: the answer '{key}' is missing or is not a number.")
        if not 0 <= value <= 10:
            raise ValueError(f"{path}: the answer '{key}' = {value} is not between 0 and 10.")
    if answers["cold"] + answers["normal"] + answers["warm"] == 0:
        raise ValueError(f"{path}: the three summer answers are all 0.")
    return answers


def answers_to_probabilities(answers: dict) -> dict[str, float]:
    """Turn the 'out of 10' answers into the probability of every node of the scenario tree.

    P(cold) = cold / (cold + normal + warm), P(cut in July) = july / 10, P(cut in August) = august / 10,
    and a scenario's probability is the product of its three parts (assumed independent).
    """
    total = answers["cold"] + answers["normal"] + answers["warm"]
    p_summer = {"C": answers["cold"] / total, "N": answers["normal"] / total, "W": answers["warm"] / total}
    p_july = {"1": answers["july"] / 10, "0": 1 - answers["july"] / 10}
    p_august = {"1": answers["august"] / 10, "0": 1 - answers["august"] / 10}

    probabilities = {}
    for node in JULY_NODES:  # e.g. "C1"
        s, j = node
        probabilities[node] = p_summer[s] * p_july[j]
        for a in "10":  # e.g. "C10"
            probabilities[node + a] = p_summer[s] * p_july[j] * p_august[a]
    return probabilities


# ---------------------------------------------------------------------------------------------
# 6. The scenario model
# ---------------------------------------------------------------------------------------------
def extended_cabin_scenario_model(
    probabilities: dict[str, float] | None = None,
    base_problem: Problem | None = None,
    segment_hours: int = SEGMENT_HOURS,
    first_hour: int = FIRST_HOUR,
    outage_hours: int = OUTAGE_HOURS,
) -> ScenarioModel:
    """The 12-scenario extended summer cabin.

    Args:
        probabilities: from answers_to_probabilities(); None gives every scenario the same probability.
        base_problem: the base problem; None uses extended_cabin_base_problem().
        segment_hours, first_hour, outage_hours: leave as they are for the real summer
            (they are only changed to make small test copies).
    """
    base = extended_cabin_base_problem() if base_problem is None else base_problem
    load_pool, load_position = summer_load_pool(segment_hours, first_hour)
    cut_vars, var_position, cut_cons, con_position = power_cut_pool(outage_hours)
    cut_cases = [(), (2,), (3,), (2, 3)]
    objective_pool = [hours_without_power(segs) for segs in cut_cases]

    scenarios = {}
    for name in SCENARIOS:
        s, j, a = name
        constants = {} if s == "N" else {"l_s2": load_position[(2, s)], "l_s3": load_position[(3, s)]}
        cut_segments = tuple(k for k, flag in ((2, j), (3, a)) if flag == "1")
        variables, constraints = {}, {}
        for k in cut_segments:
            variables |= {sym: var_position[sym] for sym in (f"unmet_s{k}", f"z_s{k}")}
            constraints |= {
                sym: con_position[sym]
                for sym in (f"outage_trade_s{k}", f"energy_bal_out_s{k}", f"energy_bal_s{k}", f"bigm_s{k}")
            }
        scenarios[name] = Scenario(
            constants=constants, variables=variables, constraints=constraints,
            objectives={"f_3": cut_cases.index(cut_segments)},
        )

    # What is decided before we learn what happens: investment + June now; July once we know the
    # kind of summer and whether July has a cut; August at the end.
    def schedule(k):
        return [f"c_s{k}", f"d_s{k}", f"soc_s{k}", f"buy_s{k}", f"sell_s{k}"]

    anticipation = {"ROOT": ["y", "E", "n", *schedule(1)]}
    for node in JULY_NODES:
        anticipation[node] = schedule(2) + (["unmet_s2", "z_s2"] if node[1] == "1" else [])

    tree = {"ROOT": JULY_NODES, **{node: [node + "1", node + "0"] for node in JULY_NODES}}
    extra = {} if probabilities is None else {"scenario_probabilities": probabilities}
    return ScenarioModel(
        scenario_tree=tree, base_problem=base, constants=tuple(load_pool), variables=tuple(cut_vars),
        constraints=tuple(cut_cons), objectives=tuple(objective_pool), scenarios=scenarios,
        anticipation_stop=anticipation, **extra,
    )


def extended_cabin_from_excel(path: str | Path, **kwargs) -> tuple[ScenarioModel, dict]:
    """Read one Excel belief form and build the scenario model with its probabilities.

    Returns (scenario_model, answers).
    """
    answers = read_beliefs(path)
    return extended_cabin_scenario_model(answers_to_probabilities(answers), **kwargs), answers
