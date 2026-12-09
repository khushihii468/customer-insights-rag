"""Rebuild both stores together from the same source."""
import argparse
from config import RAW_CSV, CLEAN_CSV
from preprocess_data import preprocess
from import_to_sqlite import import_data
from embed_and_index import index_data

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--input', default=str(RAW_CSV))
    p.add_argument('--sql-only', action='store_true', help='Skip vector indexing; exact SQL queries only.')
    a = p.parse_args()
    preprocess(a.input, CLEAN_CSV)
    import_data()
    if not a.sql_only:
        index_data(rebuild=True)
