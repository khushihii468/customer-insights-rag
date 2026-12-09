"""Rule-based intent classification plus optional spaCy/NLTK enrichment."""
import calendar
import re
from datetime import date, timedelta
from functools import lru_cache

MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if i}
MONTHS.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if i})
MONTH_PATTERN = '|'.join(sorted(MONTHS, key=len, reverse=True))
INTENTS = {
    'count': r'\b(how many|count|number of|total visits|total number)\b',
    'compare': r'\b(compare|versus|vs\.?|difference between)\b',
    'analyze': r'\b(analy[sz]e|trends?|patterns?|average|distribution|breakdown|group by)\b',
    'summary': r'\b(summari[sz]e|summary|overview|insights)\b',
    'details': r'\b(visit(?:\s+id)?\s+#?\d+|details|tell me about)\b',
    'search': r'\b(find|search|why|what did|feedback|complaints?|demand|issues?|concerns?|reported|discussed)\b',
    'list': r'\b(show|list|display|give me)\b',
    'filter': r'\b(filter|only)\b',
    'status': r'\b(completed|incomplete|pending)\b',
    'time_based': r'\b(last|this|next)\s+(week|month|year)\b|\b(?:'+MONTH_PATTERN+r')\b',
}


def preprocess_query(query):
    query = re.sub(r'\s+', ' ', query.strip().replace('’', "'"))
    for short, long in {"don't":"do not", "can't":"cannot", "what's":"what is", "I'm":"I am"}.items():
        query = re.sub(re.escape(short), long, query, flags=re.I)
    return query


def classify_intent(query):
    for intent, pattern in INTENTS.items():
        if re.search(pattern, query, re.I):
            return intent
    return 'search'


