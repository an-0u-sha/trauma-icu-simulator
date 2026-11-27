"""AUC for in-ICU death of the z-score index against SOFA: python -m pipeline.health_check"""
from icu.config import BUILD
from icu.data import connect

WINDOWS = {"at admission": "h.k = 0", "first 4 days": "h.k < 12", "whole stay": "true"}

if __name__ == "__main__":
    con = connect()
    for score in ("H_z", "H_sofa"):
        for window, condition in WINDOWS.items():
            auc, gap = con.execute(f"""
              WITH x AS (SELECT c.died_icu AS died, h.{score} AS H
                         FROM '{BUILD}/health.parquet' h
                         JOIN '{BUILD}/cohort_final.parquet' c USING (stay_id)
                         WHERE {condition})
              SELECT (SELECT avg(CASE WHEN s.H > d.H THEN 1.0 WHEN s.H = d.H THEN 0.5 ELSE 0 END)
                      FROM x s, x d WHERE NOT s.died AND d.died),
                     avg(H) FILTER (WHERE NOT died) - avg(H) FILTER (WHERE died)
              FROM x""").fetchone()
            print(f"{score:7} {window:13} AUC {auc:.3f}   survivor-death gap {gap:+.1f}")
