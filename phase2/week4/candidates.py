import sys
from pathlib import Path

WEEK3 = Path(__file__).resolve().parent.parent / "week3"
sys.path.insert(0, str(WEEK3))

from eval_set import eval_questions
from score import collection

def get_candidates(question, n=20):
    results = collection.query(query_texts=[question], n_results=n)
    texts=results["documents"][0]
    sections = [meta["section"] for meta in results["metadatas"][0]]
    return list(zip(sections, texts))


if __name__ == "__main__":
    q = eval_questions[0]
    print(f"Q1: {q['question']}\n")
    print(f"Expected: {q['answer_section']}\n")
    candidates = get_candidates(q["question"])
    for position, (section, text) in enumerate(candidates, start=1):
        print(f"{position:2}. [{section}] {text[:60]}")

