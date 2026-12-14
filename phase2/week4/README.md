# Phase 2 · Week 4 — Reranking

**Status:** the reranker is built and measured; pool depth, a hybrid pool, fusion depth and re-chunking
are measured. Next: the Friday write-ups (blog post and ADR).

## Goal
Add a second stage that reorders a small set of retrieved candidates more accurately than raw
vector similarity, and measure what it adds on the same eval set as Week 3.

## Concepts
- **Bi-encoder:** embeds the question and each chunk separately. Chunk vectors are computed once,
  so search scales, but each vector is a summary written before any question exists. It is good at
  finding candidates and weaker at ordering them.
- **Cross-encoder / reranker:** reads the question and a candidate together and judges relevance.
  It is sharper, but nothing can be precomputed, so it only runs on a small pool. The standard
  design is to retrieve a pool, then rerank it.
- **Pointwise vs listwise:** pointwise makes one call per candidate (cost grows with pool size).
  Listwise makes one call per question with all candidates in it. Listwise risks position bias,
  malformed output, and a limit on how much fits in one prompt.

## Files
| File | What it does |
|---|---|
| `candidates.py` | Vector top 20 chunks with their text (reuses Week 3's Chroma store via `sys.path`) |
| `kiro_wrapper.py` | LLM call through the CLI wrapper; test code sits under the `__main__` guard so importing it is safe |
| `rerank.py` | Listwise prompt, strict reply parser, fallback with a failure count, and the eval (recall, MRR, P@5) |
| `shuffle_test.py` | Position-bias test: original vs reversed candidate order, 2 runs each as a control |
| `depth_test.py` | Pool recall by depth (no LLM) |
| `rerank_depth.py` | Rerank at pool 5 and 10 against vector |
| `hybrid_pool.py` | Chunk-level hybrid pool vs vector pool, and fusion depth (no LLM) |
| `rechunk_test.py` | 150-character vs whole-section chunks in a separate week4 store (no LLM) |
| `RESULTS.md` | Metrics, per-question changes, consistency checks, Thursday tests and limits |

## Design decisions
- **The LLM is used as the reranker** instead of a downloaded cross-encoder model, because no model
  files are downloaded on this machine. It is the same idea, in a much larger model.
- **Listwise:** one call per question instead of 20, so an eval run costs 18 calls instead of 360.
- **Section names stay out of the prompt.** The eval scores by section name, so showing them would
  leak the answer key and make the comparison unfair.
- **Strict parsing:** a loose "find any list" parser could pick up the example list from the prompt.
  Failures fall back to the vector order and are counted, not hidden.
- **Same harness as Week 3:** the reranker returns section names like every other retriever.
  Each retriever runs once, and every metric is computed from those stored results.

## Results (18 questions)
| Retriever | recall@1 | recall@3 | recall@5 | MRR | P@5 (ceiling 0.57) |
|---|---|---|---|---|---|
| vector | 0.83 | 0.83 | 0.94 | 0.861 | 0.37 |
| rerank | 0.94 | 1.00 | 1.00 | 0.972 | 0.42 |

- **The reranker improved every metric.** It costs one LLM call per query, about 4 seconds each.
- **Results vary between runs:** recall@1 ranged from 0.94 to 1.00 over 4 runs.
- **No evidence of position bias** on the 3 questions tested.
- **Main limit:** the pool of 20 is 71% of this tiny corpus.

Full detail is in [`RESULTS.md`](RESULTS.md).

## Run it
Week 3's Chroma collection must already exist (`uv run python load_corpus.py` in `../week3`).
```
uv run python rerank.py        # vector vs rerank (18 LLM calls)
uv run python shuffle_test.py  # position-bias check (12 LLM calls)
```
