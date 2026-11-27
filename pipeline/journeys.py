"""Attach readmission links and death flags."""
from icu.config import BUILD, MIMIC, TSICU
from icu.data import connect

def main():
    con = connect()
    con.execute(f"""
COPY (
  WITH all_icu AS (
    SELECT i.hadm_id, i.stay_id, i.first_careunit, i.intime
    FROM read_csv_auto('{MIMIC}/icu/icustays.csv.gz') i
    SEMI JOIN '{BUILD}/cohort.parquet' c ON i.hadm_id = c.hadm_id
  ),
  pairs AS (
    SELECT c.stay_id,
           a.stay_id        AS next_stay_id,
           a.first_careunit AS next_careunit,
           a.intime         AS next_intime,
           row_number() OVER (PARTITION BY c.stay_id ORDER BY a.intime) AS rn
    FROM '{BUILD}/cohort.parquet' c
    JOIN all_icu a
      ON  a.hadm_id  = c.hadm_id
      AND a.stay_id <> c.stay_id
      AND a.intime  >= c.tsicu_end
  ),
  nxt AS (SELECT * FROM pairs WHERE rn = 1)
  SELECT c.*,
         n.next_stay_id, n.next_careunit,
         date_diff('second', c.tsicu_end, n.next_intime)/28800.0 AS gap_blocks,
         n.next_stay_id IS NOT NULL                     AS is_readmission,
         coalesce(n.next_careunit = '{TSICU}', false)   AS readmit_tsicu,
         adm.hospital_expire_flag = 1                   AS died_hosp,
         adm.discharge_location,
         coalesce(adm.deathtime >= c.intime
                  AND adm.deathtime <  c.tsicu_end, false) AS died_icu
  FROM '{BUILD}/cohort.parquet' c
  LEFT JOIN nxt n USING (stay_id)
  LEFT JOIN read_csv_auto('{MIMIC}/hosp/admissions.csv.gz') adm USING (hadm_id)
) TO '{BUILD}/cohort_final.parquet' (FORMAT parquet)
""")


if __name__ == "__main__":
    main()
