import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD, RESULTS, FIGURES, MODELS = (ROOT / d for d in ("build", "results", "figures", "models"))
MIMIC = Path(os.environ.get("MIMIC_DIR", ROOT / "physionet.org/files/mimiciv/3.1"))
TSICU = "Trauma SICU (TSICU)"

P = json.loads((RESULTS / "params.json").read_text())
W = P["w_h"]
SHIFT_NAME = ("day", "eve", "night")
SHIFT_W = (sum(W[7:15]), sum(W[15:23]), sum(W[23:]) + sum(W[:7]))
BLOCKS_PER_DAY = 3

# INR per 8-hour block, anchored to a published government ICU cost per patient-day
COST = dict(nurse=340, doctor=800, bed_open=150, bed_used=120, vent=100, line=60, lab=10)

KAPPA_STAFF = 4.0    # health lost per block per unit staffing shortfall (derived lower bound)
KAPPA_QUEUE = 6.0    # health lost per block waiting for a bed (derived)
KAPPA_VENT = 0.5     # health lost per block without a needed ventilator (assumed)
HALF_LIFE = 3.0      # days for accumulated harm to halve (assumed)
THETA_DEATH = 10.0   # death threshold on simulated health (calibrated)
D_READM = 20.0       # harm at discharge that adds one baseline readmission rate (assumed)
DTOL = 2.0           # a held patient leaves once harm decays to this
MAX_HOLD = 9         # or after this many blocks
OT_MULT = 2.0        # overtime pay multiplier (Factories Act 1948, s.59)
OT_EFF = 0.8         # effectiveness of an overtime nurse (assumed)
REPLAY_READMITS = True
