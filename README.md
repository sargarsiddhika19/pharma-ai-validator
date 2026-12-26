# ClaimCheck for pharma with PowerPoint review

Check structured statements from pharmaceutical research drafts against dated source records or fictional sales data. Inspect the evidence and record a human decision. This is a single-user learning project for public practice text. Do not use patient information, proprietary material or credentials as input. A green result covers the structured field only. It does not validate the entire sentence or authorize medical or commercial use.

## PowerPoint upgrade

Extract this release to a fresh folder. Your old project and review history can stay where they are. Start the app as described below. Choose **PowerPoint > Try the 3-slide demo > Read slides**. Check the rows, tick the confirmation and click **Validate slides**. In **Reports**, create and download the annotated .pptx and the slide-level Excel workbook. For your own presentation choose **Upload presentation** instead. Read [the PowerPoint guide](docs/powerpoint.md) for the limitations and optional OCR, vision and legacy .ppt support.

## Quick start on Windows

1. Extract the ZIP to a short path such as `C:\Projects`. Open the extracted folder that contains `app.py`. Use Python 3.11 or 3.12.
2. Double-click **start_windows.bat**. It creates a local virtual environment, installs the requirements on the first run, then starts Streamlit. The first installation needs internet access. No API key is needed for the example.
3. Leave the terminal open while using the app. Open the local URL printed in the terminal if the browser does not open. Stop with Ctrl+C.

Alternatively, open the folder in VS Code and run these PowerShell commands. They work without activating the environment or changing PowerShell policy.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If Windows cannot find Python, try `py -3.12 -m venv .venv` and then the last two commands. On macOS or Linux use `python3 -m venv .venv` and replace the Windows path to Python with `.venv/bin/python`. Keep the app local. If a port is busy append `--server.port 8502` to the Streamlit command.

## Original sample data and text workflow

1. **Results** opens with 12 pre-structured examples. Expect 5 verified, 3 contradicted, 3 partial and 1 with no source. The seven exceptions need review. Open C02 and follow the label link. Look at the ingredient connected to the descriptor.
2. Select **Review this claim**. Choose Corrected, inspect the proposed value, enter a reviewer name and a source note, and save. The original comparison stays visible. To revisit a decision include matched and resolved claims.
3. Check C09. Sales of 25 out of 100 imply 25% share. The draft's 28% differs by 3 percentage points. C06 has no matching dataset. It stays unresolved.
4. In **Analytics**, inspect the fictional sales controls, the period changes and the regression examples. A change alert invites inspection. It does not prove an error.
5. In **Reports**, download the workbook. The three sheets are All claims, Review queue and Summary. See `reports/example_validation_report.xlsx` for an unreviewed example. Do this before starting another run. The current table lives in memory and resets on refresh. An event history remains in `data/processed/validation_log.csv` after validations and reviews. The preview is only logged when reviewed. Close this CSV in Excel before saving changes.
6. In **Input**, select Example rows. Edit both the sentence and the structured value in C04 from Phase 2 to Phase 3. Confirm the rows and validate. Only C04 should switch to Verified. Reload the examples to reset.

## Working with your own claims

Use the template in Input or `data/raw/sample_claims.csv`. Enter up to 100 rows with a unique ID per claim. Keep a copy of the original draft. Check the rows before starting the run. If you edit only the sentence, the structured comparison will not change.

| Column | Meaning |
|---|---|
| id | Unique reference within the run |
| claim | Original wording from the draft |
| entity | Product and ingredient, NCT ID, fictional brand or Market |
| field | A supported field selected in the editor |
| scope | Source version, approval action or market and date |
| value | The claimed value with units or qualifiers |
| complete | Y once the statement has all necessary context. N for review |

In **Paste draft**, offline mode creates one row per nonempty line. It can recognize an NCT number and phase. You supply other fields. Use `XX` for unknown values. Preparing a different input replaces the editor. The validation button uses only the rows currently displayed. Inputs for live checks and examples are in [the project guide](docs/project_explanation.md).

## Optional online functions

- Tick the live lookup box to send selected public identifiers to openFDA and ClinicalTrials.gov. Dated reference rows remain local. Use the scope formats described in Input. Network failures produce Partial with a retry reason. A completed lookup with no matching evidence gives No source. The live mode allows eight unique requests per run by default.
- For AI extraction, copy `.env.example` to `.env` and set `OPENAI_API_KEY`. Adjust `OPENAI_MODEL` to an available model that supports structured output. Restart the server. In Paste draft, enable AI and choose Prepare rows. The model receives the public draft and extraction instructions. Check every quoted span and qualifier, including any omitted claims.
- The optional wording button on Review sends the selected claim and supporting details to OpenAI. It only produces a note. All optional AI features may incur charges. Neither runs automatically. If unavailable, use the editor and source links. Never commit `.env`, local logs or reports. This package includes no credentials.

## Checks and documentation

Run in a second PowerShell terminal from this folder.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.evaluation
```

The 100 labelled examples are generated practice cases with repeated templates. They test the structured comparison rules. They do not measure how well a model processes unseen medical text. AI calls use simulated responses in tests. Use separate human annotations to assess extraction coverage.

- [Architecture and module map](docs/architecture.md)
- [Source formats, validation rules and worked examples](docs/project_explanation.md)
- [Interview guide](docs/interview_questions.md)
- [Original four-week learning plan](docs/Pharma_Claim_Checker_Plan.pdf). Its starter commands refer to the earlier exercise. Use this README for the full app.
