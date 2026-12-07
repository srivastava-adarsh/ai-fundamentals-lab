from rerank import rerank, get_candidates, eval_questions
from score import first_hit_rank

QUESTIONS = [1, 11, 13]
REPEATS = 2

def one_run(question, answer, pool):
    reranked, used_llm = rerank(question, pool)
    sections = [ section for section, text in reranked ]
    return first_hit_rank(answer, sections), sections[0], used_llm

if __name__ == "__main__":
    for qnum in QUESTIONS:
        q = eval_questions[qnum -1]
        candidates = get_candidates(q["question"])
        reversed_candidates = list(reversed(candidates))
        print(f"\nQ{qnum}: {q['question']}")
        print(f"Expected: {q['answer_section']}")
        for label, pool in [("original", candidates), ("reversed", reversed_candidates)]:
            for run_number in range(1, REPEATS+1):
                rank, top, used_llm = one_run(q["question"], q["answer_section"], pool)
                print(f"  {label:9} run {run_number}: answer rank={rank}  top-1=[{top}] llm_used={used_llm} ")