def shift_month(year, month, delta):
    index = year * 12 + month - 1 + delta
    return date(index // 12, index % 12 + 1, 1)


def extract_temporal_expressions(query, today=None):
    """Return one supported half-open date range; unsupported ranges are flagged by router."""
    today = today or date.today()
    q = query.lower()
    iso_dates = re.findall(r'\b\d{4}-\d{2}-\d{2}\b', q)
    if iso_dates:
        try:
            first = date.fromisoformat(iso_dates[0])
            if len(iso_dates) == 2:
                last = date.fromisoformat(iso_dates[1])
                if last < first:
                    raise ValueError('End date precedes start date.')
                return (first.isoformat(), (last+timedelta(days=1)).isoformat())
            if len(iso_dates) == 1:
                return (first.isoformat(), (first+timedelta(days=1)).isoformat())
            raise ValueError('Only one date or one date range is supported.')
        except ValueError as exc:
            raise ValueError('Invalid or unsupported ISO date range.') from exc
    relative = re.search(r'\b(last|this|next)\s+(month|week|year)\b', q)
    if relative:
        delta = {'last':-1,'this':0,'next':1}[relative[1]]
        if relative[2] == 'month':
            start = shift_month(today.year, today.month, delta)
            end = shift_month(start.year, start.month, 1)
        elif relative[2] == 'week':
            start = today-timedelta(days=today.weekday())+timedelta(weeks=delta)
            end = start+timedelta(days=7)
        else:
            start = date(today.year+delta, 1, 1)
            end = date(start.year+1, 1, 1)
        return start.isoformat(), end.isoformat()
    if re.search(r'\b(today|yesterday|tomorrow)\b', q):
        word = re.search(r'\b(today|yesterday|tomorrow)\b', q)[1]
        start = today+timedelta(days={'today':0,'yesterday':-1,'tomorrow':1}[word])
        return start.isoformat(), (start+timedelta(days=1)).isoformat()
    quarters = re.findall(r'\bq([1-4])(?:\s+(20\d{2}))?\b', q)
    if len(quarters) == 1:
        quarter, year = quarters[0]
        start = date(int(year or today.year), (int(quarter)-1)*3+1, 1)
        return start.isoformat(), shift_month(start.year,start.month,3).isoformat()
    day_match = re.search(r'\b('+MONTH_PATTERN+r')\s+(\d{1,2})(?:st|nd|rd|th)?[,]?\s+(20\d{2})\b', q)
    if day_match:
        start = date(int(day_match[3]), MONTHS[day_match[1]], int(day_match[2]))
        return start.isoformat(), (start+timedelta(days=1)).isoformat()
    months = re.findall(r'\b('+MONTH_PATTERN+r')(?:\s+(20\d{2}))?\b', q)
    # Avoid treating modal "may" as a date unless it has a year or temporal preposition.
    months = [(m,y) for m,y in months if m != 'may' or y or re.search(r'\b(?:in|during|from|between)\s+may\b',q)]
    if len(months) in (1,2):
        m,y = months[0]
        year = int(y or (months[-1][1] if len(months)==2 else '') or today.year)
        start = date(year, MONTHS[m], 1)
        if len(months)==2:
            m2,y2 = months[1]
            year2 = int(y2 or year)
            if not y2 and MONTHS[m2] < MONTHS[m]:
                year2 += 1
            end = shift_month(year2, MONTHS[m2], 1)
        else:
            end = shift_month(year, MONTHS[m], 1)
        if end <= start:
            raise ValueError('End month precedes start month.')
        return start.isoformat(), end.isoformat()
    years = re.findall(r'\b(?:in|during|for|year)\s+(20\d{2})\b', q)
    if len(years)==1:
        year = int(years[0])
        return date(year,1,1).isoformat(), date(year+1,1,1).isoformat()
    return None


@lru_cache(maxsize=1)
def load_spacy():
    try:
        import spacy
        return spacy.load('en_core_web_sm')
    except (ImportError, OSError):
        return None


def extract_quantitative_info(query):
    return {'numbers': re.findall(r'\b\d+(?:\.\d+)?\b', query),
            'comparisons': re.findall(r'\b(?:at least|at most|more than|less than|between)\s+\d+(?:\s+and\s+\d+)?', query, re.I)}


def analyze_query(query, today=None, enrich=True):
    cleaned = preprocess_query(query)
    result = {'query':cleaned,'intent':classify_intent(cleaned),'entities_spacy':{},'entities_nltk':{},
              'keywords':[], 'sentiment':None,'date_range':extract_temporal_expressions(cleaned,today),
              'quantitative':extract_quantitative_info(cleaned)}
    if not enrich:
        return result
    nlp = load_spacy()
    if nlp:
        doc = nlp(cleaned)
        for ent in doc.ents:
            result['entities_spacy'].setdefault(ent.label_, []).append(ent.text)
        result['keywords'] = [t.lemma_.lower() for t in doc if not t.is_stop and not t.is_punct and not t.is_space]
    try:
        import nltk
        from nltk.corpus import stopwords
        from nltk.stem import WordNetLemmatizer
        tokens = nltk.word_tokenize(cleaned)
        for node in nltk.ne_chunk(nltk.pos_tag(tokens)):
            if hasattr(node,'label'):
                result['entities_nltk'].setdefault(node.label(), []).append(' '.join(t for t,_ in node.leaves()))
        if not result['keywords']:
            stop = set(stopwords.words('english'))
            lemmatizer = WordNetLemmatizer()
            result['keywords'] = [lemmatizer.lemmatize(t.lower()) for t in tokens if t.isalnum() and t.lower() not in stop]
    except (ImportError, LookupError):
        pass
    if not result['keywords']:
        result['keywords'] = re.findall(r'\b\w+\b', cleaned.lower())
    try:
        from textblob import TextBlob
        sentiment = TextBlob(cleaned).sentiment
        result['sentiment'] = {'polarity':sentiment.polarity,'subjectivity':sentiment.subjectivity}
    except (ImportError, LookupError):
        pass
    return result
