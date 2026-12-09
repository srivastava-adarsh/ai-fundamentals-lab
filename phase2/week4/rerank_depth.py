from rerank import get_top_sections_rerank, run, failures, precision_at_k, eval_questions
from score import get_top_sections, first_hit_rank, recall_at_k, mrr

POOLS = [5,10]

def report(name, results, answers):
    ranks = [first_hit_rank(a,r) for a, r in zip(answers, results)]
    p5 = sum(precision_at_k(a,r) for a, r in zip(answers, results)) / len(answers)
    print(
        f"{name:10}"
        f"{recall_at_k(ranks, 1):6.2f}"
        f"{recall_at_k(ranks, 3):6.2f}"
        f"{recall_at_k(ranks, 5):6.2f}"
        f"{mrr(ranks):7.3f}"
        f"{p5:6.2f}"
    )
    return ranks

if __name__ == "__main__":
    answers = [q["answer_section"] for q in eval_questions]
    print(f"{'':10}{'r@1':>6}{'r@3':>6}{'r@5':>6}{'MRR':>7}{'P@5':>6}")

    vector_ranks = report("vector", run(get_top_sections), answers)

    for n in POOLS:
        failures.clear()
        results = run(lambda question: get_top_sections_rerank(question, pool=n))
        ranks = report(f"rerank@{n}", results, answers)
        changed = [f"Q{i}: {v}->{r}" for i, (v, r) in enumerate(zip(vector_ranks, ranks), start=1) if v != r]
        print(f"{'':10}fallbacks={len(failures)}  changed vs vector: {', '.join(changed) or 'none'}")