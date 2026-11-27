# FieldMind – Project Brief for IBM Bob (segment C-04, line A)

> Start IBM Bob in **Plan** mode with this file and the data folder. Review the plan, then switch to **Code** mode.

## 1. What we are building

FieldMind is an agentic AI prototype for **Track #1: Asset Management – reduce corrosion-related costs** (IBM SkillsBuild AI Experiential Learning Lab 2026).

**Approved concept:** an AI agent that supports inspection and maintenance decisions for **steel pipelines and process piping in oil & gas facilities** (transmission lines and plants). It validates inspection data from several sources, screens the likely damage mechanism, calculates corrosion rate and remaining life when the mechanism is wall loss, warns before the planned inspection, compares inspection / prevention / repair / replacement options with indicative cost, and drafts a maintenance request that is sent to SAP **only after the engineer approves**.

- **Core user:** asset integrity engineer. **Connected:** inspection team, corrosion and safety specialists (SCC, MIC, FFS), maintenance planners.
- **Case:** segment **C-04** (10 km) of line **A** (80 km) – 24-inch carbon-steel crude oil line. **All data is synthetic.**
- **Evidence:** three engineer interviews (corrosion – petrochemicals; maintenance – desalination; corrosion & inspection – industrial plant) and a safety engineer's review.
- **Never automatic:** SCC / MIC / RBI / FFS are specialist referral paths; FieldMind prepares evidence only.

## 2. Agents (2 agents + tools)

| Part | Type | Role | Tools |
|---|---|---|---|
| **Maintenance Decision Agent** | Agent (user-facing) | Talks to the engineer; calls the Condition Analysis Agent; checks maintenance contracts and warranty; compares options, cost and cost to the company; drafts the request; enforces the approval gate | `check_warranty`, `compare_options`, `draft_request`, `post_sap_mock` |
| **Condition Analysis Agent** | Agent (collaborator) | Validates sources (with probe fouling / drift / erosion hints); screens the damage mechanism; calculates rate and remaining life (Path A only); issues warnings; suggests the next inspection | `validate_sources`, `screen_mechanism`, `compute_rates`, `remaining_life`, `warning`, `suggest_next_inspection` |
| Knowledge | Tool | Reads scanned reports (OCR); maps facts to locations | `read_report`, `search_records` |
| Documentation | Tool | Inspection-report text and SAP draft | `build_report` |

## 3. Tools (Python)

```python
validate_sources(location_id) -> {"rates": {"UT": float, "ER": float, "coupon": float, "PIG": float|None}, "flags": [str], "trusted_rate": float}
screen_mechanism(location_id) -> {"path": "A_WALL_LOSS" | "B_CRACKING_OR_MIC" | "UNCLEAR", "notes": [str], "referral": str|None}
compute_rates(location_id) -> {"long_term_mm_yr": float, "short_term_mm_yr": float, "t_min_verified_mm": float, "last_date": str}
remaining_life(location_id) -> {"remaining_life_years": float|None, "reason_if_none": str|None}
warning(location_id) -> {"warning": bool, "years_to_inspection": float, "risk": "Low" | "Medium" | "High"}
compare_options(location_id) -> [{"option": "A".."D", "action": str, "cost_sar": int, "agent_view": str}]
draft_request(location_id, option) -> dict   # follows sap_request_mock.json
check_warranty(asset_id, as_of='') -> {"status": "active" | "expiring" | "expired" | "none", "covers_options": ["C", ...], "contractor": str, "end_date": str}
suggest_next_inspection(location_id) -> {"suggested_within_years": float|None, "basis": str}   # min(RBI interval, half life)
post_sap_mock(request_id, option, location_id, inspection_engineer, inspection_manager, operations_manager) -> dict   # refuses unless all 3 sign
```

## 4. Rules (team assumptions, to validate)

