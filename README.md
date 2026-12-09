# Customer Insights Assistant — reconstructed internship project

A local, hybrid SQL/RAG chatbot for customer visit records. This is a reconstruction from July 2025 code fragments, not a copy of the complete original company implementation. Only fictional records are included. Use the original company dataset locally only if authorized; do not commit, distribute or send it to a remote service.

## Quick start (macOS/Linux)

Python 3.11 recommended. Run these commands from the extracted project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python setup_nlp.py
python build.py --input data/sample_visits.csv
python chatbot.py --debug
```

Windows PowerShell: replace `python3` with `python` and activate with `.venv\Scripts\Activate.ps1` (or use Command Prompt and `.venv\Scripts\activate.bat`).

The first full build downloads the pretrained MiniLM embedding model; NLP setup downloads spaCy/NLTK resources. Internet is needed for installation/model downloads, not for inference with local models. NLP enrichment is optional: omit setup_nlp.py and run `python chatbot.py --no-nlp` to use the lightweight rules only.

### Use your own dataset

Copy your authorized CSV into the extracted project folder as `visit_ai_data.csv`, or specify its path explicitly:

```bash
python build.py --input visit_ai_data.csv
python chatbot.py --debug
```

`build.py` writes the cleaned CSV and replaces the SQLite table and Chroma collection; back up existing generated stores if you need them. Required CSV headers: `visit_id`, `account_name`, `visit_date`, `executive_summary`. Other supported fields are in `preprocess_data.COLUMNS`. Headers are trimmed and lowercased. IDs are treated as strings, optional columns are filled with empty strings, duplicates are resolved by keeping the last row, and recognized dates are normalized. If the original dataset has different headers/date formats, adapt preprocessing first. Ambiguous date formats require manual verification. Inspect the resulting CSV before relying on answers.

### Quick SQL-only mode (without downloading embedding models)

```bash
pip install 'pandas>=2,<3'
python build.py --input data/sample_visits.csv --sql-only
python chatbot.py --no-nlp --debug
```

This mode supports structured queries only; semantic questions require the full vector build. Do not reuse a stale vector index after a SQL-only rebuild.

### Enable local LLM generation (optional)

Without configuration, RAG displays the retrieved evidence rather than pretending to generate an LLM answer. Install and start Ollama separately from https://ollama.com, and pull the selected model:

```bash
ollama pull llama3.2:3b
cp .env.example .env
```

Edit `.env`: set `LLM_PROVIDER=ollama`. Keep `OLLAMA_URL=http://localhost:11434`. On Windows use `Copy-Item .env.example .env`. Start Ollama before querying. The default model is a reconstruction choice, not the original internship model. If the LLM fails, the assistant returns retrieved evidence. Remote endpoints are blocked by default.

## Example queries (fictional dataset)

- How many visits? (120)
- Count completed visits (90)
- Count visits in January 2025 (16)
- Count visits in Indore (30)
- Show visits for Fictional Apex Materials
- Tell me about visit 12
- Count visits by sector
- Compare Q1 2025 vs Q2 2025
- Average visits per month in 2025
- What demand was reported in Indore? (semantic retrieval)
- Summarize customer complaints from Mumbai (semantic retrieval)
- Count visits in Indore, then: What about Mumbai? (limited session memory)

Use `--debug` to see intent, recognized entities, date range, filters and routing. `reset` clears session context. `exit` quits. Lists display up to 20 rows and report the total. Relative dates refer to the current local date, not the most recent record in the file.

## Architecture

```text
Raw CSV -> preprocessing -> cleaned CSV
                               |                 |
                               v                 v
                            SQLite       one visit -> custom statement
                            records      -> MiniLM 384-d embeddings
                                         -> persistent ChromaDB + metadata
User query -> NLP analysis -> known-value filters + date range -> router
                              |                           |
                              v                           v
                      parameterized SQL          SQL eligible IDs (if needed)
                      count/list/group           -> Chroma similarity search
                              |                  -> optional local LLM
                              +-------------> answer <---+
```

## File guide

| File | Responsibility |
|---|---|
| preprocess_data.py | Clean encodings, names, summaries, status and dates |
| import_to_sqlite.py | Store structured data and create indexes |
| embed_and_index.py | One natural-language document per visit; stable IDs and batched embedding/upsert |
| build.py | Run the ingestion pipeline |
| nlp_processor.py | Pattern-based intent, optional spaCy and NLTK entities/keywords, sentiment, dates, quantities |
| sql_handler.py | Read-only parameterized queries, dataset-aware exact entity filters |
| rag_retriever.py | Query embeddings, metadata constraints, nearest-neighbor retrieval |
| query_router.py | SQL/RAG selection, supported aggregation and limited session context |
| llm_handler.py | Evidence formatting and optional local Ollama integration |
| chatbot.py | CLI entry point |
| setup_nlp.py | NLP model/resource downloads |
| generate_data.py | Deterministic synthetic dataset generator |
| tests/test_pipeline.py | Local tests, with a fake vector retriever |

## Provenance and reconstruction choices

Recovered evidence: pandas cleaning; SQLite import; persistent `customer_insights` Chroma collection; `all-MiniLM-L6-v2`; custom semantic statement per row; metadata; accompanied-by email/name extraction; original 5,000-document insertion batch; original README listing spaCy, NLTK, rule patterns, temporal/quantitative processing, SQL/RAG routing and session context.

New implementation choices: file names for missing modules, exact rule priorities, dataset catalog matching, parameterized SQL, date parser, explicit squared L2 vector metric, stable visit IDs, upsert, 128-record encoding/insertion batches, extra metadata fields, plain dictionaries instead of LangChain's Document container, Top-K default 5, terminal UI, local Ollama option and synthetic dataset. These are not verified original internship details. Original LLM, exact library versions, original retrieval metric/index settings, original query routing code, evaluation results and dataset size are unknown. No fine-tuning or reranking is implemented here.

## Known limitations

- Rule-based parsing is not a general natural-language-to-SQL engine. Use exact known catalog values and supported date forms; unknown, ambiguous, overlapping or negated filters may be missed. Verify extracted filters in debug mode. Named entity extraction is diagnostic; exact filters are matched against the dataset catalog rather than blindly trusting NER. Sentiment and quantitative extraction are diagnostic; arbitrary numeric predicates are not executed.
- The router supports one ordinary date range, simple calendar-quarter comparison and grouped counts; it cannot reliably parse arbitrary multi-condition natural language. Follow-up memory is limited and not a general conversational reasoning system.
- One visit per embedding can truncate long summaries at the embedding model token limit. No reranking, relevance threshold, or exhaustive semantic counting; a nearest-neighbor result may be irrelevant. Semantic results are only examples, not dataset-wide statistics. LLM outputs are not independently verified.
- SQL-only mode and full indexing should not be mixed without rebuilding both stores. The pipeline is not transactional across stores. No production authentication, access control, monitoring or concurrency support.
- Preprocessing is deliberately less destructive than the recovered original (optional missing fields and Unicode are preserved). Verify dates, IDs, status and row counts for your actual dataset.
- Dependency ranges are proposed rather than the original pinned versions. Full Chroma/MiniLM/Ollama integration and optional NLP downloads were not executed in the packaging environment.

## Tests

```bash
python -m unittest discover -s tests -v
```

15 tests passed in the packaging environment using pandas, SQLite, synthetic records and a fake retriever. This checks preprocessing, document construction, date parsing, counting, filters, grouping, comparison, routing and basic session context. It does not establish live embedding/retrieval quality or LLM accuracy. After installing dependencies, run the full build and manually verify semantic results in debug mode.
