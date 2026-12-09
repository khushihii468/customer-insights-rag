"""Original one-row/one-document strategy, with stable IDs and batch encoding."""
import argparse
import re
import pandas as pd
from config import CLEAN_CSV, CHROMA_DIR, COLLECTION, EMBEDDING_MODEL

METADATA_FIELDS = ['visit_id','account_name','visit_date','created_by','sales_owner',
                   'accompanied_by','location','sector','division','territory',
                   'completion_status','visit_outcome','associate']


def extract_names_from_accompanied_by(value):
    if not isinstance(value, str) or value.strip() in ('[]', ''):
        return value
    emails = re.findall(r'[\w.-]+@[\w.-]+', value)
    names = [' '.join(part.capitalize() for part in re.split(r'[._]', email.split('@')[0]) if part) for email in emails]
    return ', '.join(names) if names else value


def optimized_row_to_documents(row):
    # Plain dictionaries replace the original LangChain Document container.
    meta = {field: str(row.get(field, '') or '') for field in METADATA_FIELDS}
    meta['accompanied_by'] = extract_names_from_accompanied_by(meta['accompanied_by'])
    meta['chunk_type'] = 'custom_statement'
    accompanied = meta['accompanied_by'] if meta['accompanied_by'] not in ('', '[]') else 'None'
    text = (
        f"Visit ID {meta['visit_id']}: On {meta['visit_date']}, "
        f"{meta['created_by']} visited {meta['account_name']} at {meta['location']} "
        f"in the {meta['division']} division, sector {meta['sector']}, territory {meta['territory']}. "
        f"Sales Owner: {meta['sales_owner']}. Accompanied By: {accompanied}. "
        f"Visit outcome: {meta['visit_outcome']}. "
        f"Summary: {row.get('executive_summary', '')}. Title: {row.get('title', '')}."
    )
    return [{'page_content': text, 'metadata': meta}]


def index_data(source=CLEAN_CSV, directory=CHROMA_DIR, rebuild=False):
    import chromadb
    from sentence_transformers import SentenceTransformer
    df = pd.read_csv(source, dtype=str, keep_default_na=False)
    client = chromadb.PersistentClient(path=str(directory))
    if rebuild:
        # Deliberate full rebuild, not accidental deletion during ordinary upsert.
        existing = [getattr(c, 'name', c) for c in client.list_collections()]
        if COLLECTION in existing:
            client.delete_collection(COLLECTION)
    collection = client.get_or_create_collection(COLLECTION, metadata={'hnsw:space':'l2'})
    model = SentenceTransformer(EMBEDDING_MODEL)
    batch_size = 128
    for start in range(0, len(df), batch_size):
        docs = [doc for row in df.iloc[start:start+batch_size].to_dict('records') for doc in optimized_row_to_documents(row)]
        texts = [d['page_content'] for d in docs]
        vectors = model.encode(texts, show_progress_bar=False).tolist()
        collection.upsert(ids=[d['metadata']['visit_id'] for d in docs], embeddings=vectors,
                          documents=texts, metadatas=[d['metadata'] for d in docs])
    print(f'Indexed {len(df)} visits; collection contains {collection.count()} documents.')
    return collection.count()

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--input', default=str(CLEAN_CSV))
    p.add_argument('--directory', default=str(CHROMA_DIR))
    p.add_argument('--rebuild', action='store_true', help='Replace the customer_insights collection.')
    a = p.parse_args()
    index_data(a.input, a.directory, a.rebuild)
