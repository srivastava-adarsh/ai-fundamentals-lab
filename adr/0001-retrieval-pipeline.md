# ADR 0001: Retrieval pipeline: vector pool + LLM reranker (not a fused hybrid pool)

- **Status:** Accepted (2026-12-02)
- **Context:** Phase 2, Weeks 3-4 of [ai-fundamentals-lab](../README.md)
- **Evidence:** [`phase2/week3/RESULTS.md`](../phase2/week3/RESULTS.md),
  [`phase2/week4/RESULTS.md`](../phase2/week4/RESULTS.md)

## Context

I am building the retrieval half of a RAG system, measured on a fixed public corpus: a sample of the AWS
Well-Architected Framework, 10 sections and 28 chunks of 150 characters. The eval set is 18 questions, each
labelled with the section that answers it. Some questions share keywords with their answer, some are
paraphrased with no shared words, and some use exact rare terms.

The retrieved chunks go into an LLM prompt, so two things matter:

- **Coverage:** the right chunk must be in what we send.
- **Ordering:** the best chunk should be near the top, which is what a top-1 display needs.

The plan for this week assumed the answer would be "hybrid search + rerank". This ADR records what the
measurements actually supported.

## Decision

1. **Stage 1:** vector search (MiniLM embeddings, HNSW index) returns a pool of **10-15 chunks**.
2. **Stage 2:** an LLM reranks the pool in one listwise call (the passages are numbered, and the LLM returns
   the best 5 as JSON) and the top 5 are kept.
   - Section names are kept out of the prompt.
   - A strict reply parser validates the LLM's output.
   - A failed reply falls back to the vector order and is counted.
3. **No fused hybrid pool.** If keyword-heavy traffic later needs BM25, add it as a **union**: send the vector
   top N plus the BM25 top N, with duplicates removed, to the reranker. Do not use an RRF-fused cut.

## Options considered

| Option | Result on this eval | Why not chosen / chosen |
|---|---|---|
| Vector only, top 5 | recall@1 0.83, MRR 0.861 | Finds answers but often ranks a topically similar chunk first |
| BM25 only | recall@1 0.67, MRR 0.727 | Misses paraphrased questions |
| Hybrid (RRF) as the final ranking | recall@1 0.72, MRR 0.824 | Agreement between retrievers outranked a correct answer that only one retriever found |
| **Vector pool 10 + LLM rerank** | **recall@1 0.94, recall@5 1.00, MRR 0.972** | **Chosen** |
| Vector pool 20 + LLM rerank | Same as pool 10 in 3 of 4 runs | About twice the prompt size for no measured gain |
| Fused hybrid pool 10 + rerank | Pool recall 0.94 vs 1.00 for vector | A paraphrased question's answer was pushed out of the pool |
| Bigger chunks (whole sections) | recall@1 0.72 vs 0.83 | Fixed split answers but blurred specific details |

## Evidence

- **The reranker's ordering gain is real.** With the pool equal to vector search's own top 5, so that only
  the order changes, MRR rose from 0.861 to 0.917.
- **A deeper pool adds coverage.** One paraphrased question's answer sat at vector position 9, and it was
  rescued only once the pool was 9 or more.
- **Pool recall** (is the answer anywhere in the pool?) was 0.94 at N = 5 and 1.00 from N = 10. This is
  measured without any LLM calls.
- **A fused hybrid pool lost that same question at N = 10, at every fusion depth (10, 15, 20, 28).**
  - BM25 scored the answer 0, because no words are shared, so BM25-only chunks took the pool slots.
  - Deeper fusion made it worse, because a rank produced by a zero BM25 score is an arbitrary tie order,
    not evidence.
- **No position bias was found.** The candidates were run in original and reversed order, twice each, as a
  control for randomness. The clearest case moved its answer from positions 4-5 to 16-17 and was still
  picked first.

## Consequences

**Positive:**
- The best quality measured on this eval.
- One LLM call per query.
- A pool of 10 keeps prompts small.
- A failure degrades gracefully to vector order instead of returning an error.

**Negative / costs:**
- About 4 seconds and one LLM call per query, plus dependence on an external LLM service.
- Results vary between runs: recall@1 was 0.94-1.00 over 4 identical runs. Report ranges, not single
  numbers.
- If the vector index misses a chunk, the reranker cannot recover it. The index's recall (approximate vs
  exact search on sample queries) needs monitoring as the corpus grows.

**Known limits of this decision:**
- An 18-question eval, where one question moves a metric by about 0.06.
- A 28-chunk corpus, so a pool of 20 is 71% of it.
- One run per pool size at 5 and 10.
- The CLI's "auto" model setting may vary the model between runs.

## Revisit when

- **Pool recall at N = 10 drops below 1.00** on a larger or real-traffic eval: raise N, or add BM25 as a union.
- **Traffic is dominated by exact terms** (IDs, error codes, product names): test the union pool.
- **The corpus grows to where a pool of 10-15 is a small fraction of it:** re-measure pool recall and index
  recall.
- **Latency or cost targets tighten:** compare a small local cross-encoder against the LLM reranker.
- **Specific and broad questions both matter:** test small-to-big (match on small chunks, send the parent
  section).
