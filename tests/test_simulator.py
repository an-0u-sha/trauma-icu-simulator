import pytest

from icu.engine import run
from icu.session import Session
from icu.synthetic import synthetic_pool

UNLIMITED = 10**6


@pytest.fixture(scope="module")
def patients():
    return synthetic_pool()


def test_same_seed_same_result(patients):
    assert run(patients, seed=3) == run(patients, seed=3)


def test_no_shortage_causes_no_harm(patients):
    M = run(patients, beds=UNLIMITED, nurses=UNLIMITED, doctors=UNLIMITED,
            vents=UNLIMITED, monitors=UNLIMITED)
    assert M["q_deaths"] == M["readm_x"] == M["held"] == 0 and M["deficit"] == 0


def test_fewer_beds_cost_lives(patients):
    deaths = lambda beds: sum(run(patients, beds=beds)[k] for k in ("deaths", "q_deaths"))
    assert deaths(8) > deaths(24)


def test_web_session(patients):
    session = Session(patients, synthetic=True)
    session.handle("set", {"cfg": {"beds": "8", "triage": "sev"}})
    state = session.handle("step", {"n": 90})
    assert state["t"] == 90 and state["cfg"]["beds"] == 8


def test_environment_matches_simulator(patients):
    pytest.importorskip("gymnasium")
    from icu import env, policies
    gym_env = env.ICUEnv(patients, randomise=False)
    gym_env.reset(seed=0)
    gym_env.sim = env.make_sim(patients, 16, 3.9, 12, 3, seed=0)
    direct = env.make_sim(patients, 16, 3.9, 12, 3, seed=0)
    action = policies.fixed(12, 3)(None)
    for _ in range(env.EP_BLOCKS):
        gym_env.step(action)
        direct.nurses, direct.doctors, direct.theta = policies.decode(action)
        direct.step()
    assert gym_env.sim.M == direct.M
