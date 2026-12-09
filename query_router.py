"""Route exact queries to SQL and meaning-based questions to RAG."""
import re
from nlp_processor import analyze_query
from sql_handler import SQLHandler, GROUP_FIELDS
from llm_handler import generate_response

SEMANTIC = re.compile(r'\b(?:why|feedback|complaints?|demand|issues?|concerns?|reported|discussed|reasons?|what did|summari[sz]e|summary|insights)\b',re.I)

class Chatbot:
    def __init__(self, sql=None, retriever=None, enrich=True):
        self.sql = sql or SQLHandler()
        self.retriever = retriever
        self.enrich = enrich
        self.previous_query = None
        self.previous_filters = {}
        self.previous_range = None

    def ask(self, query):
        try:
            analysis = analyze_query(query, enrich=self.enrich)
        except ValueError as exc:
            return {'route':'clarification','answer':str(exc),'analysis':{}}
        q = analysis['query']
        intent = analysis['intent']
        filters = self.sql.extract_filters(q)
        date_range = analysis['date_range']
        # Limited session memory: inherit constraints only for explicit follow-ups.
        if self.previous_query and re.match(r'^(?:what about|how about|and\b|same for)',q,re.I):
            filters = {**self.previous_filters, **filters}
            date_range = date_range or self.previous_range
            q = self.previous_query+'; follow-up: '+q
            intent = analyze_query(self.previous_query,enrich=False)['intent']
        else:
            self.previous_query = q
        self.previous_filters, self.previous_range = filters, date_range
        analysis.update({'filters':filters,'date_range':date_range,'effective_query':q,'intent':intent})
        def output(route,answer):
            return {'route':route,'answer':answer,'analysis':analysis}
        # Do not silently ignore unsupported negation or numeric comparisons.
        if re.search(r'\b(?:except|excluding|other than|not in|without)\b',q,re.I) or analysis['quantitative']['comparisons']:
            return output('clarification','This reconstruction does not support those exclusions or numeric predicates. Please specify positive filters or request a grouped count.')
        if re.search(r'\b(?:in|during|from|for|between)\s+(?:q[1-4]|\d{4}-\d{2}-\d{2}|last\s+(?:month|week|year))\b',q,re.I) and not date_range and intent != 'compare':
            return output('clarification','Please provide a supported date or date range.')
        semantic = bool(SEMANTIC.search(q))
        if intent == 'count' and semantic:
            return output('clarification','An exact count of semantic concepts needs an exhaustive classification of records. I can count structured fields or retrieve relevant examples instead.')
        grouping = {'month':'month','sector':'sector','division':'division','territory':'territory','location':'location','account':'account_name','customer':'account_name','sales owner':'sales_owner','status':'completion_status','outcome':'visit_outcome'}
        group = next((field for label,field in grouping.items() if re.search(r'\b(?:by|per|each|across|between)\s+(?:the\s+)?'+label+r's?\b',q,re.I)),None)
        if group and not semantic:
            counts = self.sql.group_counts(group,filters,date_range)
            if re.search(r'\baverage\b',q,re.I):
                if group != 'month' or not date_range:
                    return output('clarification','For an average per month, specify an explicit complete month or year range.')
                from datetime import date
                start,end = map(date.fromisoformat,date_range)
                months = (end.year-start.year)*12+end.month-start.month
                if start.day!=1 or end.day!=1 or months<=0:
                    return output('clarification','Please specify a range of complete calendar months.')
                return output('sql',f'Average visits per month (including zero-visit months): {sum(v for _,v in counts)/months:.2f}')
            return output('sql','Visit counts by '+group+':\n'+'\n'.join(f'{label or "Unknown"}: {count}' for label,count in counts) if counts else 'No matching visits.')
        if intent == 'compare' and not semantic:
            quarters = re.findall(r'\bQ([1-4])(?:\s+(20\d{2}))?\b',q,re.I)
            if len(quarters)==2:
                from datetime import date
                from nlp_processor import shift_month
                totals=[]
                for quarter,year in quarters:
                    year=int(year or quarters[0][1] or quarters[1][1] or date.today().year)
                    start=date(year,(int(quarter)-1)*3+1,1)
                    end=shift_month(year,start.month,3)
                    totals.append((f'Q{quarter} {year}',self.sql.count(filters,(start.isoformat(),end.isoformat()))))
                return output('sql','\n'.join(f'{label}: {n} visits' for label,n in totals)+f'\nDifference (second minus first): {totals[1][1]-totals[0][1]}')
            return output('clarification','Compare two quarters (e.g. Q1 2025 vs Q2 2025) or ask for counts by sector, territory, or month.')
        if intent == 'count':
            distinct = bool(re.search(r'\b(?:unique|distinct)\s+(?:customers|accounts)\b',q,re.I))
            return output('sql',f'Total number of {"distinct customer accounts" if distinct else "visits"}: {self.sql.count(filters,date_range,distinct)}')
        if not semantic and (intent in ('list','filter','status','time_based','details') or (intent=='search' and filters)):
            # Unmatched organization/location after a named filter should not return everything.
            if not filters and not date_range and re.search(r'\b(?:for|from|by|at|in)\s+\w+',q,re.I) and not re.search(r'\ball\b',q,re.I):
                return output('clarification','No known filter value was recognized. Use an exact account, territory, sector or date.')
            rows = self.sql.list_visits(filters,date_range)
            total = self.sql.count(filters,date_range)
            if not rows:
                return output('sql','No matching visits.')
            lines = [f"Visit {r['visit_id']} | {r['visit_date']} | {r['account_name']} | {r['location']} | {r['completion_status']} | {r['visit_outcome']}\n  {r['executive_summary']}" for r in rows]
            return output('sql',f'Showing {len(rows)} of {total} matching visits:\n'+'\n'.join(lines))
        if intent == 'analyze' and not semantic:
            return output('clarification','Specify a grouping such as visits by month, sector or territory.')
        try:
            if self.retriever is None:
                from rag_retriever import RAGRetriever
                self.retriever = RAGRetriever()
            ids = self.sql.eligible_ids(filters,date_range) if filters or date_range else None
            records = self.retriever.retrieve(q,eligible_ids=ids)
            return output('rag',generate_response(q,records))
        except Exception as exc:
            return output('rag_error',f'Vector retrieval unavailable ({type(exc).__name__}: {exc}). Run python build.py without --sql-only and check dependencies.')
