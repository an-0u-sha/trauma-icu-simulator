# Trauma ICU Simulator

A data-driven simulator of a trauma intensive care unit, built on 10,474 real Trauma SICU stays from MIMIC-IV v3.1, and used to ask how a unit should be resourced and whether reinforcement learning can run it better than simple rules.

**[Open the live simulator](https://an-0u-sha.github.io/trauma-icu-simulator/)** (runs in the browser on a synthetic cohort, nothing to install)

> **Disclaimer.** The live page runs the thesis's Python simulator on artificially generated patients, not real patients or MIMIC-IV records. A few cohort-level averages from MIMIC-IV shape them ([details](#the-synthetic-patients)). Its numbers are not thesis results and not clinical advice.

![The simulator's web interface](docs/simulator.png)

B.Tech Project, Department of Mechanical Engineering, IIT Bombay. Anousha Puvvala, supervised by Prof. Vibhor Pandhare.

## What it does

Every 8 hours the unit receives arrivals, admits from the queue, assigns beds, ventilators and staff, and then each patient dies, is discharged or stays. Patients **replay their recorded trajectory**; shortages add an accumulating *harm deficit* that pushes that trajectory down. With no shortage, the simulator returns exactly what happened in the data.

![Model overview](docs/model_overview.jpg)

## Results

All numbers below come from the real cohort.

### Validation

With unlimited capacity the engine reproduces the cohort (10 seeds):

| Quantity | Simulated | Measured |
|---|---|---|
| In-ICU mortality | 7.44% (95% CI 7.01 to 7.88) | 7.40% |
| Mean length of stay (8-hour blocks) | 3.79 d | 3.80 d |
| Readmission | 6.93% | 6.70% |
| Excess readmissions | 0 | 0 |

This is reproduction of the source cohort, not external validation.

### Beds matter more than nurses

Across 72 configurations the lowest mortality is 7.17% (28 beds, 12 nurses, Rs 47,173 per day). 24 beds and 10 nurses reach 7.92% for Rs 43,781. Beds still dominate when the staffing-harm constant is varied from 0.5 to 8.0.

<img src="figures/frontier.png" width="640" alt="Cost against mortality">

### Admission order changes mortality

| Who is admitted first | Total mortality |
|---|---|
| Most savable | 14.3% |
| Longest wait | 17.0% |
| Sickest | 24.6% |

<img src="figures/triage.png" width="760" alt="Mortality by admission order">

### The RL agent did not beat adaptive rules

A PPO agent was compared with five hand-written rules and **P0**, the best fixed roster for each scenario (chosen on one set of seeds, scored on another). Twelve scenarios, 20 seeds. Values are the percentage gap to P0, averaged over scenarios; negative is better.

| Objective | P1 ratio | P2 queue | P3 both | P4 health | P5 trend | PPO |
|---|---|---|---|---|---|---|
| A: deaths + cost | +5.8 | **−3.1** | −2.7 | −2.4 | −1.8 | +1.8 |
| B: queue deaths ×3 + cost | +11.8 | −2.7 | −3.0 | **−4.0** | −3.4 | +3.5 |
| C: deaths | +9.6 | −0.6 | −1.4 | −2.6 | **−3.0** | +2.3 |
| D: queue deaths ×3 | +18.1 | +1.4 | −0.4 | **−2.1** | **−2.1** | +7.1 |

Training one agent per scenario did not close the gap. P4 was written after inspecting which signals the agent reacted to, and it wins objective B.

<img src="figures/mean_vs_worst.png" width="760" alt="Mean against worst-case gap">

More plots are in [`figures/`](figures), including [sensitivity](figures/sensitivity.png), [per-scenario scores](figures/policy_scores.png) and [robustness to the harm half-life](figures/robustness_half_life.png). Cohort distributions are in [`figures/cohort/`](figures/cohort).

## Using the simulator

### In the browser

Open the [live page](https://an-0u-sha.github.io/trauma-icu-simulator/). Press **Run**, or **Step 8 h** / **+30 days**, and change any setting while it runs.

| Control | Meaning |
|---|---|
| Admits / day | Mean arrival rate |
| Beds, Nurses, Doctors, Vents, Art. lines | Capacity of the unit |
| Establishment | Funded nurses; any above this are paid overtime |
| Discharge θ | A patient finishing their record leaves only if health is at least θ, or has recovered from the added harm, or has been held 9 blocks |
| Triage | Longest wait, most savable or sickest first |
| Harm constants | The assumed and derived coefficients, adjustable |

Try lowering beds from 16 to 10 and watch deaths move from the beds to the queue.

### On your machine

Requires Python 3.10 or later.

```bash
git clone https://github.com/an-0u-sha/trauma-icu-simulator.git
cd trauma-icu-simulator
python serve.py --synthetic          # then open http://127.0.0.1:8000
```

The web page and the server need only the standard library. Everything else needs:

```bash
pip install -r requirements.txt
pytest
```

### From Python

```python
from icu.engine import Sim, run, total_mortality
from icu.synthetic import synthetic_pool

patients = synthetic_pool()

metrics = run(patients, beds=12, nurses=10, triage="util", seed=1)
print(total_mortality(metrics))

sim = Sim(patients, beds=16)
for _ in range(90):                  # 30 days; settings can change between steps
    sim.theta = 40 if len(sim.queue) >= 2 else 65
    sim.step()
```

For reinforcement learning, `icu.env.ICUEnv(patients)` is a Gymnasium environment whose action is (nurses, doctors, discharge threshold).

### Experiments

Add `--synthetic` to run any of these without MIMIC-IV (outputs go to `results/synthetic/`). Without the flag they use the real cohort and **overwrite** the committed result files.

| Command | Does |
|---|---|
| `python -m experiments.validate` | Reproduction check |
| `python -m experiments.sweep` | One-parameter-at-a-time sensitivity |
| `python -m experiments.frontier` | Beds × nurses grid |
| `python -m experiments.kappa` | Beds against nurses across the staffing-harm constant |
| `python -m experiments.train` | Train three PPO agents into `models/` |
| `python -m experiments.evaluate` | Compare all policies (add `stress` or `half_life=7`) |
| `python -m experiments.oracle` | One agent per scenario |
| `python -m experiments.compare` | Print the gap-to-P0 table |
| `python -m experiments.figures` | Redraw the figures from `results/` |

### The synthetic patients

`icu/synthetic.py` generates 2,500 artificial stays from random numbers, so the code can run without credentialed data. No real record is read or copied.

| Feature | How it is generated |
|---|---|
| Arrivals | Poisson, 3.9 per day by default, split across shifts using the measured hourly arrival weights; each arrival is drawn at random from the artificial pool for that shift |
| Length of stay | Log-normal with a median of 1.9 days, capped at 90 |
| Deaths | The measured ICU mortality (7.43%) of the pool is marked to die |
| Health score | Invented curves with noise: survivors improve, those who die decline |
| Charting and orders | Random, centred on the measured averages |
| Labs, ventilator and arterial line use | Random, with hand-set probabilities |
| Readmission | The measured rate (6.69%) of survivors is linked to another artificial stay |

The values taken from MIMIC-IV are the aggregates in `results/params.json` and the hand-set constants chosen to resemble the cohort. The artificial patients do not reproduce its joint distributions, so outputs on them are not results.

## Reproducing with MIMIC-IV

MIMIC-IV requires [credentialed access on PhysioNet](https://physionet.org/content/mimiciv/3.1/). Place the files under `physionet.org/files/mimiciv/3.1/` or set `MIMIC_DIR`:

```
hosp/  admissions  transfers  poe  labevents      (.csv.gz)
icu/   icustays  chartevents  procedureevents     (.csv.gz)
```

```bash
python -m pipeline                   # builds build/*.parquet and results/params.json
python -m experiments.validate
python serve.py                      # the web interface on the real cohort
```

`python -m pipeline.health_check` and `python -m pipeline.figures` reproduce the health-score comparison and the cohort plots.

## Model constants

| Constant | Value | Status |
|---|---|---|
| Queue harm per block | 6.0 | Derived |
| Staffing harm per unit shortfall | 4.0 | Derived (lower bound) |
| Death threshold on health | 10 | Calibrated |
| Overtime pay multiplier | 2.0 | Cited (Factories Act 1948) |
| Overtime effectiveness | 0.8 | Assumed |
| Harm half-life | 3 days | Assumed; the most influential of these |
| Ventilator harm per block | 0.5 | Assumed |
| Readmission harm scale | 20 | Assumed |
| Cost line items | | Anchored to a published cost per patient-day |

All are set in [`icu/config.py`](icu/config.py).

## Repository layout

```
index.html      web interface (GitHub Pages runs the Python engine through Pyodide)
serve.py        the same interface served locally
icu/            engine, patient loading, synthetic cohort, RL environment, policies
pipeline/       MIMIC-IV extraction and the health score
experiments/    validation, sweeps, training, evaluation, figures
results/        aggregate results and measured parameters
figures/        plots
tests/          checks that run on the synthetic cohort
```

## Limitations

- The health score uses three of six SOFA organ systems (platelets, bilirubin, creatinine) and no GCS.
- The harm half-life is the least justified constant and has a large effect.
- Shortage can only worsen a recorded trajectory, never improve it.
- Validation reproduces the source cohort; there is no external dataset.
- Funded nursing establishment is held flat at 10 in the policy comparison.

## Data

No patient-level data is included. `results/` and `figures/` hold aggregate statistics and simulation outputs only, and the live page generates its own synthetic patients. Do not commit anything from `build/`, and do not expose `serve.py` to a network when it is running on the real cohort.

Data source: Johnson et al., [MIMIC-IV v3.1](https://physionet.org/content/mimiciv/3.1/), PhysioNet.
