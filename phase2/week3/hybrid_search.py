from score import get_top_sections
from bm25_search import get_top_sections_bm25


def dedup_keep_best(ranked):
    seen = set()
    unique = []
    for section in ranked:
        if section not in seen:
            seen.add(section)
            unique.append(section)
    return unique

def rrf_scores(ranked_lists, k=60):
    scores = {}
    for ranked in ranked_lists:
        unique = dedup_keep_best(ranked)
        for position, section in enumerate(unique, start=1):
            scores[section] = scores.get(section,0) + 1 / (k + position)
    return scores

def rank_by_score(scores):
    return sorted(scores, key=lambda section: scores[section], reverse=True )

def rank_with_tiebreak(scores, vector_list):
    vector_rank ={}
    for position, section in enumerate(dedup_keep_best(vector_list), start=1):
        vector_rank[section] = position

    def sort_key(section):
        return[-scores[section], vector_rank.get(section,999)]

    return sorted(scores, key=sort_key)

def rrf_fuse(vector_list, bm25_list, k=60, top_n=5):
    scores = rrf_scores([vector_list, bm25_list], k=k)
    ranked = rank_with_tiebreak(scores, vector_list)
    return (ranked[:top_n])

def get_top_sections_hybrid(question, k=5):
    vector_list = get_top_sections(question, k)
    bm25_list = get_top_sections_bm25(question, k)
    return rrf_fuse(vector_list, bm25_list, top_n=k)





if __name__ == "__main__":
    bm25_list = ["A","A","A","B","C"]
    vector_list = ["B", "C", "D", "E", "A"]
    scores = rrf_scores([bm25_list, vector_list])
    print(rank_by_score(scores))
    tie_bm25 = ["A","B"]
    tie_vector = ["B", "A"]
    tie_scores = rrf_scores([tie_bm25, tie_vector])
    print(rank_by_score(tie_scores))
    print(rank_with_tiebreak(tie_scores, tie_vector))
    print(rrf_fuse(vector_list, bm25_list))
    print(get_top_sections_hybrid("How do I recover from failure?"))

