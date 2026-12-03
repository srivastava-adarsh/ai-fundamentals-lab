import json
from candidates import get_candidates, eval_questions
from kiro_wrapper import ask_llm
from score import get_top_sections, evaluate, recall_at_k, mrr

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
    
failures = []

def get_top_sections_rerank(question, k=5):
    candidates = get_candidates(question)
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

    vector_ranks = evaluate(get_top_sections)

    start = time.time()
    rerank_ranks = evaluate(get_top_sections_rerank)
    elapsed = time.time() - start

    print(f"{'':10}{'r@1':>6}{'r@3':>6}{'r@5':>6}{'MRR':>7}")
    for name, ranks in [("vector", vector_ranks), ("rerank", rerank_ranks)]:
        print(
            f"{name:10}"
            f"{recall_at_k(ranks, 1):6.2f}"
            f"{recall_at_k(ranks, 3):6.2f}"
            f"{recall_at_k(ranks, 5):6.2f}"
            f"{mrr(ranks):7.3f}"
        )

    print(f"\nFallbacks (LLM ranking not used): {len(failures)} of {len(eval_questions)}")
    print(f"Time: {elapsed:.0f} s total, {elapsed / len(eval_questions):.1f} s per question")

    print("\nPer question (rank of first correct section, None = missed): ")

    for i, (v,r) in  enumerate(zip(vector_ranks, rerank_ranks), start=1):
        print(f"Q{i:<3} vector={v}  rerank={r}")


