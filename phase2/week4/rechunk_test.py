import json
import os
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"

import chromadb
from chromadb.utils import embedding_functions

from candidates import eval_questions
from score import first_hit_rank, recall_at_k, mrr

HERE = Path(__file__).resolve().parent
WEEK3 = HERE.parent / "week3"

embedder = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
client = chromadb.PersistentClient(path=str(HERE / "chroma_store"))

def chunk_section(sections, size, overlap):
    chunks = []
    for section_name, text in sections:
        text = text.replace("\n", " ")
        start = 0
        while start < len(text):
            chunks.append((section_name, text[start:start + size]))
            start = start + size - overlap
    return chunks

def build_collection(name, size, overlap):
    with open(WEEK3 / "corpus.json") as f:
        sections = [(item['section'], item['text']) for item in json.load(f)]
    chunks = chunk_section(sections, size, overlap)
    if name in [c.name for c in client.list_collections()]:
        client.delete_collection(name)
    collection = client.create_collection(name=name, embedding_function=embedder)
    collection.add(
        documents=[text for section, text in chunks],
        ids=[str(i) for i in range(len(chunks))],
        metadatas=[{"section": section} for section, text in chunks],
    )
    return collection

def vector_ranks(collection, k=5):
    ranks = []
    for q in eval_questions:
        results = collection.query(query_texts=[q["question"]], n_results=k)
        sections = [meta["section"] for meta in results["metadatas"][0]]
        ranks.append(first_hit_rank(q["answer_section"], sections))
    return ranks

if __name__ == "__main__":
    print(f"{'chunking':12}{'chunks':>7}{'r@1':>6}{'r@3':>6}{'r@5':>6}{'MRR':>7}{'Q13':>5}")
    for name, size, overlap in [("chunks_150", 150, 30), ("chunks_300", 300, 0)]:
        collection = build_collection(name, size, overlap)
        ranks = vector_ranks(collection)
        print(
            f"{name:12}{collection.count():7}"
            f"{recall_at_k(ranks, 1):6.2f}{recall_at_k(ranks, 3):6.2f}{recall_at_k(ranks, 5):6.2f}"
            f"{mrr(ranks):7.3f}{str(ranks[12]):>5}"            
        )

    
        

