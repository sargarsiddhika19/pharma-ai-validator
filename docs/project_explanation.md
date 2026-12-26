# How a claim becomes a result

## Start with one worked example

C02 assigns a descriptor to the wrong component of a combination product. A simple keyword search can find both terms in the same label. The checker first matches the **ingredient, field and label version**. It then compares the controlled descriptors. The specific conflict produces Contradicted and a proposed source value. Different wording, such as a broader therapeutic category, remains Partial.

The educational examples use the [December 2025 US label](https://www.accessdata.fda.gov/drugsatfda_docs/label/2025/216793s001lbl.pdf#page=1), [original US approval record](https://www.accessdata.fda.gov/drugsatfda_docs/nda/2024/216793Orig1s000Approv.pdf#page=1) and [MAGNITUDE protocol](https://cdn.clinicaltrials.gov/large-docs/41/NCT03748641/Prot_000.pdf#page=1). The label is a historical reference. Check the relevant version for each deliverable. Clinical and indication wording in the CSV is abbreviated for structured comparison.

## Accepted scopes

| Entity | Field | Scope | Example submitted value |
|---|---|---|---|
| AKEEGA / niraparib | named_descriptor | US label 2025-12 | PARP inhibitor |
| AKEEGA / abiraterone acetate | mechanism | US label 2025-12 | CYP17 inhibition |
| AKEEGA | indication | US label 2025-12 | Copy the complete matching format from drug_reference.csv |
| AKEEGA | initial_us_date | US NDA216793 original | 2023-08-11 |
| AKEEGA | approval_year | US NDA216793 original | 2023 |
| NCT03748641 | design_phase | MAGNITUDE protocol amendment 6 | Phase 3 |
| NCT03748641 | trial_status | Registry 2026-11-03 | Active, not recruiting |
| Alpha | market_share | Demo US 2025 | 25% |
| Beta | sales | Demo US 2025 | 50 USD million |
| Market | total | Demo US 2025 | 100 USD million |
| Alpha | growth | Demo US 2023-2025 | 56.25% |
| Alpha | cagr | Demo US 2023-2025 | 25% |

## Live practice

For a quick online demo, use Input > Upload CSV and select `data/raw/live_examples.csv`. Import the rows and check them. This file includes deliberate mistakes. Enable online lookups and validate. Change C04's scope to **Registry latest** to fetch current phase information from [ClinicalTrials.gov](https://clinicaltrials.gov/study/NCT03748641). For current status also change the field to trial_status, and supply an appropriate current claim and value. Study status changes. A protocol design alone cannot confirm current recruitment. Combined phases stay together.

With live checks on, C03 uses the original approved submission from [Drugs@FDA via openFDA](https://open.fda.gov/apis/drug/drugsfda/). A matching product and application number are required. Supplements and listing effective dates cannot stand in for original approval.

To find candidate product text, change C01's scope to **Label lookup**. The [openFDA listing feed](https://open.fda.gov/apis/drug/label/) can differ from approved labeling. Check the approved PDF before confirming. To add new approved product evidence, enter reviewed records into the drug reference CSV with their own dated scope. Avoid using a generic search result as proof.

## Evidence and comparisons

- Tier 1 represents relevant primary records. Tier 2 represents cited research. Tier 3 commentary is a lead. An AI draft is never evidence. Numerical comparisons on dated reference rows accept one Tier 1 source or two agreeing Tier 2 sources with distinct origin IDs. Reprints of the same work share one ID. Conflicting reference values go to the reviewer.
- The sales example checks arithmetic on synthetic inputs. It cannot establish the truth of real sales, revenue or share. A commercial deployment needs authorized, reconciled market data. Share is 100 times part divided by total. Growth is 100 times the change divided by starting sales. CAGR uses the compound growth over the number of annual intervals. Round only at comparison time, to the stated precision.
- Verified means the structured value agrees. Contradicted is reserved for direct conflicts on supported fields. Partial covers missing context, alternative wording, conflicting data, unhandled fields and failed network calls. No source means no matching entry was found. XX means unknown. Preserve product, population, biomarker, units, time and disease state. Never equate mCRPC with mCSPC.
- Human decisions have separate meanings. Confirmed accepts the original. Corrected records a replacement. Rejected rejects the original. Unresolved leaves the row in the queue. Notes capture the reviewer's rationale. Input claims and initial statuses remain in the report.

## How to evaluate fairly

The first 20 labelled rows form a small practice set. The full 100 reuse formats, entities and reference facts. Never present these as independent real-world accuracy. Error detection uses correctly contradicted planted errors divided by all planted errors. False flags use flagged, supported examples divided by all supported examples. Evidence coverage counts matched rows with a source and locator. Review workload uses all initial exceptions divided by rows. In a separate end-to-end study, count missed facts and qualifiers against a human list, including claims the model failed to extract. Re-test whenever the model, prompts, evidence or rules change.
