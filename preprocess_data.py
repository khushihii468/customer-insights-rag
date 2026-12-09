"""Reconstructed from recovered July 2025 preprocessing script.
Keep optional empty fields; discard only unusable IDs and normalize dates.
"""
import argparse
import re
import unicodedata
import pandas as pd
from config import RAW_CSV, CLEAN_CSV

COLUMNS = ['visit_id','account_name','visit_date','created_by','modified_by',
           'sales_owner','accompanied_by','associate','location','sector',
           'division','territory','visit_outcome','executive_summary','title',
           'completion_status','creation_date','modification_date']
DROP_COLUMNS = ['is_mobile','trigger_email_invite','is_exported']


def fix_encoding(value):
    if not isinstance(value, str):
        return value
    value = value.replace('\x00', '')
    for old, new in [('Ã‚Â',''),('Ã¢Â€Â™',"'"),('Ã¢Â€Â','"')]:
        value = value.replace(old, new)
    if any(marker in value for marker in ('Ã', 'Â', 'â€')):
        for encoding in ('cp1252', 'latin1'):
            try:
                value = value.encode(encoding).decode('utf-8')
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    return unicodedata.normalize('NFKC', value).strip()


def normalize_name(value):
    return ' '.join(re.sub(r'\d+', '', str(value)).replace('.', ' ').split()).title()


def clean_executive_summary(value):
    text = str(value).strip()
    if len(text) < 10 or re.search(r'\b(?:test|dummy|lorem ipsum)\b', text, re.I):
        return ''
    if text.lower() in ('kjksjdklskdlakjdlds','dsaddsghjgsdhjdfds','jsdjhasgdds'):
        return ''
    return text


def preprocess(source=RAW_CSV, output=CLEAN_CSV):
    try:
        df = pd.read_csv(source, encoding='utf-8', dtype=str, keep_default_na=False)
    except UnicodeDecodeError:
        df = pd.read_csv(source, encoding='cp1252', dtype=str, keep_default_na=False)
    df.columns = df.columns.str.strip().str.lower()
    required = {'visit_id','account_name','visit_date','executive_summary'}
    missing = required - set(df.columns)
    if missing:
        raise ValueError('Missing required columns: ' + ', '.join(sorted(missing)))
    initial = len(df)
    df = df.drop(columns=DROP_COLUMNS, errors='ignore').copy()
    for column in COLUMNS:
        if column not in df:
            df[column] = ''
        df[column] = df[column].fillna('').map(fix_encoding)
    df = df[df['visit_id'].str.strip().ne('')].copy()
    # Preserve IDs as text (including any leading zeros).
    df = df.drop_duplicates('visit_id', keep='last')
    for col in ['created_by','modified_by','sales_owner']:
        df[col] = df[col].map(normalize_name)
    df['division'] = df['division'].str.replace(r'[\[\]()]', '', regex=True).str.strip()
    df['executive_summary'] = df['executive_summary'].map(clean_executive_summary)
    status_map = {'1':'Completed','1.0':'Completed','0':'Incomplete','0.0':'Incomplete',
                  'true':'Completed','false':'Incomplete','completed':'Completed',
                  'incomplete':'Incomplete','pending':'Incomplete'}
    df['completion_status'] = df['completion_status'].map(lambda s: status_map.get(s.lower(), s))
    for col in ['visit_date','creation_date','modification_date']:
        # Preserve the local wall-clock date in ISO format; invalid dates become empty.
        def format_date(v):
            if not v:
                return ''
            try:
                dt = pd.to_datetime(v, errors='raise')
                return dt.strftime('%Y-%m-%d %H:%M:%S')
            except (ValueError, TypeError, OverflowError):
                return ''
        df[col] = df[col].map(format_date)
    df.to_csv(output, index=False)
    print(f'Cleaned {initial} rows -> {len(df)} unique visits: {output}')
    return df

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', default=str(RAW_CSV))
    parser.add_argument('--output', default=str(CLEAN_CSV))
    args = parser.parse_args()
    preprocess(args.input, args.output)
