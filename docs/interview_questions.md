# Interview and demo guide

## Short introduction

I built a Python and Streamlit prototype to check pharma research drafts. A reviewer confirms extracted claims. Python routes product facts, study details and market calculations to different evidence checks. The report preserves both the initial comparison and the human correction. My examples use public records and fictional sales.

## Two-minute demo

1. Show the 12 example rows. Open C02 and follow the approved label link. Explain why matching a drug name and a keyword alone misses ingredient confusion.
2. Inspect C09 and reconstruct 25 divided by 100. Contrast it with C06, where no dataset is available.
3. Correct one claim in Review. Show the original and final decision side by side in the downloaded workbook.
4. Open Analytics and explain how the regression checks differ from human scoring of extraction.

## Likely questions

**Why use a model?** It can split unstructured text into rows. A person checks the split. Model wording suggestions cannot change the comparison decision.

**Why exclude an unrestricted agent?** A small set of fields has known destinations. A deterministic router is easier to debug, explain and test. There is no vector database or autonomous planning loop.

**How do you handle hallucinations?** Require verbatim quote spans, preserve scope, display provenance and send unclear comparisons to a reviewer. A quote check alone cannot establish that the model extracted every fact correctly.

**What happens if a source is unavailable?** A failed call triggers Partial and a retry message. A successful search with no matching record gives No source.

**What would change for real clients?** Validate the use case with domain experts, separate tenants, secure data and credentials, version the evidence, control access, preserve immutable history and test with independent labelled content. The prototype is designed for local learning.

**How should I describe performance?** State the sample size and types of examples. Report each measured metric separately. Do not present an aspirational target, a synthetic test score or an unmeasured time saving as client impact.

## Why keep slide locations separate from AI output?

A quote can appear twice in a deck. The application assigns a block ID to each source location before extraction. It accepts a model quote only when it appears in that block. The original slide and shape IDs come from the parser. That lets me point reviewers to the right slide, keep an Excel record and mark a separate copy of the deck.
