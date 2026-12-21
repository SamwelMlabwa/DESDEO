# Summer cabin: from the decision maker's beliefs to a solution (weather + power cuts)

| File | What it is |
|---|---|
| `cabin_beliefs_weather_outage.ipynb` | the notebook: Excel answers -> probabilities -> 12-scenario model -> CUMULUS (Gurobi) -> how beliefs change the solution |
| `beliefs_template.xlsx` | the empty form for a decision maker (4 questions, "out of 10") |
| `beliefs_DM_A.xlsx`, `beliefs_DM_B.xlsx`, `beliefs_DM_C.xlsx` | three filled-in examples (imaginary decision makers) |
| `mini_version.py` | only for quick tests: a one-day copy of the cabin (`MODEL = "mini"` in the notebook) |
| `test_mini_with_outputs.ipynb` | the same notebook run on the one-day copy, so you can see what every output looks like (numbers are for one day only) |

## How to run

Open `cabin_beliefs_weather_outage.ipynb` in VS Code from this folder (the Excel files must be next to it), choose
your DESDEO environment and press **Run All**. It uses the full summer and Gurobi. It solves the model several times
(once per belief set, with a payoff table each time), so it may take a while.

## How to add a new decision maker

1. Copy `beliefs_template.xlsx`, for example to `beliefs_DM_D.xlsx`, and fill in the yellow cells.
2. In part 7 of the notebook, add it to `FILES`: `FILES = {"A": ..., "D": "beliefs_DM_D.xlsx"}`.
3. Run All. Parts 8 and 12 then include the new decision maker.