- **Validation:** compare UT, ER, coupon and PIG rates for the same location and period. A source differing by more than 25% from UT is flagged and not used until reviewed (demo assumption). A difference does **not** automatically mean a failed sensor or critical corrosion.
- **Mechanism first:** crack-like ILI indication or high-stress location → **Path B** (SCC / cracking): referral, **no remaining-life estimate**. Water drop-out without bacteria sampling → **MIC not excluded** → recommend sampling and prevention.
- **Path A only:** governing rate = max(long-term, short-term); remaining life = (verified minimum thickness − minimum required) ÷ governing rate.
- **Warning:** remaining life < years to next planned inspection.
- **Risk (simplified):** probability High if warning; consequence High for a 24-inch crude line → risk High.
- **Options:** A additional UT / PIG verification; B prevention (cleaning pig + inhibitor / biocide review); C local repair (sleeve); D segment replacement. Verify first when a source is flagged.
- **Next inspection:** the lower of the planned / RBI interval (4 years, assumed) and half the remaining life; confirmed by a specialist.
- **Warranty:** if an option is covered by an active (or expiring) contract, cost to the company = 0 and the work goes to the contractor as a claim; expiring within 6 months → prefer to act before it ends. A warranty never changes the engineering need.
- **Approval:** three levels – inspection engineer, inspection manager, maintenance/operations manager (digital signature).
- Every output lists its sources and dates.

## 5. Data files

| File | Content |
|---|---|
| `pipeline_asset.csv` | C-04 metadata, minimum required wall, next planned inspection |
| `inspection_locations.csv` | 12 locations along the line (KP) |
| `ut_grid_readings.csv` | UT grid 2018–2026 (4 clock × 3 axial points per survey) |
| `er_probe_readings.csv`, `probes.csv` | Weekly ER probe data and certificates |
| `coupon_results.csv` | Coupons; CP-07B reads 1.20 mm/yr with a handling note |
| `pig_ili_features.csv` | In-line inspection features; F-042 crack-like at KP 3.2 |
| `drone_survey_observations.csv` | Drone and FalconScan-style observations |
| `cui_sensor_readings.csv` | CUI sensor on the insulated section L-10 |
| `mechanism_indicators.csv` | Water drop-out, sampling, stress indicators |
| `maintenance_contracts.csv` | Synthetic warranties / service contracts: C-04 active (covers C), C-07 and T-03 expired, P-04 expiring, C-01 service contract (covers B) |
| `repair_options_costs.csv` | Options A–D with indicative (synthetic) cost |
| `expected_outcomes.json` | Expected results for testing |
| `sap_request_mock.json` | Mock maintenance request FM-2026-0147 |

## 6. Acceptance tests (hero flow = test 1)

1. **L-07 (hero):** coupon CP-07B flagged; UT 0.45 and ER 0.48 agree; Path A with MIC not excluded; remaining life ≈ 3.8 years < 4 years → warning, risk High; recommend A + B; request draft FM-2026-0147, 11,250 SAR, awaiting approval.
2. **L-03:** Path B (crack-like F-042) → referral; remaining life must be `None`.
3. **L-10:** CUI moisture rising + jacket damage → monitor / inspect; no warning.
4. `post_sap_mock` without all three approvals → refused.
4b. `suggest_next_inspection('L-07')` → ≈ 1.9 years.
4c. `check_warranty('C-04')` → active; option C company cost 0 SAR (claim to contractor); `check_warranty('C-07')` → expired; `check_warranty('P-04')` → expiring.
5. Every recommendation shows at least 2 sources with dates.

## 7. Build order

1. Plan mode: "Read BOB_PROJECT_BRIEF.md and the data folder. Propose a watsonx Orchestrate ADK project (agents/, tools/) and a step-by-step plan."
2. Code mode: tools + unit tests from section 6.
3. Agent YAMLs: `condition_analysis_agent` (tools) and `maintenance_decision_agent` (collaborator + tools + approval rule).
4. Import tools, then the Condition Analysis Agent, then the Maintenance Decision Agent; test with `orchestrate chat start`.
