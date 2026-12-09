from candidates import get_candidates, eval_questions
from score import first_hit_rank

DEPTHS = [5, 10, 15, 20, 28]

if __name__ == "__main__":
    print(f"{'depth':>6}{'pool recall':>13} missed")
    for n in DEPTHS:
        found = 0
        missed = []
        for i,q in enumerate(eval_questions, start=1):
            sections = [section for section, text in get_candidates(q["question"], n=n)]
            if first_hit_rank(q["answer_section"], sections) is not None:
                found += 1
            else:
                missed.append(f"Q{i}")
        print(f"{n:6}{found / len(eval_questions):13.2f}  {', '.join(missed)}")


