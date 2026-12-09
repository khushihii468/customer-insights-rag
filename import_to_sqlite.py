"""Rebuild the structured database from the cleaned CSV."""
import argparse
import sqlite3
import pandas as pd
from config import CLEAN_CSV, SQL_DB
from preprocess_data import COLUMNS


def import_data(source=CLEAN_CSV, database=SQL_DB):
    df = pd.read_csv(source, dtype=str, keep_default_na=False)
    # Only the supported schema is exposed to the chatbot.
    df = df.reindex(columns=COLUMNS, fill_value='')
    with sqlite3.connect(database) as conn:
        df.to_sql('customer_visits', conn, if_exists='replace', index=False)
        for field in ['visit_id','visit_date','account_name','sector','division','territory','completion_status','sales_owner']:
            conn.execute(f'CREATE INDEX IF NOT EXISTS idx_{field} ON customer_visits ({field})')
        count = conn.execute('SELECT COUNT(*) FROM customer_visits').fetchone()[0]
    print(f'Imported {count} visits into {database}')
    return count

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--input', default=str(CLEAN_CSV))
    p.add_argument('--database', default=str(SQL_DB))
    a = p.parse_args()
    import_data(a.input, a.database)
