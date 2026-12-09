"""Lazy vector retrieval. Same encoder as indexing; SQL can constrain eligible IDs."""
from config import CHROMA_DIR, COLLECTION, EMBEDDING_MODEL, TOP_K


class RAGRetriever:
    def __init__(self):
        import chromadb
        from sentence_transformers import SentenceTransformer
        self.client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.collection = self.client.get_collection(COLLECTION)
        self.model = SentenceTransformer(EMBEDDING_MODEL)

    def retrieve(self, query, top_k=TOP_K, eligible_ids=None):
        if eligible_ids is not None and not eligible_ids:
            return []
        count = self.collection.count()
        if not count:
            return []
        vector = self.model.encode(query).tolist()
        candidates = []
        # Restrict at retrieval time using IDs obtained from exact SQL filters.
        # Batch large IN filters, then merge by distance across disjoint batches.
        batches = [None] if eligible_ids is None else [eligible_ids[i:i+1000] for i in range(0,len(eligible_ids),1000)]
        for batch in batches:
            params = {'query_embeddings':[vector], 'n_results':min(top_k,count), 'include':['documents','metadatas','distances']}
            if batch is not None:
                params['where'] = {'visit_id':{'$in':batch}}
                params['n_results'] = min(params['n_results'],len(batch))
            result = self.collection.query(**params)
            for doc, meta, dist in zip(result['documents'][0],result['metadatas'][0],result['distances'][0]):
                candidates.append({'text':doc,'metadata':meta,'distance':float(dist)})
        return sorted(candidates,key=lambda d:d['distance'])[:top_k]
