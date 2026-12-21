"""ONLY FOR QUICK TESTS: a one-day copy of the summer cabin (22 August, 06:00-24:00, three blocks of 6 hours).

It is written exactly like DESDEO's summer_cabin_battery_problem_split (same symbols), only much shorter,
so the notebook can be tested in seconds and with the free Gurobi licence.
"""
from desdeo.problem import (
    Constraint,
    ConstraintTypeEnum,
    Objective,
    Problem,
    TensorConstant,
    TensorVariable,
    Variable,
    VariableTypeEnum,
)
from desdeo.problem.scenario import Scenario, ScenarioModel
from desdeo.problem.testproblems.summer_cabin_electricity import (
    generate_solar_profile,
    generate_summer_cabin_electricity_data,
)

DAY = 82  # 22 August: sunny, with a big price difference between night and evening


def one_day_data(day: int = DAY):
    """Prices (EUR/kWh), load (kWh) and solar output per panel (kWh) for one day (24 hours)."""
    df = generate_summer_cabin_electricity_data()
    solar = generate_solar_profile()
    s = slice(24 * day, 24 * day + 24)
    return (df["price_EUR_kWh"].to_numpy()[s].tolist(),
            df["load_kWh"].to_numpy()[s].tolist(),
            solar[s].tolist())


# ---------------------------------------------------------------------------
# 1. The basic problem: one block of 24 hours
# ---------------------------------------------------------------------------
def investment_variables(n_panels_max: int = 50) -> list[Variable]:
    """y (battery yes/no), E (battery size), n (number of panels): decided once."""
    return [
        Variable(name="Battery installed", symbol="y", variable_type=VariableTypeEnum.binary,
                 lowerbound=0, upperbound=1, initial_value=0),
        Variable(name="Battery capacity (kWh)", symbol="E", variable_type=VariableTypeEnum.real,
                 lowerbound=0.0, upperbound=42.0, initial_value=0.0),
        Variable(name="Number of solar panels", symbol="n", variable_type=VariableTypeEnum.integer,
                 lowerbound=0, upperbound=n_panels_max, initial_value=0),
    ]


def hourly_variables(T: int, suffix: str = "") -> list[TensorVariable]:
    """c, d, soc, buy, sell: one value per hour (vectors of length T)."""
    def vec(name, symbol, ub):
        return TensorVariable(name=name, symbol=symbol + suffix, shape=[T], variable_type=VariableTypeEnum.real,
                              lowerbounds=0.0, upperbounds=ub, initial_values=0.0)
    return [
        vec("Charging power (kW)", "c", 10.0),
        vec("Discharging power (kW)", "d", 10.0),
        vec("State of charge (kWh)", "soc", 42.0),
        vec("Grid electricity purchased (kWh)", "buy", None),
        vec("Grid electricity sold (kWh)", "sell", None),
    ]


def capacity_constraints() -> list[Constraint]:
    """E <= 42 y and E >= 14 y, written as  E - 42 y <= 0  and  14 y - E <= 0."""
    return [
        Constraint(name="Capacity zero if not installed", symbol="cap_ub_con",
                   func=["Add", "E", ["Negate", ["Multiply", 42.0, "y"]]],
                   cons_type=ConstraintTypeEnum.LTE, is_linear=True, is_convex=True, is_twice_differentiable=True),
        Constraint(name="Minimum capacity if installed", symbol="cap_lb_con",
                   func=["Add", ["Multiply", 14.0, "y"], ["Negate", "E"]],
                   cons_type=ConstraintTypeEnum.LTE, is_linear=True, is_convex=True, is_twice_differentiable=True),
    ]


def investment_objective() -> Objective:
    return Objective(name="Investment cost", symbol="f_2", unit="EUR",
                     func=["Add", ["Multiply", 2000.0, "y"], ["Multiply", 310.0, "E"], ["Multiply", 200.0, "n"]],
                     maximize=False, is_linear=True, is_convex=True, is_twice_differentiable=True)



LIN = dict(is_linear=True, is_convex=True, is_twice_differentiable=True)


def mini_base_problem(day: int = DAY, first_hour: int = 6, S: int = 6) -> Problem:
    """The split cabin for 3 blocks of S hours, starting at `first_hour` of one day."""
    prices, loads, solar = (v[first_hour:first_hour + 3 * S] for v in one_day_data(day))
    variables, constants, constraints, cost = investment_variables(), [], capacity_constraints(), []
    for k in (1, 2, 3):
        sl = slice((k - 1) * S, k * S)
        variables += hourly_variables(S, suffix=f"_s{k}")
        constants += [TensorConstant(name=f"Price s{k}", symbol=f"p_s{k}", shape=[S], values=prices[sl]),
                      TensorConstant(name=f"Load s{k}", symbol=f"l_s{k}", shape=[S], values=loads[sl]),
                      TensorConstant(name=f"Solar s{k}", symbol=f"sol_s{k}", shape=[S], values=solar[sl])]
        start = 0.0 if k == 1 else ["Negate", ["At", f"soc_s{k-1}", S]]
        constraints += [
            Constraint(name=f"SOC t=1 s{k}", symbol=f"soc_con_s{k}_1",
                       func=["Add", ["At", f"soc_s{k}", 1], start, ["Negate", ["At", f"c_s{k}", 1]], ["At", f"d_s{k}", 1]],
                       cons_type=ConstraintTypeEnum.EQ, **LIN),
            Constraint(name=f"SOC t>1 s{k}", symbol=f"soc_con_s{k}",
                       func=["Add", ["Extract", f"soc_s{k}", ["Tuple", 2, S]],
                             ["Negate", ["Extract", f"soc_s{k}", ["Tuple", 1, S - 1]]],
                             ["Negate", ["Extract", f"c_s{k}", ["Tuple", 2, S]]], ["Extract", f"d_s{k}", ["Tuple", 2, S]]],
                       cons_type=ConstraintTypeEnum.EQ, **LIN),
            Constraint(name=f"SOC cap s{k}", symbol=f"soc_cap_con_s{k}", func=["Subtract", f"soc_s{k}", "E"],
                       cons_type=ConstraintTypeEnum.LTE, **LIN),
            Constraint(name=f"Energy balance s{k}", symbol=f"energy_bal_s{k}",
                       func=["Add", f"buy_s{k}", ["Negate", f"sell_s{k}"], f"d_s{k}", ["Negate", f"c_s{k}"],
                             ["Multiply", "n", f"sol_s{k}"], ["Negate", f"l_s{k}"]],
                       cons_type=ConstraintTypeEnum.EQ, **LIN),
        ]
        cost += [["MatMul", f"p_s{k}", f"buy_s{k}"], ["Multiply", 0.05, ["Sum", f"buy_s{k}"]],
                 ["Negate", ["MatMul", f"p_s{k}", f"sell_s{k}"]]]
    objectives = [Objective(name="Electricity cost", symbol="f_1", unit="EUR", func=["Add", *cost], **LIN),
                  investment_objective()]
    return Problem(name="Mini summer cabin (one day)", description="", variables=variables,
                   constants=constants, objectives=objectives, constraints=constraints)
