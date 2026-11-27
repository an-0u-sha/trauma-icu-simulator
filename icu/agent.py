"""PPO training and loading."""
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv

from icu.env import ICUEnv

N_AGENTS = 3


def train(patients, seed=0, **env_kwargs):
    """400k steps with an entropy bonus to explore, then 600k without it to converge."""
    envs = DummyVecEnv([lambda i=i: ICUEnv(patients, seed=1000 * seed + i, **env_kwargs)
                        for i in range(8)])
    model = PPO("MlpPolicy", envs, verbose=0, n_steps=1024, batch_size=512,
                learning_rate=3e-4, gamma=0.995, ent_coef=0.01, seed=seed, n_epochs=10,
                policy_kwargs=dict(log_std_init=-1.0))
    model.learn(total_timesteps=400_000)
    model.ent_coef, model.learning_rate = 0.0, 1e-4
    model._setup_lr_schedule()
    model.learn(total_timesteps=600_000, reset_num_timesteps=False)
    return model


def as_policy(model):
    return lambda obs: model.predict(obs, deterministic=True)[0]


def load(models_dir):
    """The saved generalist agents, as {tag: policy}."""
    paths = {f"W3s{i}": models_dir / f"ppo_icu_W3s{i}.zip" for i in range(N_AGENTS)}
    return {tag: as_policy(PPO.load(path)) for tag, path in paths.items() if path.exists()}
