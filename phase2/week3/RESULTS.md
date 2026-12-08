  # Week 3 Results: vector vs BM25 vs hybrid (RRF)
  
  Corpus: public AWS Well-Architected sample (10 sections, 28 chunks). Eval set: 18 questions,
  each anchored to one answer section. Each retriever returns its top 5 chunks, mapped to section names.
  
  ## Metrics
  
  | Retriever | recall@1 | recall@3 | recall@5 | MRR   |
  |-----------|----------|----------|----------|-------|
  | vector    | 0.83     | 0.83     | 0.94     | 0.861 |
  | BM25      | 0.67     | 0.78     | 0.83     | 0.727 |
  | hybrid    | 0.72     | 0.94     | 0.94     | 0.824 |
  
  ## Finding
  
  Hybrid did NOT beat vector-only overall. It improved recall@3 (0.83 to 0.94), left recall@5
  unchanged (0.94), and was worse on recall@1 (0.83 to 0.72) and MRR (0.861 to 0.824).
  
  ## What changed, per question (vector rank to hybrid rank)
  
  - Better: Q1 (4 to 2), Q11 (4 to 2). Both retrievers agreed the section was plausible, so RRF lifted it.
  - Worse: Q10 (1 to 2), Q12 (1 to 3). Vector had the right section first. BM25 missed or ranked it low
    and put other sections in its list. Sections appearing in both lists out-scored a lone rank 1.
  - Unchanged: Q13 missed by every retriever. Fusion cannot fix an answer that neither list contains.
  - Q14-Q18 (exact-term questions) are rank 1 for all three, so there was no headroom to show BM25's benefit.
  
  ## Fixed in advance (not tuned on this eval set)
  
  RRF k = 60. Each list deduped first (best rank only). Ties broken by vector rank.
  
  ## Limits
  
  - 18 questions: one question moves a metric by about 0.06. These differences are small.
  - Fusion depth: each retriever contributes its top 5 chunks, which is fewer than 5 sections
    after dedupe. Tuning depth is deferred to Week 4 (plan: "Tune: top-k, rerank depth").
  - Q13 is a retrieval or chunking problem, not a fusion problem.
  - The tie-break prefers vector, which can hurt on keyword-heavy questions like Q1.
  
  ## Reading
  
  RRF rewards agreement between retrievers. It helps when both lists are partly right (Q1, Q11) and
  hurts when one retriever is right and the other is confidently wrong (Q10, Q12).

## Update (2026-12-02, from Week 4)

The line "Q13 is a retrieval or chunking problem, not a fusion problem" only holds when fusion
stops at the top 5. In Week 4, Q13's answer section turned up at vector positions 9 and 11
within the top 20, so fusing a deeper list could reach it. Whether it would actually rank it
higher is untested. Fusion depth is tested in Week 4 Thursday. Reading the two chunks also
suggests the answer is split across them (a chunking problem), so both causes may apply.
See [`../week4/RESULTS.md`](../week4/RESULTS.md).
