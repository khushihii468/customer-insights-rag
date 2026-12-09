"""Read-only, parameterized structured queries and dataset-aware entity matching."""
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from config import SQL_DB

FILTER_FIELDS = ('account_name','location','sector','division','territory','sales_owner','created_by','associate','completion_status','visit_outcome','visit_id')
GROUP_FIELDS = ('sector','division','territory','location','account_name','sales_owner','completion_status','visit_outcome')
DISPLAY_FIELDS = ('visit_id','visit_date','account_name','location','sector','completion_status','visit_outcome','executive_summary')


class SQLHandler:
    def __init__(self, database=SQL_DB):
        self.database = Path(database).resolve()
        if not self.database.is_file():
            raise FileNotFoundError('SQLite database missing. Run python build.py first.')
        self.catalog = self.load_catalog()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.database.as_uri()+'?mode=ro', uri=True)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def load_catalog(self):
        with self.connect() as conn:
            return {field:[r[0] for r in conn.execute(f"SELECT DISTINCT {field} FROM customer_visits WHERE {field} <> ''")]
                    for field in FILTER_FIELDS if field != 'visit_id'}

    def extract_filters(self, query):
        q = query.casefold()
        filters = {}
        # Known database values are more reliable for domain-specific names than general NER.
        for field, values in self.catalog.items():
            matches = [v for v in values if re.search(r'(?<!\w)'+re.escape(v.casefold())+r'(?!\w)',q)]
            # Prefer specific longer matches over substrings of longer matched values.
            matches = [v for v in matches if not any(v.casefold() in other.casefold() and v!=other for other in matches)]
            if matches:
                filters[field] = sorted(set(matches))
        visit = re.search(r'\bvisit(?:\s+id)?\s+#?(\d+)\b', q)
        if visit:
            filters['visit_id'] = [visit[1]]
        if re.search(r'\b(?:incomplete|pending|not completed)\b',q):
            filters['completion_status'] = ['Incomplete']
        elif re.search(r'\bcompleted\b',q):
            filters['completion_status'] = ['Completed']
        # Same location/territory text in a query: avoid accidental AND over both fields.
        if 'location' in filters and 'territory' in filters:
            if {s.casefold() for s in filters['location']} == {s.casefold() for s in filters['territory']}:
                if re.search(r'\bterritor(?:y|ies)\b', q):
                    filters.pop('location')
                else:
                    filters.pop('territory')
        # Avoid duplicate employee matches when created_by and sales_owner contain the same person.
        if 'sales_owner' in filters and 'created_by' in filters:
            if {s.casefold() for s in filters['sales_owner']} == {s.casefold() for s in filters['created_by']}:
                if re.search(r'\bcreated\s+by\b',q):
                    filters.pop('sales_owner')
                else:
                    filters.pop('created_by')
        return filters

    def where(self, filters=None, date_range=None):
        parts, params = [], []
        for field, values in (filters or {}).items():
            if field not in FILTER_FIELDS or not values:
                raise ValueError('Invalid filter field or empty filter values.')
            placeholders = ','.join('?' for _ in values)
            parts.append(f'{field} COLLATE NOCASE IN ({placeholders})')
            params.extend(values)
        if date_range:
            parts += ['visit_date >= ?', 'visit_date < ?']
            params += list(date_range)
        return (' WHERE '+' AND '.join(parts) if parts else ''), params

    def count(self, filters=None, date_range=None, distinct_accounts=False):
        where, params = self.where(filters,date_range)
        target = "DISTINCT NULLIF(account_name, '')" if distinct_accounts else '*'
        with self.connect() as conn:
            return conn.execute(f'SELECT COUNT({target}) FROM customer_visits'+where,params).fetchone()[0]

    def list_visits(self, filters=None, date_range=None, limit=20):
        where, params = self.where(filters,date_range)
        with self.connect() as conn:
            return [dict(r) for r in conn.execute('SELECT '+','.join(DISPLAY_FIELDS)+' FROM customer_visits'+where+' ORDER BY visit_date DESC, visit_id LIMIT ?',params+[limit])]

    def group_counts(self, field, filters=None, date_range=None):
        if field not in GROUP_FIELDS and field != 'month':
            raise ValueError('Unsupported grouping field.')
        expr = "substr(visit_date,1,7)" if field == 'month' else field
        where, params = self.where(filters,date_range)
        with self.connect() as conn:
            return [(r['label'],r['total']) for r in conn.execute(f'SELECT {expr} AS label, COUNT(*) AS total FROM customer_visits'+where+' GROUP BY label ORDER BY total DESC, label',params)]

    def eligible_ids(self, filters=None, date_range=None):
        where, params = self.where(filters,date_range)
        with self.connect() as conn:
            return [r[0] for r in conn.execute('SELECT visit_id FROM customer_visits'+where,params)]
