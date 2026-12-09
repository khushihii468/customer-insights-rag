import tempfile
import unittest
from datetime import date
from pathlib import Path
from generate_data import generate
from preprocess_data import preprocess
from import_to_sqlite import import_data
from embed_and_index import optimized_row_to_documents
from nlp_processor import analyze_query,extract_temporal_expressions
from sql_handler import SQLHandler
from query_router import Chatbot

class FakeRetriever:
    def retrieve(self,query,eligible_ids=None):
        self.ids=eligible_ids
        return [{'text':'Demo evidence only','metadata':{'visit_id':'1'},'distance':0.5}]

class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();root=Path(cls.tmp.name)
        generate(root/'raw.csv',120)
        cls.df=preprocess(root/'raw.csv',root/'clean.csv')
        import_data(root/'clean.csv',root/'visits.db')
        cls.sql=SQLHandler(root/'visits.db')
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def bot(self): return Chatbot(self.sql,FakeRetriever(),enrich=False)
    def test_clean(self):
        self.assertEqual(len(self.df),120)
        self.assertEqual(self.df.iloc[0]['associate'],'')
    def test_document(self):
        doc=optimized_row_to_documents(self.df.iloc[0])[0]
        self.assertEqual(doc['metadata']['visit_id'],'1')
        self.assertIn('Summary:',doc['page_content'])
    def test_count(self): self.assertEqual(self.bot().ask('How many visits?')['answer'],'Total number of visits: 120')
    def test_status_count(self): self.assertEqual(self.bot().ask('Count completed visits')['answer'],'Total number of visits: 90')
    def test_date(self): self.assertEqual(self.bot().ask('Count visits in January 2025')['answer'],'Total number of visits: 16')
    def test_filter(self): self.assertEqual(self.bot().ask('Count visits in Indore')['answer'],'Total number of visits: 30')
    def test_group(self): self.assertIn('Polymer: 80',self.bot().ask('Count visits by sector')['answer'])
    def test_compare(self): self.assertIn('Q1 2025: 45 visits',self.bot().ask('Compare Q1 2025 vs Q2 2025')['answer'])
    def test_semantic(self):
        bot=self.bot();r=bot.ask('What demand was reported in Indore?')
        self.assertEqual(r['route'],'rag');self.assertEqual(len(bot.retriever.ids),30)
    def test_followup(self):
        bot=self.bot();bot.ask('Count visits in Indore');self.assertIn('30',bot.ask('What about Mumbai?')['answer'])
    def test_relative_date(self): self.assertEqual(extract_temporal_expressions('last month',date(2025,1,5)),('2024-12-01','2025-01-01'))
    def test_unsupported_count(self): self.assertEqual(self.bot().ask('How many visits mentioned complaints?')['route'],'clarification')
    def test_list_limit(self): self.assertIn('Showing 20 of 120',self.bot().ask('List all visits')['answer'])
    def test_no_sql_injection(self): self.assertEqual(self.sql.count({'account_name':["x' OR 1=1 --"]}),0)
    def test_invalid_group(self):
        with self.assertRaises(ValueError): self.sql.group_counts('bad field')

if __name__=='__main__': unittest.main()
