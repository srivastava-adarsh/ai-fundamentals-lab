# Hybrid search helped at top-3 and hurt at top-1 on my RAG retrieval

*Part of my "going under the hood of AI" series. In [post 1](https://srivastava-adarsh.hashnode.dev/18-years-in-infrastructure-why-i-m-learning-ai-engineering-from-the-ground-up) I explained why I'm learning AI engineering from the ground up. In [post 2](https://srivastava-adarsh.hashnode.dev/pgvector-vs-chroma-what-an-infra-engineer-notices) I stood up pgvector and Chroma side by side. Here I use Chroma to test a common claim: that adding keyword search to vector search improves retrieval. All examples use a small public sample of the [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html). No proprietary data. Typed, run and debugged by me, with an AI assistant generating and explaining the code, while I learn. Code and full results: [github.com/srivastava-adarsh/ai-fundamentals-lab](https://github.com/srivastava-adarsh/ai-fundamentals-lab/tree/main/phase2/week3) (see [RESULTS.md](https://github.com/srivastava-adarsh/ai-fundamentals-lab/blob/main/phase2/week3/RESULTS.md)).*

The usual advice for RAG (retrieval-augmented generation) is to combine keyword search with vector search, because each catches what the other misses. I wanted to see that for myself, with numbers, so I built all three retrievers step by step and scored them on the same 18 questions.

The result is mixed. On my data, hybrid search was better at top-3, tied at top-5, and worse at top-1. It did not beat vector-only overall.

## The setup

- **Corpus:** 10 public sections, 28 chunks.
- **Eval set:** 18 questions, each tied to the one section that answers it. I wrote the questions from the section text. Fifteen are tagged in three groups of five: shared keywords (Z0), paraphrase with no shared words (Z1), and rare exact terms (Z2). The other three are untagged. Because I wrote the questions after reading the sections, some may favor keyword overlap, which is why I tagged them by difficulty. I scored against the section name, not a chunk id, so changing the chunking doesn't break the eval.
- **Retrievers:**
  - **Vector:** MiniLM embeddings in Chroma. I used Chroma because it's the quickest local store for this test. Post 2 covered the operational comparison with pgvector.
  - **BM25:** a classic keyword-ranking formula, via `rank_bm25`.
  - **Hybrid:** BM25 and vector combined with Reciprocal Rank Fusion (RRF), which I typed in and debugged step by step.
- **Results per retriever:** each retriever returns its top five chunks, which I map to section names.
- **Metrics:**
  - **recall@k** is the share of questions where the correct section appears in the top k results. Each question has one correct section, so this is a hit rate.
  - **MRR** (mean reciprocal rank) averages 1/rank of the correct section across questions. A first-place hit scores 1, second place 0.5, and so on. A miss scores 0, so misses are not hidden. It rewards putting the right answer near the top.

Every retriever returns the same thing: a list of section names, best first. That let one `evaluate()` function score all three, so any difference comes from the retrieval method and not the scoring.

## Why RRF fuses ranks

BM25 scores and vector distances can't be added. Their scales differ, and for one a bigger number is better while for the other a smaller number is better. RRF sidesteps this by using only rank. Each list gives a section `1 / (k + rank)` points, and the points add up.

I fixed k = 60, deduplicated each list first (keeping each section's best rank), and broke ties in favor of the vector list. I chose all of that before running the comparison, because tuning on the questions I score with would flatter the result. The settings are in `hybrid_search.py`.

One consequence matters later. With k = 60, rank differences are small. A section at rank 4 in both lists scores 2/64 ≈ 0.031. A section at rank 1 in only one list scores 1/61 ≈ 0.016. So appearing in both lists beats a lone first place.

## The result

| Retriever | recall@1 | recall@3 | recall@5 | MRR |
|---|---|---|---|---|
| Vector | 0.83 | 0.83 | 0.94 | 0.861 |
| BM25 | 0.67 | 0.78 | 0.83 | 0.727 |
| Hybrid (RRF) | 0.72 | 0.94 | 0.94 | 0.824 |

In question counts out of 18, hybrid gained two questions at recall@3 (17 vs 15), tied at recall@5 (17 vs 17), and lost two at recall@1 (13 vs 15). It also had a lower MRR.

These scores come from 18 questions, one embedding model (MiniLM), one small corpus and one fusion setting (k = 60). Don't read them as general results.

## What actually happened

RRF treats agreement between retrievers as evidence. That explains both directions. The four questions below account for the differences at recall@3 and recall@1.

| Question | Vector rank | BM25 rank | Hybrid rank | Effect |
|---|---|---|---|---|
| Q1: How do I recover my workload after a failure? | 4 | 1 | 2 | helped, compared with vector |
| Q11: How can I spot a break-in or something behaving oddly in my environment? | 4 | 4 | 2 | helped |
| Q10: How do I grow and shrink capacity on its own as traffic rises and falls? | 1 | 3 | 2 | hurt |
| Q12: How do I ship updates in tiny safe steps and treat running the system as software? | 1 | missed | 3 | hurt |

- **It helped on two questions where both lists were partly right.** In Q1, BM25 had the section first and vector had it fourth, so the hybrid beat vector but was worse than BM25 alone. In Q11, both ranked it fourth. Agreement lifted it to second place.
- **It hurt on two questions where vector had the right section first.** BM25 ranked it third in Q10 and missed it entirely in Q12, while listing other sections that vector also liked. Sections appearing in both lists outscored a lone rank 1. Two weak votes beat one strong vote, because k = 60 makes ranks count almost equally. Q10 to Q13 all sit in my paraphrase group, where the question shares almost no words with the answer. That is where BM25 has the least to match, and where a keyword list adds noise.
- **It couldn't help on Q13** ("What falls back the fastest versus cheapest when a whole region goes dark?"), which every retriever missed. Fusion can only reorder what is already in the lists. If the answer isn't there, there is nothing to promote.

## What I'd say about it

- **The right metric depends on how results are used.**
  - If you show one result, recall@1 matters, and hybrid loses.
  - If you pass the top 3 to an LLM, recall@3 matters, and hybrid wins by two questions. This is the one setting where it does.
  - If you pass the top 5, recall@5 matters, and hybrid ties, so the cheaper vector-only system wins.
- **18 questions is small.** One question moves any recall figure by about 0.06, so these differences are weak evidence. They tell me where to look, not what to conclude. Five of the 18 are paraphrase questions, which favor vector search by design.
- **My corpus is tiny.** There are only 10 sections, and a top-5 list covers up to half of them. Several chunks can come from the same section, so the real share is often lower. That compresses recall@5 and makes every retriever look good.
- **My exact-term questions couldn't show BM25's strength.** I included five of them (Q14 to Q18, the Z2 group), and all three retrievers ranked every one first. With no headroom, they couldn't show any benefit from BM25. Harder exact-term questions are what I need next.
- **Two lists is two systems.** Hybrid means two searches, two indexes and a merge step per question. That is the same trade-off I've made in other systems: every extra component adds operating cost, so it needs a benefit you can measure. In this experiment, the benefit shows up only at top-3.

## Next

Q13 is the interesting one. Next I'll test whether a reranker over a deeper candidate pool helps with it. I don't know yet whether it will. That test also lets me look at the question I deferred here: how many results from each retriever to feed into the fusion.
