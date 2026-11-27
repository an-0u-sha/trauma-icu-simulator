"""End each stay at its last Trauma SICU segment; flag and floor stays under 8 hours."""
from icu.config import BUILD, MIMIC, TSICU
from icu.data import connect

def main():
    con = connect()
    con.execute(f"""
COPY (
  WITH last_seg AS (
    SELECT c.stay_id,
           least(max(coalesce(t.outtime, c.outtime)), c.outtime) AS tsicu_end
    FROM '{BUILD}/cohort_stays.parquet' c
    JOIN read_csv_auto('{MIMIC}/hosp/transfers.csv.gz') t
      ON  t.hadm_id  = c.hadm_id
      AND t.careunit = '{TSICU}'
      AND t.intime   < c.outtime
      AND coalesce(t.outtime, c.outtime) > c.intime
    GROUP BY c.stay_id, c.outtime
  ),
  joined AS (
    SELECT c.*, coalesce(s.tsicu_end, c.outtime) AS tsicu_end
    FROM '{BUILD}/cohort_stays.parquet' c
    LEFT JOIN last_seg s USING (stay_id)
  )
  SELECT *,
         date_diff('second', intime, tsicu_end)/86400.0            AS L_s_raw,
         date_diff('second', intime, tsicu_end)/3600.0 < 8          AS partial_block,
         greatest(date_diff('second', intime, tsicu_end)/86400.0,
                  8.0/24)                                          AS L_s
  FROM joined
) TO '{BUILD}/cohort.parquet' (FORMAT parquet)
""")


if __name__ == "__main__":
    main()
