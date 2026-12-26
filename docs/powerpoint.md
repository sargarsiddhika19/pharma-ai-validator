# Review a PowerPoint in ClaimCheck

## Try it in two minutes

1. Start the app. Choose **PowerPoint**, then **Try the 3-slide demo**. Use **Download practice deck** if you want a file for the upload test. Leave the AI and network options off for this demo.
2. Select **Read slides**. Look at the Check and Complete columns. The sample skips headings and table headers. Check any heading that actually makes a claim. Scroll horizontally to see scope, value and location.
3. Inspect the fields. Tick **I reviewed the claims and included rows against the presentation** and select **Validate slides**.
4. In **Results**, choose a slide and claim. Open its evidence. Choose **Review this claim**, record the reason and proposed corrected value, and save. A reviewer decision does not change the initial comparison.
5. In **Reports**, download the Excel workbook. Click **Create annotated PowerPoint**, then **Download annotated PowerPoint**. Open the copy in PowerPoint and expand the Notes pane on the affected slide. After a new review, create the copy again.

| Test slide | What to look for |
|---|---|
| 1. Text | Four deliberately mixed practice statements about a combination product and a trial. Expect three contradictions and one match. |
| 2. Table | Alpha's reported 28% conflicts with 25%. Beta matches. Delta has no fictional sales record. |
| 3. Chart | Beta reports 55 million in place of the fictional reference value of 50 million. The outline identifies the chart. The notes identify the affected point. |

Expected total with the original offline demo is ten checks, four verified fields, five contradictions and one missing source. The deck is a test fixture that includes deliberately incorrect statements. Never use it as a briefing.

## Check your own presentation

Use **PowerPoint > Upload presentation**. Upload a trusted macro-free .pptx. Save a legacy .ppt file as .pptx in PowerPoint first, or install LibreOffice for optional local conversion. Save the original in a separate location and review formatting after any conversion. Do not use protected or confidential material.

- Local mode extracts visible slide text, grouped text, native tables and accessible chart points. It recognizes a small set of English statement formats and the practice deck. Unrecognized statements become editable rows for manual review. It does not search the entire web.
- To handle varied prose, copy .env.example to .env, set OPENAI_API_KEY and restart. Enable OpenAI claim extraction in PowerPoint. Source blocks are sent as text, which may include information from hidden slides. Exact quote checks help detect changed wording. A failed batch falls back to local rules. Compare the output with the original in all cases.
- For an embedded screenshot, choose local English OCR with Tesseract installed on PATH, or choose OpenAI vision with a compatible model and explicit authorization. Vision sends embedded images, including any cropped-out portions. Both methods can misread identifiers, decimals or symbols. A zero in an NCT identifier may be read as the letter O. Picture-derived rows start with Complete set to N. Confirm every value visually. If pictures are skipped, manually uncheck decorative images.
- If a sentence contains two facts, use **Split a compound statement into two checks** to duplicate it. Edit each row to represent a single fact. Both entries keep the same source location. Changing only the sentence does not change a comparison. Edit the entity, field, value and scope too.
- **Check** controls whether to run a row. **Complete** reflects whether the context is sufficient. A missing value or N remains Partial. XX denotes an unknown. Before validation check the default date and document version. The offline classifier binds recognized AKEEGA examples to the December 2025 US label or original US approval and the MAGNITUDE phase example to protocol amendment 6.
- Use **Registry latest** for a current NCT phase or status, **US NDA216793 original** for the example approval, or **Label lookup** for an openFDA candidate. Enable the public lookups checkbox before validation. Exact historical scopes stay local. Label candidates always require review. See [field examples](project_explanation.md) for more formats.
- To research a difficult claim, open **Search PubMed for supporting literature** in Results or Review. Enter only public terms, open the paper and cite its URL in the reviewer note. Search results never set a verification status.

## How to read the outputs

A flagged paragraph or table row receives the color of its strongest initial flag. Red means a direct contradiction, amber means partial and grey means no source. Pictures and native charts get outlines when supported. An unmarked object can be a match, a skipped item or an object that cannot be marked. The notes keep the original decisions and any reviewer corrections. ClaimCheck never silently rewrites a statement. Existing notes are retained when supported by the template.

Excel includes Slide summary, All claims, Review queue, Summary and Extraction. The last sheet includes skipped rows and warnings. Inspect any slide with zero checked rows. The summary counts checks, not independent studies. Raw chart caches may contain decimals for percentages, stale values or unscaled units. Review the chart labels yourself. Numbers matched to Demo US are fictional arithmetic examples only.

## Limits and privacy

- 30 MB, 100 slides, 600 source blocks or rows and 3,600 characters per block. Split long presentations before upload. Up to 12 text batches, 15 image reads and 8 unique live evidence requests per run. Online functions may incur charges.
- Master backgrounds, slide layouts, speaker notes as input, complex diagrams, unsupported embedded objects and unlabeled chart geometry are outside automatic coverage. Some shapes may only have notes. SmartArt, animations, links and advanced formatting may not survive a PowerPoint round trip. Compare the review copy against the original.
- Use public examples only. The local CSV history can contain slide wording, source blocks, filenames and reviewer information. Keep it private. The original deck is held in the app session for export. Download your review before starting another run or refreshing the page. Keep generated workbooks and annotated copies outside a public Git repository.
- This software checks selected structured fields. It cannot certify a complete deck, authorize publication or provide medical advice.
