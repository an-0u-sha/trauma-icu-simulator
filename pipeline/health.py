"""Health score H from the three labs.

H is a one-sided z-score index: distance from the healthy reference (survivors at
admission), counted only in the harmful direction. H_sofa is kept for comparison."""
from icu.config import BUILD
from icu.data import connect

ZMAX = 2.0   # deviation, in standard deviations, at which H reads 0
NCOMP = 3    # SOFA components extracted

def main():
    con = connect()
    mP, sP, mB, sB, mC, sC = con.execute(f"""
  SELECT avg(s.plt), stddev_samp(s.plt),
         avg(ln(s.bili)), stddev_samp(ln(s.bili)),
         avg(ln(s.creat)), stddev_samp(ln(s.creat))
  FROM '{BUILD}/sofa_labs.parquet' s
  JOIN '{BUILD}/cohort_final.parquet' c USING (stay_id)
  WHERE s.k = 0 AND c.died_icu = false
    AND s.plt IS NOT NULL AND s.bili IS NOT NULL AND s.creat IS NOT NULL
""").fetchone()
    con.execute(f"""
COPY (
  WITH z AS (
    SELECT b.stay_id, b.k, b.last_block, b.partial_block,
           s.s_coag + s.s_liver + s.s_renal AS sofa,
           greatest(0.0, ({mP} - s.plt) / {sP})        AS z_plt,
           greatest(0.0, (ln(s.bili)  - {mB}) / {sB})  AS z_bili,
           greatest(0.0, (ln(s.creat) - {mC}) / {sC})  AS z_creat
    FROM '{BUILD}/blocks.parquet' b
    LEFT JOIN '{BUILD}/sofa_labs.parquet' s USING (stay_id, k)
  ),
  agg AS (
    SELECT stay_id, k, last_block, partial_block,
           coalesce(sofa, 0) AS sofa,
           least({ZMAX}, (coalesce(z_plt,0) + coalesce(z_bili,0)
                        + coalesce(z_creat,0)) / 3.0) AS Z
    FROM z
  )
  SELECT stay_id, k, last_block, partial_block, sofa, Z,
         round(100.0 * (1 - sofa / {4*NCOMP}.0), 1) AS H_sofa,
         round(100.0 * (1 - Z / {ZMAX}), 1)         AS H_z,
         round(100.0 * (1 - Z / {ZMAX}), 1) AS H
  FROM agg
) TO '{BUILD}/health.parquet' (FORMAT parquet)
""")


if __name__ == "__main__":
    main()
