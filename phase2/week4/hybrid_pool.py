from candidates import collection, eval_questions
from score import first_hit_rank
from bm25_search import bm25, tokenize, data
from hybrid_search import rrf_fuse

all_ids = data["ids"]
all_sections = [meta["section"] for meta in data["metadatas"]]
position = {chunk_id: i for i, chunk_id in enumerate(all_ids)}

def vector_ids(question, depth):
    return collection.query(query_texts=[question], n_results=depth)["ids"][0]

def bm25_ids(question, depth):
    scores = bm25.get_scores(tokenize(question))
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    return [all_ids[i] for i in ranked[:depth]]

def hybrid_ids(question, pool_size, fusion_depth=None):
    if fusion_depth is None:
        fusion_depth = pool_size
    vector_list = vector_ids(question, fusion_depth)
    bm25_list = bm25_ids(question, fusion_depth)
    return rrf_fuse(vector_list, bm25_list, top_n=pool_size)

def pool_recall(pool_function, depth):
    found = 0
    missed = []
    for i,q in enumerate(eval_questions, start=1):
        sections = [all_sections[position[c]] for c in pool_function(q["question"], depth)]
        if first_hit_rank(q["answer_section"], sections ) is not None:
            found+= 1
        else:
            missed.append(f"Q{i}")
    return found / len(eval_questions), missed

if __name__ == "__main__":
    print(f"{'pool':>5}{'fusion_depth':>14}{'recall':>8} missed")
    print(f"{10:5}{'vector only':>14}{pool_recall(vector_ids, 10)[0]:8.2f}  {', '.join(pool_recall(vector_ids,10)[1])}")
    for depth in [10, 15, 20, 28ß]:
        function = lambda question, n: hybrid_ids(question, n, fusion_depth=n)
        recall, missed = pool_recall(function, 10)
        print(f"{10:5}{depth:14}{recall:8.2f}  {', '.join(missed)}")