import json
from candidates import get_candidates, eval_questions
from kiro_wrapper import ask_llm
from score import get_top_sections, evaluate, recall_at_k, mrr, first_hit_rank, collection

def build_prompt(question, candidates, top_n=5):
    lines = [
        "You are ranking passages for a search system",
        f"Question: {question}",
        "",
        "Passages:",
    ]
    for number, (section, text) in enumerate(candidates, start=1):
        lines.append(f"[{number}] {text}")
    lines.append("")
    lines.append(
        f"Return the numbers of the {top_n} passages that best answer the question, "
        "most relevant first, as a JSON list of integers, for example [3, 1, 7, 2, 5]. "
        "Use only the numbers shown above. Return only the JSON list, nothing else."
    )
    return "\n".join(lines)

def rerank(question, candidates, top_n=5):
    prompt = build_prompt(question, candidates, top_n)
    reply = ask_llm(prompt)
    ranking = parse_ranking(reply, len(candidates), top_n)
    if ranking is None:
        return candidates[:top_n], False
    chosen = [candidates[n-1] for n in ranking]
    for c in candidates:
        if len(chosen) >= top_n:
            break
        if c not in chosen:
            chosen.append(c)
    return chosen, True    

def precision_at_k(answer_section, retrieved_sections, k=5):
    top = retrieved_sections[:k]
    return sum(1 for s in top if s == answer_section) / k

def run(retriever):
    return [retriever(q["question"]) for q in eval_questions]

failures = []

def get_top_sections_rerank(question, k=5, pool=20):
    candidates = get_candidates(question, n=pool)
    reranked, used_llm = rerank(question, candidates, top_n=k)
    if not used_llm:
        failures.append(question)
    return [section for section, text in reranked]

def parse_ranking(reply, pool_size, top_n=5):
    if reply.startswith("ERROR"):
        return None
    try:
        numbers = json.loads(reply)
    except json.JSONDecodeError:
        return None
    if not isinstance(numbers, list):
        return None
    valid = []
    for n in numbers:
        if isinstance(n, int) and 1 <= n <= pool_size and n not in valid:
            valid.append(n)
    return valid[:top_n]

if __name__ == "__main__":
    import time

    all_sections = [m["section"] for m in collection.get(include=["metadatas"])["metadatas"]]

    vector_results = run(get_top_sections)
    start = time.time()
    rerank_results = run(get_top_sections_rerank)
    elapsed = time.time() - start

    answers = [q["answer_section"] for q in eval_questions]
    best_p5 = [min(all_sections.count(a), 5)/ 5 for a in answers]

    print(f"{'':10}{'r@1':>6}{'r@3':>6}{'r@5':>6}{'MRR':>7}{'P@5':>6}")
    for name, results in [("vector", vector_results), ("rerank", rerank_results)]:
        ranks = [first_hit_rank(a, r) for a,r in zip(answers, results)]
        p5 = sum(precision_at_k(a, r) for a,r in zip(answers, results)) / len(answers)
        print(
            f"{name:10}"
            f"{recall_at_k(ranks, 1):6.2f}"
            f"{recall_at_k(ranks, 3):6.2f}"
            f"{recall_at_k(ranks, 5):6.2f}"
            f"{mrr(ranks):7.3f}"
            f"{p5:6.2f}"
        )

    print(f"{'best':10}{'':25}{sum(best_p5) / len(best_p5):6.2f}  <-- highest p@5 possible")

    print(f"\nFallbacks (LLM ranking not used): {len(failures)} of {len(eval_questions)}")
    print(f"Time: {elapsed:.0f} s total, {elapsed / len(eval_questions):.1f} s per question")