# Week 4 Results: vector-only vs vector + LLM reranker

Corpus: public AWS Well-Architected sample (10 sections, 28 chunks), same as Week 3. Eval set: the same
18 questions, each anchored to one answer section. Scored with the same metric code as Week 3.

## Setup

- **Vector:** MiniLM (offline) + Chroma, top 5 chunks, mapped to section names.
- **Rerank:** vector top **20** chunks, then an LLM reorders them and the top 5 are kept.
  - **Listwise:** one LLM call per question. The prompt lists the 20 numbered passages and asks for the
    best 5 passage numbers as a JSON list.
  - **The prompt leaves out section names.** The eval scores by section name, so showing them would
    leak the answer key.
  - **The parser is strict.** Anything other than a JSON list of valid, unique passage numbers counts as
    a failure. A failed reply falls back to the vector order and is counted.
- **Why an LLM, not a cross-encoder:** the plan names a small cross-encoder model. I used an LLM through
  my CLI wrapper because I don't download model files on this machine. It is the same idea (the
  question and passages are read together), in a much larger model.

## Metrics (18 questions)

| Retriever | recall@1 | recall@3 | recall@5 | MRR | P@5 | P@5 vs ceiling |
|---|---|---|---|---|---|---|
| vector | 0.83 | 0.83 | 0.94 | 0.861 | 0.37 | 0.67 |
| rerank | 0.94 | 1.00 | 1.00 | 0.972 | 0.42 | 0.76 |
| ceiling | | | | | 0.57 | 1.00 |

- **The reranker improved every metric.** recall@1 went from 0.83 to 0.94 and MRR from 0.861 to 0.972.
- **Ceiling for P@5:** each section has only 2 or 3 chunks, so even a perfect retriever cannot fill 5
  slots with relevant chunks. The best P@5 is 0.60 for a 3-chunk section and 0.40 for a 2-chunk section
  (Q2, Q4, Q10), which averages to 0.57.
- **"P@5 vs ceiling":** each question's P@5 divided by its own best possible value, then averaged
  across the 18 questions.
- **Cost and latency:** 0 fallbacks across all runs. 18 LLM calls per eval run, about 4 seconds each
  (about 70 seconds in total). Vector search alone needs no LLM call.

## Per question (rank of the first correct section)

| Question | vector | rerank | Note |
|---|---|---|---|
| Q1 | 4 | 2 (1 in one run) | Fits two sections. The reranker put "Disaster Recovery Strategies" first, which is a reasonable answer. |
| Q11 | 4 | 1 | The answer was already in the vector top 5, so the gain is from reordering only. |
| Q13 | missed | 1 | The answer was at vector position 9. Rescued because the pool was 20 deep. |
| All others | 1 | 1 | No headroom. |

## Consistency checks

- **Run to run (same order):** across 4 runs, rerank recall@1 was 0.94, 1.00, 0.94 and 0.94. Only Q1
  changed, between rank 2 and rank 1. Vector results were identical in every run. P@5 also moved
  slightly between runs (0.41 and 0.42).
- **Position bias:** I ran Q1, Q11 and Q13 with the candidates in their original order and in reversed
  order, 2 runs each (12 calls). Every reply parsed.
  - Q11 and Q13 gave the same answer in all 4 runs.
  - **Q11 is the strongest test.** Its answer chunks moved from positions 4 and 5 to 17 and 16 when
    reversed, and they were still picked first every time.
  - **Q13 is a weak test.** Its answer chunks sit at positions 9 and 11 in vector order and 10 and 12
    when reversed, so reversing barely moves them.
  - Q1 changed in 1 of 4 runs, and it also changes without any reordering.
  - **Result:** no evidence of position bias on these 3 questions. That is not proof that it has none.

## What these numbers do and do not show

- **The recall@5 gain mixes two changes.** The pool went from 5 to 20 deep, and the ordering changed.
  For Q13, the deeper pool was necessary (with 5, the answer is not available) but not enough on its
  own (in vector order it would still sit at position 9).
- **The fairest same-pool evidence:** on the same 20 candidates, the reranker moved Q13's answer from
  position 9 to 1, Q11's from 4 to 1, and Q1's from 4 to 2.

## Limits

- **Ceiling effect:** the pool of 20 is 71% of the 28-chunk corpus, so the reranker reads most of the
  corpus. At real scale, a 20-chunk pool would be a tiny fraction, and this corpus cannot show how well
  the retriever narrows it down.
- **Small eval:** 18 questions, so one question moves a recall metric by about 0.06.
- **LLM variance:** results vary between runs, so report a range, not one figure. The CLI's "auto"
  setting picks the model, and different runs may use different models.
