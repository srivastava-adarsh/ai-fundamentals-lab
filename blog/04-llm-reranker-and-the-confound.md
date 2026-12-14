# I added an LLM reranker to my RAG retrieval. My first results table mixed two effects.

*Part of my "going under the hood of AI" series, on a small public sample of the [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html) (no proprietary data). Typed, run and debugged by me, with an AI assistant generating and explaining the code, while I learn.*

Reranking is often called the easiest quality win in RAG (retrieval-augmented generation). That usually means a small local cross-encoder model. I used an LLM instead, which costs a model call per query, so "easy" applies differently here. The numbers went up across the board. But the first results table mixed two different effects together, and I nearly credited the reranker with both.

In [post 3](https://srivastava-adarsh.hashnode.dev/hybrid-search-helped-at-top-3-and-hurt-at-top-1-on-my-rag-retrieval), hybrid search (keyword plus vector) helped at top-3 and hurt at top-1, and one question, Q13, was missed by every retriever. This post picks up from there.

## Terms used below

- **recall@k:** the share of questions where the correct section appears in the top k results.
- **MRR (mean reciprocal rank):** the average of 1/rank of the correct section. First place scores 1, second 0.5, a miss 0.
- **BM25:** a classic keyword-ranking formula.
- **RRF (Reciprocal Rank Fusion):** merges ranked lists by adding `1 / (60 + rank)` from each list.
- **Pointwise vs listwise reranking:** pointwise scores one passage per model call. Listwise ranks all the passages in one call.

With 18 questions, **one question moves recall@k by 0.056**. Keep that in mind when reading every table.

## Why vector search needs help with ordering

My vector search uses a bi-encoder. It embeds every chunk ahead of time and stores the vectors. At query time, only the question needs embedding, and an index finds the nearest stored vectors. It scales because the chunk vectors are precomputed.

The cost is that each chunk's vector is a summary written before any question exists. It finds roughly relevant chunks well, but it is weaker at putting the best one first. The right section was in the top 5 for 17 of 18 questions, but first for only 15.

A reranker reads the question and each candidate **together** and judges relevance directly. That judgement can't be precomputed, because it belongs to a question and passage pair. So a reranker runs only on a small pool: retrieve N candidates, rerank them, keep the top 5.

## The setup

- **Same corpus and eval as post 3:** 10 sections, 28 chunks, 18 questions, each labelled with its answer section.
- **Stage 1:** vector search (MiniLM embeddings in Chroma) returns a pool of candidate chunks.
- **Stage 2:** an LLM reranks the pool through a CLI wrapper.
  - **Why not a cross-encoder:** I don't download model files in my environment.
  - **The model is undisclosed:** the wrapper uses an "auto" setting, so the service picks the model and doesn't report which one. Treat the latency below (about 4 seconds per query) as indicative only. It may also vary between runs.
  - **Cost profile:** a small cross-encoder runs locally in milliseconds per passage. An LLM reranker costs a remote call per query, with more latency and a running cost.
- **Listwise, one call per question:** the prompt numbers the passages and asks for the best 5 numbers as a JSON list. Pointwise would cost 20 calls per question instead of 1.
- **Three safety choices:**
  - **No section names in the prompt.** My eval checks section names, so showing them would leak the answer key.
  - **A strict parser.** Anything other than a clean list of valid passage numbers counts as a failure. A loose "grab any list" parser could have picked up the example list in my own prompt.
  - **A counted fallback.** A failed reply falls back to vector order and is counted, not hidden. Across every run there were 0 fallbacks.

## The first result

| Retriever | recall@1 | recall@3 | recall@5 | MRR |
|---|---|---|---|---|
| Vector (top 5) | 0.83 | 0.83 | 0.94 | 0.861 |
| Vector top 20 + rerank (first of 4 runs) | 0.94 | 1.00 | 1.00 | 0.972 |

Every metric improved, and Q13, missed by everything in post 3, went to rank 1.

## The two effects

Two things changed between those rows, not one:

1. **Pool depth:** vector search's top 5 became its top 20.
2. **Ordering:** an LLM reranked the pool.

Q13's answer was at vector position **9**. With a pool of 5 it was never available. With a pool of 20 it was, and the reranker moved it to first. So the Q13 rescue needed both: depth made it possible, and the reranker's judgement made it happen. Crediting the whole gain to "reranking" would have been wrong. In experiments, two changes at once is called a confound.

To separate them, I ran the reranker with a pool of **5**, exactly vector search's own top 5. Now only the order can change. Each new row below is **one run**:

| Setup | Runs | recall@1 | recall@3 | recall@5 | MRR | Questions that moved |
|---|---|---|---|---|---|---|
| Vector alone | (deterministic) | 0.83 | 0.83 | 0.94 | 0.861 | |
| Rerank, pool 5 | 1 | 0.89 | 0.94 | 0.94 | 0.917 | Q1 4 -> 2, Q11 4 -> 1 |
| Rerank, pool 10 | 1 | 0.94 | 1.00 | 1.00 | 0.972 | + Q13 missed -> 1 |
| Rerank, pool 20 | 4 | 0.94-1.00 | 1.00 | 1.00 | 0.972-1.000 | |

- **Ordering: two questions.** recall@1 going from 0.83 to 0.89 is one question (Q11, which reaches rank 1). Q1 reaches rank 2, not rank 1, so it doesn't change recall@1. recall@3 going from 0.83 to 0.94 is both questions (Q1 and Q11).
- **Most of the MRR lift is Q11.** It moved from 4 to 1, adding 0.042, against 0.014 for Q1. Q1 is also my least stable question: at pool 20 it flips between rank 2 and rank 1 with nothing changed. So the honest claim is narrower than "ordering lifted MRR from 0.861 to 0.917". Reordering the same five chunks clearly fixed Q11, and probably helped Q1, on a single run.
- **Depth: one question.** Pool 10 adds Q13. Its answer sits at position 9, so a pool of 10 only just contains it.
- **Pool 10 vs pool 20:** pool 10's single run (0.94 / 1.00 / 1.00 / 0.972) exactly matches three of pool 20's four runs on all four metrics. The fourth run scored 1.00 / 1.00 / 1.00 / 1.000. Pool 10 does it at about half the prompt size. I'd set the pool at 10-15, not the exact 9 one question needed, because a setting tuned to the edge of an 18-question eval won't hold for real questions.

## Checking consistency

An LLM can give different answers to the same prompt, so I ran the pool-20 setup four times. recall@1 came out at 0.94, 1.00, 0.94 and 0.94, and the only question that changed was Q1. Vector search was identical every time. A single 0.94 -> 1.00 jump is inside that range, so one run can't prove an improvement.

Listwise reranking can also have **position bias**: favouring passages because of where they sit in the prompt. I reversed the candidate order for Q1, Q11 and Q13, and ran each order twice. The repeat is the control, because without it ordinary randomness looks like bias. The clearest case was Q11: its answer chunks moved from positions 4-5 to 16-17, and they were still picked first in all four runs. Q1 flipped once, but it also flips with no reordering. So I found no evidence of position bias on these three questions. That isn't proof there is none.

## Precision: fewer wasted chunks in the prompt

Precision@5 is the share of the 5 returned chunks that come from the correct section. It matters because all 5 go into the LLM's prompt, and irrelevant ones cost tokens and can mislead the answer. Each section here has only 2 or 3 chunks, so even a perfect retriever can't score 1.0.

| | Precision@5 | Best possible | Average share of each question's best |
|---|---|---|---|
| Vector (top 5) | 0.37 | 0.57 | 67% |
| Rerank, pool 20 (one run) | 0.42 | 0.57 | 76% |

The best possible is 3/5 = 0.60 for a 3-chunk section and 2/5 = 0.40 for a 2-chunk section. 15 of my questions are on 3-chunk sections and 3 are on 2-chunk sections: (15 × 0.60 + 3 × 0.40) / 18 = 0.57.

The last column divides each question's precision by its own best, then averages. That gives slightly different numbers from dividing the averages (0.37 / 0.57 = 65%, 0.42 / 0.57 = 74%), because the 2-chunk questions have a lower ceiling. Per question is the fairer measure, since the same raw score means more on a question with a lower ceiling.

The reranker sent more relevant chunks to the prompt, but only when its pool was bigger than 5. With a pool of 5 it can only reorder the same five chunks, so precision@5 stays exactly the same (0.37).

## Two things that didn't help

- **A hybrid pool.** I fused vector and BM25 chunk ids with RRF.
  - It helped at a pool of 3, but lost Q13 at a pool of 10.
  - BM25 scored every Disaster Recovery chunk 0, because the question shares no words with them, so BM25's own picks took the pool slots.
  - Making each list contribute more chunks pushed the answer further down. A rank produced by a zero score is just a tie order, not evidence, and RRF counts it anyway.
  - If I need BM25 later, I'll send the **union** of both lists to the reranker rather than a fused cut.
- **Bigger chunks.** I made each section one chunk.
  - It fixed answers that 150-character chunks had split (Q1, Q11, Q13).
  - It also blurred specific details: Q3 and Q12 dropped from first to fourth, and recall@1 fell from 0.83 to 0.72.
  - No single chunk size fit both kinds of question.

## Takeaways

- **Separate the effects before you credit a component.** My first table was true, and it mixed two causes. The clean test was a pool of 5, where only the ordering could change.
- **Measure the pool before you pay for reranking.** Pool recall (is the answer anywhere in the top N?) costs nothing to compute, and it caps what any reranker can do.
- **One run of an LLM component is an anecdote.** Report ranges over several runs, and know which questions flip.
- **The reranker can't fix what stage 1 drops.** If the vector index silently misses a chunk, nothing downstream recovers it. That needs its own check as the corpus grows.
- **These are small numbers.** 18 questions, 28 chunks, a pool that covers 36% (pool 10) to 71% (pool 20) of the corpus, and one to four runs per setting. They tell me what to test at scale, not what is true at scale.

## Next

The retrieval decision is recorded in [ADR 0001](https://github.com/srivastava-adarsh/ai-fundamentals-lab/blob/main/adr/0001-retrieval-pipeline.md) (an architecture decision record). Next I move to agents, starting with the ReAct loop built by hand: think, call a tool, observe, repeat.

*Code and full results: [github.com/srivastava-adarsh/ai-fundamentals-lab](https://github.com/srivastava-adarsh/ai-fundamentals-lab/tree/main/phase2/week4) ([RESULTS.md](https://github.com/srivastava-adarsh/ai-fundamentals-lab/blob/main/phase2/week4/RESULTS.md), [ADR 0001](https://github.com/srivastava-adarsh/ai-fundamentals-lab/blob/main/adr/0001-retrieval-pipeline.md)).*
