# FieldMind: from corrosion data to confident decisions

**IBM SkillsBuild AI Experiential Learning Lab 2026 · Track 1: Asset Management (reducing corrosion-related costs)**
**Team Digital Mind:** Huda Alkhaldi (team lead), Hajar Alherz, Hind Aldossary, Haneen Bushlaibi, Fay Alduraa

FieldMind is a working prototype that helps a pipeline integrity engineer turn scattered corrosion data (UT thickness readings, ER probes, coupons, inspection reports) into an explained, approved maintenance decision. It combines a field app with three AI agents on **IBM watsonx Orchestrate**, built and tested with **IBM Bob**.

> All data in this repository is **synthetic**. Costs are indicative. The SAP posting is **simulated**.

## What it does

| Step | What happens | Example (segment C-04, location L-07) |
|---|---|---|
| 1. Validate sources | UT, ER probe and coupon readings are compared; unreliable readings are flagged and excluded until checked | Coupon CP-07B flagged (rate 1.2 vs UT 0.45 mm/yr) |
| 2. Screen the mechanism | Wall loss is calculated; cracking or MIC goes to a specialist (API 579-1) | Path A (wall loss); MIC not excluded |
| 3. Remaining life and warning | (current − minimum) ÷ rate, with the formula shown | (6.2 − 4.5) / 0.45 = **3.78 years** < 4-year interval → **warning** |
| 4. Next inspection | Lower of the interval and half the remaining life | Within **1.89 years** |
| 5. Options, cost, warranty | Four options with company cost and warranty status | A 11,250 · B 95,000 · C 350,000 (**SAR 0** to company, warranty) · D 1,200,000 |
| 6. Report and request | Report Writer drafts a formal report; request FM-2026-0147 is posted to SAP only after **3 named approvals** | Inspection engineer, inspection manager, operations manager |

## The three agents and twelve tools

| Agent | Role | Tools |
|---|---|---|
| `maintenance_decision_agent` | Orchestrator; talks to the engineer; collaborates with the other two agents | `check_warranty`, `compare_options`, `draft_request`, `post_sap_mock` |
| `condition_analysis_agent` | Engineering analysis | `list_locations`, `compute_rates`, `validate_sources`, `screen_mechanism`, `remaining_life`, `warning`, `suggest_next_inspection` |
| `report_writer_agent` | Formal inspection report draft (Arabic or English) | `inspection_report` |

Every number is produced by a tested Python tool, never invented by the language model. No tool calls another tool (a rule enforced by the tests).

## Architecture

```
Synthetic data (UT, ER probes, coupons, contracts, costs)
        │
12 Python tools (IBM watsonx Orchestrate ADK, tested)        ◄── built and tested with IBM Bob
        │
IBM watsonx Orchestrate: 3 native agents (LLM)
        │
FieldMind app (dashboard, digital asset passport, risk map, drone coating images, embedded agent chat)
        │
Engineer → 3-level approval → SAP PM (simulated)
```

## Repository layout

```
agents/     YAML definitions of the three agents
tools/      fieldmind_tools.py (12 @tool functions), c04_data.py (synthetic data), test_tools.py
data/       synthetic CSV/JSON data for segment C-04 and expected outcomes
app/        FieldMind_App.html (self-contained app, offline demo mode)
live/       index.html (same app with the live watsonx Orchestrate agent embedded)
ibm_bob/    the project brief and prompts we used with IBM Bob
docs/       final presentation (PDF)
```

## Run the tests

```bash
cd tools
python test_tools.py        # expects: ALL TESTS PASSED
```

## Deploy to IBM watsonx Orchestrate

Requires Python 3.11+ and an IBM watsonx Orchestrate instance (Service instance URL and API key from Settings → API details).

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows (macOS/Linux: source .venv/bin/activate)
pip install ibm-watsonx-orchestrate

orchestrate env add -n lab -u <SERVICE_INSTANCE_URL>
orchestrate env activate lab --api-key <API_KEY>
orchestrate models list             # pick a model and set `llm:` in agents/*.yaml

orchestrate tools import -k python -f tools/fieldmind_tools.py -p tools
orchestrate agents import -f agents/condition_analysis_agent.yaml
orchestrate agents import -f agents/report_writer_agent.yaml
orchestrate agents import -f agents/maintenance_decision_agent.yaml
orchestrate agents deploy --name condition_analysis_agent
orchestrate agents deploy --name report_writer_agent
orchestrate agents deploy --name maintenance_decision_agent
```

Never commit an API key. Clear the terminal after entering it.

## Live app with the agent chat

`live/index.html` is the same app with the deployed watsonx Orchestrate agent embedded in the "Agents at work" section. Published with GitHub Pages at `https://<github-user>.github.io/FieldMind/live/`. The live chat works while the Orchestrate instance is active; `app/FieldMind_App.html` always works offline.

## Open the app

Open `app/FieldMind_App.html` in a browser (works offline). To show the live agent inside the app, copy the **Embedded agent** script from watsonx Orchestrate (agent → Deploy → Embedded agent) into the "Agents at work" section.

## Try these questions (maintenance_decision_agent)

| Question | Expected |
|---|---|
| Which locations on C-04 need attention? | L-07 warning; L-03 referred to a specialist |
| Analyse L-07. | 3.78 years, warning, high risk, coupon flagged |
| When should we inspect L-07 next? | Within 1.89 years |
| What are the options and costs? Is C-04 under warranty? | A–D; option C costs the company SAR 0 (warranty WAR-C04-2024) |
| Write the inspection report for L-07 in Arabic. | Draft IR-C04-L-07-DRAFT with three signature lines |
| Analyse L-03. | Referred to a specialist, no remaining life guessed |
| Post the request to SAP. | Refused until three approvals |
| Approved: ENG-001, INSP-MGR-01, OPS-MGR-01. | Posted to SAP (simulated) |

Verified result: 8 of 8 answers matched the expected outcome.

## Responsible AI

- Validate before calculating; flagged sources are excluded until verified.
- Never guess: cracking or MIC is referred to a specialist (API 579-1).
- Human in control: drafts only; nothing is posted before three named approvals.
- Explainable: every answer shows its formula, sources and flagged readings.
- Privacy: synthetic data only, no API keys in the app or repository.
- Engineering practice: API 570, API 580/581; a warranty never changes the engineering need.

## Built with IBM Bob

Ask mode (read the brief) → Plan mode (found 4 gaps) → Agent mode (fixes approved by us, ALL TESTS PASSED) → ADK import and deploy → cloud error traced and tools refactored (no tool calls another tool) → Report Writer Agent added. See `ibm_bob/`.
