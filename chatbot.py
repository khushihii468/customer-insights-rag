"""Interactive terminal interface with optional NLP debug output."""
import argparse
import json
from query_router import Chatbot

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--debug',action='store_true')
    p.add_argument('--no-nlp',action='store_true',help='Skip optional spaCy/NLTK/TextBlob enrichment.')
    p.add_argument('--query',help='Run one query and exit.')
    a = p.parse_args()
    bot = Chatbot(enrich=not a.no_nlp)
    def run(q):
        result = bot.ask(q)
        if a.debug:
            print(json.dumps({'route':result['route'],**result['analysis']},indent=2,default=str))
        print('Assistant:',result['answer'])
    if a.query:
        run(a.query)
    else:
        print('Customer Insights Assistant | type exit to quit, reset to clear memory')
        while True:
            try:
                q = input('\nYou: ').strip()
            except (EOFError,KeyboardInterrupt):
                break
            if q.lower() in ('exit','quit'):
                break
            if q.lower()=='reset':
                bot.previous_query=None
                bot.previous_filters={}
                bot.previous_range=None
                print('Session context cleared.')
            elif q:
                run(q)
