"""Select every stay whose first care unit is the Trauma SICU."""
from icu.config import BUILD, MIMIC, TSICU
from icu.data import connect

def main():
    con = connect()
    con.execute(f"""
COPY (
  SELECT subject_id, hadm_id, stay_id,
         first_careunit, last_careunit,
         intime, outtime, los,
         CASE WHEN hour(intime) BETWEEN  7 AND 14 THEN 'day'
              WHEN hour(intime) BETWEEN 15 AND 22 THEN 'eve'
              ELSE 'night' END AS shift
  FROM read_csv_auto('{MIMIC}/icu/icustays.csv.gz')
  WHERE first_careunit = '{TSICU}'
) TO '{BUILD}/cohort_stays.parquet' (FORMAT parquet)
""")


if __name__ == "__main__":
    main()