- **Chunk quality:** fixed 150-character chunks are often cut mid-word (for example "ctive.", "an
  outage."), which gives any reranker less to judge.
- **Thursday's tests** (pool depth, hybrid pool, fusion depth, re-chunking) are in the section below.

## Reading

The reranker helps when the right chunk is in the pool but ranked below a topically similar one (Q1,
Q11). It can also rescue answers that are deeper in the list, but only if the pool is deep enough
(Q13). Its costs are one LLM call per query, run-to-run variation, and dependence on an external
service.

## Thursday: pool depth, hybrid pool and chunk size

### Pool recall by depth (vector search, no LLM)
Pool recall is the share of questions whose answer section is anywhere in the top N, before any reranking.
It is the best a reranker can do at that N.

| N | 5 | 10 | 15 | 20 | 28 (whole corpus) |
|---|---|---|---|---|---|
| pool recall | 0.94 (misses Q13) | 1.00 | 1.00 | 1.00 | 1.00 |

### Rerank at different pool sizes (one run each at N = 5 and 10)
| | recall@1 | recall@3 | recall@5 | MRR | P@5 | Changed vs vector |
|---|---|---|---|---|---|---|
| vector (top 5) | 0.83 | 0.83 | 0.94 | 0.861 | 0.37 | |
| rerank, pool 5 | 0.89 | 0.94 | 0.94 | 0.917 | 0.37 | Q1 4 -> 2, Q11 4 -> 1 |
| rerank, pool 10 | 0.94 | 1.00 | 1.00 | 0.972 | 0.39 | + Q13 missed -> 1 |
| rerank, pool 20 (4 runs) | 0.94-1.00 | 1.00 | 1.00 | 0.972-1.000 | 0.41-0.42 | |

- **Pool 5 is the confound-free test.** The pool is exactly vector search's top 5, so only the order changed.
  The gain there (MRR 0.861 to 0.917) is the reranker's ordering alone.
- **Depth explains Q13.** Its answer is at vector position 9, so it can only be rescued once the pool
  is 9 or more.
- **P@5 cannot change at pool 5,** because reranking the same 5 chunks only reorders them.
- **Pool 10 matched pool 20** in 3 of 4 runs, at about half the passages per prompt.

### Vector pool vs chunk-level hybrid pool (pool recall, no LLM)
The hybrid pool fuses vector and BM25 chunk ids with RRF (k = 60, ties broken by vector order).

| N | vector | hybrid |
|---|---|---|
| 3 | 0.83 (misses Q1, Q11, Q13) | 0.89 (misses Q11, Q13) |
| 5 | 0.94 (misses Q13) | 0.94 (misses Q13) |
| 10 | 1.00 | 0.94 (misses Q13) |

- **Fusion depth** (how many chunks each retriever contributes) of 10, 15, 20 and 28, with the pool fixed
  at 10, gave hybrid 0.94 every time.
- **Why Q13 is lost:** BM25 scores every Disaster Recovery chunk 0 for this question, because no words
  are shared. At fusion depth 10, BM25-only chunks take pool slots, and the answer falls to fused
  position 15. At fusion depth 28 every chunk is in both lists. The answer's RRF value rises, but its
  position falls to 20, because its BM25 rank (25, from a score of 0) is an arbitrary tie order, not
  evidence.

### Re-chunking (vector only, no LLM)
| Chunking | Chunks | recall@1 | recall@3 | recall@5 | MRR | Q13 |
|---|---|---|---|---|---|---|
| 150 characters, overlap 30 | 28 | 0.83 | 0.83 | 0.94 | 0.861 | missed |
| 300 characters, no overlap (one chunk per section) | 10 | 0.72 | 0.89 | 1.00 | 0.833 | 2 |

- **Whole-section chunks fixed answers that small chunks had split:** Q1 4 -> 2, Q11 4 -> 2, Q13 missed -> 2.
- **They also blurred specific details:** Q3 1 -> 4, Q12 1 -> 4.
- **recall@5 = 1.00 is inflated,** because the top 5 is half of a 10-chunk corpus.
- **P@5 is not compared.** With one chunk per section, its ceiling drops to 0.20.

### Design reading (Thursday)
- **On this eval, a vector pool + reranker at N = 10-15 is the best option measured.**
  Use N = 10-15 rather than 9, to leave headroom for real questions whose answers sit deeper.
- **A fused hybrid pool can push out answers that only vector search found.** If keyword-heavy traffic
  needs BM25, send the union of the vector top N and the BM25 top N to the reranker. BM25 can then add
  chunks without displacing vector search's. The cost is a pool that varies from N to 2N, and more
  distractors.
- **No single chunk size suited both broad and specific questions here.** The standard pattern is
  small-to-big: match on small chunks, then give the LLM the parent section. That was not tested this week.
- **Limits:** one run per pool size at 5 and 10; an 18-question eval; a 28-chunk corpus.
