# Phase 2 · Week 3 — Hybrid Search + Eval Harness

**Status:** build complete. Vector, BM25 and RRF hybrid are all measured. Fusion depth and reranking are next, in Week 4.

## Goal
Measure retrieval quality instead of eyeballing it. Build a fixed eval set, score a
vector-only retriever against it, add BM25 keyword search and a rank-fusion (RRF) hybrid,
and compare all three with the same metrics.

## Corpus
A small public sample of AWS Well-Architected Framework sections (10 sections, 28 chunks at
size=150 / overlap=30). Public data only.

## Files
| File | What it does |
|---|---|
| `corpus.json` | The 10 sections, kept separate from code so re-chunking is stable |
| `load_corpus.py` | Chunks the corpus, embeds with an offline MiniLM, loads a persistent Chroma collection |
| `eval_set.py` | 18 questions, each anchored to the *section* that answers it (not a chunk id) |
| `score.py` | Vector retriever + metrics: recall@1/3/5, MRR, and `evaluate(retriever)` |
| `bm25_search.py` | BM25 keyword retriever (`rank_bm25`, lower-case `[a-z0-9]+` tokenizer) |
| `hybrid_search.py` | RRF fusion: dedupe, score by rank, vector-first tie-break, hybrid retriever |
| `compare.py` | Per-question rank table and metrics for all three retrievers |
| `RESULTS.md` | The before/after table, per-question changes and limits |

## Design decisions
- Score against the section name, not chunk ids, so changing chunk size or overlap doesn't
  invalidate the eval.
- Every retriever returns a plain list of section names, so vector, BM25 and hybrid are
  scored identically by one `evaluate()` function.
- Questions are tagged by lexical difficulty: Z0 (shared keywords), Z1 (paraphrase, no shared
  words), Z2 (rare literal terms).
- BM25 scores and vector distances differ in scale and direction, so they can't be added.
  The hybrid fuses **ranks** with Reciprocal Rank Fusion: each list contributes `1 / (k + rank)`.
- Fixed before measuring (not tuned on the eval set): `k = 60`, dedupe each list first
  (best rank only), ties broken by the vector list's order.

## Results (18 questions)
| Retriever | recall@1 | recall@3 | recall@5 | MRR |
|---|---|---|---|---|
| vector | 0.83 | 0.83 | 0.94 | 0.861 |
| BM25 | 0.67 | 0.78 | 0.83 | 0.727 |
| hybrid (RRF) | 0.72 | 0.94 | 0.94 | 0.824 |

**Hybrid did not beat vector-only overall.** It improved recall@3, tied recall@5, and was
worse on recall@1 and MRR. RRF rewards agreement between retrievers: it helped when both lists
were partly right (Q1, Q11) and hurt when one retriever was right and the other confidently
wrong (Q10, Q12). Q13 is missed by all three, so it is a chunking or retrieval problem, not a
fusion problem. Full detail and limits are in [`RESULTS.md`](RESULTS.md).

> **Update (2026-12-02):** "not a fusion problem" only holds at a fusion depth of 5. Q13's answer is at
> vector positions 9 and 11 in the top 20, so deeper fusion may reach it. See the update at the end of `RESULTS.md`.

Caveat: with 18 questions, one question moves a metric by about 0.06.

## Run it
```
uv run python load_corpus.py   # build the Chroma collection
uv run python score.py         # vector-only baseline
uv run python compare.py       # vector vs BM25 vs hybrid
```
