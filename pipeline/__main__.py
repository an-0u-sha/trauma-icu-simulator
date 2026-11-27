"""Build everything the simulator needs from MIMIC-IV: python -m pipeline"""
from icu.config import BUILD
from pipeline import blocks, cohort, events, health, journeys, labs, truncate

BUILD.mkdir(exist_ok=True)
for stage in (cohort, truncate, journeys, events, blocks, labs, health):
    stage.main()
