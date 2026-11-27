"""FieldMind tools for segment C-04, line A (synthetic data).

Design rule for watsonx Orchestrate: no @tool calls another @tool.
All logic lives in private helpers (_name); each @tool is a thin, error-safe wrapper.

Import into watsonx Orchestrate:
    orchestrate tools import -k python -f tools/fieldmind_tools.py -p tools
The same functions run locally for testing (see test_tools.py).
Thresholds are team assumptions to be validated with engineers.
"""
from datetime import date
from statistics import mean

try:  # watsonx Orchestrate ADK
    from ibm_watsonx_orchestrate.agent_builder.tools import tool
except ImportError:  # local testing without the ADK
    def tool(*args, **kwargs):
        if args and callable(args[0]):
            return args[0]
        return lambda f: f

try:
    from c04_data import DATA
except ImportError:
    from .c04_data import DATA

CONFLICT_LIMIT = 0.25          # demo assumption, not approved
ASSET = DATA["asset"][0]
T_REQ = float(ASSET["min_required_wall_mm"])
INTERVAL_YEARS = float(ASSET.get("planned_inspection_interval_years", 4))
APPROVAL_LEVELS = ["inspection_engineer", "inspection_manager", "operations_manager"]
HERO = "L-07"


def _d(s):
    return date.fromisoformat(s)


def _surveys(location_id):
    """Minimum UT thickness per survey date, sorted by date."""
    by = {}
    for r in DATA["ut"]:
        if r["location_id"] == location_id:
            by.setdefault(r["inspection_date"], []).append(float(r["thickness_mm"]))
    return sorted((k, min(v)) for k, v in by.items())


def _norm(location_id):
    """Accepts 'L-07', 'l07', 'L7', 'C-04 L-07'; returns a valid location id or raises."""
    t = str(location_id or "").upper().replace(" ", "")
    if "L" not in t:
        raise ValueError(f"Please give an inspection location such as L-07, not a segment id (got '{location_id}')")
    t = t[t.rindex("L"):]
    digits = "".join(ch for ch in t if ch.isdigit())
    if not digits:
        raise ValueError(f"Please give an inspection location such as L-07 (got '{location_id}')")
    lid = f"L-{int(digits):02d}"
    _location(lid)
    return lid


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception as e:  # return the reason so the agent can explain it
        return {"error": f"{type(e).__name__}: {e}", "hint": "Use a location id such as L-07 (see list_locations)."}


def _location(location_id):
    for r in DATA["locations"]:
        if r["location_id"] == location_id:
            return r
    raise ValueError(f"Unknown location {location_id}")


# ---------------------------------------------------------------- helpers (no @tool)
def _list_locations():
    return [{"location_id": r["location_id"], "kp_in_segment_km": float(r["kp_in_segment_km"]), "description": r["description"]} for r in DATA["locations"]]


def _compute_rates(lid):
    s = _surveys(lid)
    (d0, t0), (dp, tp), (dl, tl) = s[0], s[-2], s[-1]
    lt = (t0 - tl) / ((_d(dl) - _d(d0)).days / 365.25)
    st = (tp - tl) / ((_d(dl) - _d(dp)).days / 365.25)
    return {"location_id": lid, "long_term_mm_yr": round(lt, 3), "short_term_mm_yr": round(st, 3),
            "current_thickness_mm": tl, "min_required_thickness_mm": T_REQ, "last_inspection_date": dl,
            "sources": [f"ut_grid_readings {lid} {d0}", f"ut_grid_readings {lid} {dp}", f"ut_grid_readings {lid} {dl}"]}


def _validate_sources(lid):
    r = _compute_rates(lid)
    ut = max(r["long_term_mm_yr"], r["short_term_mm_yr"])
    rates, flags = {"UT": round(ut, 3)}, []
    er = [float(x["corrosion_rate_mm_per_year"]) for x in DATA["er"] if x["location_id"] == lid]
    if er:
        rates["ER"] = round(mean(er[-12:]), 3)
        probe = next((p for p in DATA["probes"] if p["location_id"] == lid), None)
        if probe and _d(probe["certificate_expiry"]) < _d(r["last_inspection_date"]):
            flags.append(f"Probe {probe['probe_id']} certificate expired {probe['certificate_expiry']}")
    cps = sorted((c for c in DATA["coupons"] if c["location_id"] == lid), key=lambda c: c["retrieval_date"])
    if cps:
        c = cps[-1]
        rates["coupon"] = float(c["corrosion_rate_mm_per_year"])
        if c["handling_note"] != "OK":
            flags.append(f"Coupon {c['coupon_id']} note: {c['handling_note']}")
    for k, v in rates.items():
        if k != "UT" and ut > 0 and abs(v - ut) / ut > CONFLICT_LIMIT:
            flags.append(f"{k} rate {v} differs from UT {round(ut, 3)} by more than 25% - review measurement conditions; not used until checked")
    trusted = [v for k, v in rates.items() if k == "UT" or abs(v - ut) / ut <= CONFLICT_LIMIT]
    if flags:
        flags.append("Possible causes of a probe/coupon conflict: fouling, drift or erosion. Request a confirmatory manual UT (it covers a wider area).")
    return {"location_id": lid, "rates_mm_yr": rates, "flags": flags, "trusted_rate_mm_yr": round(max(trusted), 3),
            "note": "A difference between sources does not automatically mean a failed sensor or critical corrosion.",
            "sources": r["sources"] + ["er_probe_readings", "coupon_results"]}


def _screen_mechanism(lid):
    loc = _location(lid)
    notes, referral, path = [], None, "A_WALL_LOSS"
    for f in DATA["pig"]:
        if f["location_id"] == lid:
            notes.append(f"ILI {f['feature_id']}: {f['feature_type']} {f['clock_position']} {f['comment']}".strip())
            if "crack" in f["feature_type"].lower():
                path, referral = "B_CRACKING_OR_MIC", "Specialist review (SCC / FFS per API 579-1 / ASME FFS-1). No remaining-life estimate."
    m = next((x for x in DATA["mechanism"] if x["location_id"] == lid), None)
    if m:
        notes.append(m["indicator_summary"])
        if m["water_dropout_expected"] == "Yes" and m["bacteria_sampling"] == "Not sampled" and path == "A_WALL_LOSS":
            referral = "MIC not excluded: take bacteria samples; prevention first (cleaning pig, biocide / inhibitor review)."
    cui = [x for x in DATA["cui"] if x["location_id"] == lid]
    if cui:
        first, last = float(cui[0]["moisture_index_0_1"]), float(cui[-1]["moisture_index_0_1"])
        notes.append(f"CUI sensor moisture {first} -> {last}" + (" (rising)" if last - first > 0.1 else ""))
    for o in DATA["drone"]:
        if o["location_id"] == lid:
            notes.append(f"{o['system']}: {o['observation']} ({o['severity']})")
    return {"location_id": lid, "kp_in_segment_km": float(loc["kp_in_segment_km"]), "path": path, "referral": referral, "notes": notes}


def _remaining_life(lid):
    mech = _screen_mechanism(lid)
    if mech["path"] != "A_WALL_LOSS":
        return {"location_id": lid, "remaining_life_years": None,
                "reason_if_none": "Cracking path: remaining life from wall loss must not be used to rule out cracks."}
    r = _compute_rates(lid)
    rate = max(r["long_term_mm_yr"], r["short_term_mm_yr"])  # UT governs; ER / coupon only confirm
    rl = (r["current_thickness_mm"] - T_REQ) / rate if rate > 0 else 99.0
    return {"location_id": lid, "remaining_life_years": round(rl, 2), "governing_rate_mm_yr": round(rate, 3),
            "current_thickness_mm": r["current_thickness_mm"], "min_required_thickness_mm": T_REQ,
            "formula": f"({r['current_thickness_mm']} - {T_REQ}) / {round(rate, 3)}", "sources": r["sources"]}


def _warning(lid):
    rl = _remaining_life(lid)
    life = rl["remaining_life_years"]
    if life is None:
        return {"location_id": lid, "warning": True, "risk": "Refer to specialist", "inspection_interval_years": INTERVAL_YEARS,
                "remaining_life_years": None, "reason": rl["reason_if_none"]}
    warn = life < INTERVAL_YEARS
    risk = "High" if warn else ("Medium" if life < 2 * INTERVAL_YEARS else "Low")
    return {"location_id": lid, "warning": warn, "risk": risk, "remaining_life_years": life, "inspection_interval_years": INTERVAL_YEARS,
            "rule": "Warning when remaining life is shorter than the planned inspection interval (4 years, team assumption).",
            "risk_basis": "Simplified matrix: probability from life vs inspection interval x high consequence (24-inch crude line). Assumption."}


def _suggest_next_inspection(lid):
    rl = _remaining_life(lid)
    if rl["remaining_life_years"] is None:
        return {"location_id": lid, "suggested_within_years": None, "basis": "Cracking / MIC path: specialist sets the inspection plan."}
    half = rl["remaining_life_years"] / 2
    return {"location_id": lid, "suggested_within_years": round(min(INTERVAL_YEARS, half), 2), "remaining_life_years": rl["remaining_life_years"],
            "basis": f"min(planned/RBI interval {INTERVAL_YEARS} y, half remaining life {round(half, 2)} y) - API 580/581 practice; confirmed by a specialist"}


def _check_warranty(asset_id="C-04", as_of=""):
    today = date.fromisoformat(as_of) if as_of else date.today()
    aid = str(asset_id or "C-04").upper().strip()
    c = next((x for x in DATA["contracts"] if x["asset_id"] == aid), None)
    if not c:
        return {"asset_id": aid, "status": "none", "covers_options": []}
    days = (date.fromisoformat(c["end_date"]) - today).days
    status = "expired" if days < 0 else ("expiring" if days <= 183 else "active")
    return {"asset_id": aid, "contract_id": c["contract_id"], "kind": c["kind"], "contractor": c["contractor"], "scope": c["scope"],
            "covers_options": c["covers_options"].split(";"), "start_date": c["start_date"], "end_date": c["end_date"],
            "days_left": days, "status": status, "hint": "Prefer to act before the warranty ends." if status == "expiring" else None,
            "rule": "A warranty never changes the engineering need; it only changes who pays and who executes."}


def _compare_options(lid):
    w, v, m = _warning(lid), _validate_sources(lid), _screen_mechanism(lid)
    if m["path"] != "A_WALL_LOSS":
        view = {"A": "Recommended: verify with specialist inspection", "B": "Consider", "C": "After specialist review", "D": "After specialist review"}
    elif w["warning"]:
        view = {"A": "Recommended now" if v["flags"] else "Recommended", "B": "Recommended with A" if m["referral"] else "Consider",
                "C": "Decide after A", "D": "Not justified yet"}
    else:
        view = {"A": "At next planned inspection", "B": "Consider", "C": "Not needed", "D": "Not needed"}
    wc = _check_warranty("C-04")
    options = []
    for o in DATA["options"]:
        covered = wc["status"] in ("active", "expiring") and o["option"] in wc.get("covers_options", [])
        cost = int(o["indicative_cost_sar"])
        options.append({"option": o["option"], "action": o["action"], "cost_sar": cost,
                        "warranty_covered": covered, "company_cost_sar": 0 if covered else cost,
                        "claim_route": f"Warranty claim to {wc['contractor']} ({wc['contract_id']})" if covered else "Company-funded work order",
                        "lead_time_days": int(o["typical_lead_time_days"]), "agent_view": view[o["option"]], "basis": o["basis"]})
    return {"location_id": lid, "remaining_life_years": w.get("remaining_life_years"), "warning": w["warning"], "risk": w["risk"],
            "warranty_status": wc["status"], "options": options, "costs_note": "Indicative synthetic costs (SAR)."}


def _draft_request(lid, option):
    opt = next((o for o in DATA["options"] if o["option"] == str(option).upper().strip()[:1]), None)
    if not opt:
        raise ValueError("Option must be A, B, C or D")
    w, loc = _warning(lid), _location(lid)
    wc = _check_warranty("C-04")
    covered = wc["status"] in ("active", "expiring") and opt["option"] in wc.get("covers_options", [])
    return {"request_id": "FM-2026-0147", "asset": "C-04 (line A)", "location": f"{lid} (KP {loc['kp_in_segment_km']} in segment)",
            "action": opt["action"], "option": opt["option"], "estimated_cost_sar": int(opt["indicative_cost_sar"]),
            "warranty": {"contract_id": wc.get("contract_id"), "status": wc["status"], "covered": covered,
                         "company_cost_sar": 0 if covered else int(opt["indicative_cost_sar"])},
            "priority": "Engineering review" if w["warning"] else "Routine", "remaining_life_years": w.get("remaining_life_years"),
            "status": "Awaiting multi-level approval", "approvals_required": APPROVAL_LEVELS}


def _post_sap_mock(request_id, option, lid, inspection_engineer, inspection_manager, operations_manager):
    signed = {"inspection_engineer": inspection_engineer, "inspection_manager": inspection_manager, "operations_manager": operations_manager}
    missing = [k for k, v in signed.items() if not v or not str(v).strip()]
    if missing:
        return {"posted": False, "message": "Refused: approval is required before anything reaches SAP.", "missing_approvals": missing}
    d = _draft_request(lid, option)
    d.update({"approvals": {k: str(v).strip() for k, v in signed.items()}, "status": "Posted to SAP (simulated)"})
    return {"posted": True, "notification": d}


def _inspection_report(lid, option=""):
    """All facts for an inspection report, computed by the same helpers as the other tools (no numbers invented)."""
    loc, v, m = _location(lid), _validate_sources(lid), _screen_mechanism(lid)
    rl, w, nx = _remaining_life(lid), _warning(lid), _suggest_next_inspection(lid)
    co, wc = _compare_options(lid), _check_warranty("C-04")
    rec = [o for o in co["options"] if o["agent_view"].startswith("Recommended")]
    chosen = str(option or "").upper().strip()[:1] or (rec[0]["option"] if rec else "A")
    req = _draft_request(lid, chosen)
    return {
        "report_id": f"IR-C04-{lid}-DRAFT", "status": "DRAFT - requires engineer review and three-level approval",
        "data_notice": "Synthetic demonstration data. Indicative costs. SAP posting is simulated.",
        "asset": {"segment": "C-04", "line": "A", "location_id": lid, "kp_in_segment_km": float(loc["kp_in_segment_km"]),
                  "description": loc["description"], "nominal_wall_mm": ASSET.get("nominal_wall_mm"), "min_required_wall_mm": T_REQ},
        "data_validation": {"sources": v.get("sources"), "flags": v.get("flags")},
        "damage_mechanism": {"path": m.get("path"), "referral": m.get("referral")},
        "remaining_life": {"years": rl.get("remaining_life_years"), "formula": rl.get("formula"),
                           "governing_rate_mm_yr": rl.get("governing_rate_mm_yr"), "current_thickness_mm": rl.get("current_thickness_mm"),
                           "reason_if_none": rl.get("reason_if_none")},
        "risk": {"warning": w["warning"], "level": w["risk"], "inspection_interval_years": INTERVAL_YEARS},
        "next_inspection": {"within_years": nx.get("suggested_within_years"), "basis": nx.get("basis")},
        "options": [{k: o[k] for k in ("option", "action", "cost_sar", "company_cost_sar", "warranty_covered", "agent_view")} for o in co["options"]],
        "warranty": {"contract_id": wc.get("contract_id"), "status": wc["status"], "contractor": wc.get("contractor"), "end_date": wc.get("end_date")},
        "recommendation": {"option": chosen, "request": req},
        "approvals_required": APPROVAL_LEVELS,
        "references": ["API 570 (piping inspection)", "API 580/581 (risk-based inspection)", "API 579-1/ASME FFS-1 (fitness for service, specialist)"],
    }


# ---------------------------------------------------------------- tools (thin wrappers)
@tool
def list_locations() -> list:
    """Lists the inspection locations on segment C-04 (line A) with their position (km) in the segment."""
    return _list_locations()


@tool
def compute_rates(location_id: str) -> dict:
    """Long-term and short-term corrosion rates (mm/yr) from UT surveys, the current thickness and the minimum required thickness for one location (e.g. L-07)."""
    return _safe(lambda l: _compute_rates(_norm(l)), location_id)


@tool
def validate_sources(location_id: str) -> dict:
    """Compares UT, ER probe and coupon rates for one location (e.g. L-07) and flags sources that disagree with UT."""
    return _safe(lambda l: _validate_sources(_norm(l)), location_id)


@tool
def screen_mechanism(location_id: str) -> dict:
    """Screens the likely damage mechanism for one location (e.g. L-07): Path A (wall loss) or Path B (cracking / MIC) needing specialist referral."""
    return _safe(lambda l: _screen_mechanism(_norm(l)), location_id)


@tool
def remaining_life(location_id: str) -> dict:
    """Remaining life in years for one location (e.g. L-07): (current thickness - minimum required) / corrosion rate. Path A (wall loss) only; None for cracking."""
    return _safe(lambda l: _remaining_life(_norm(l)), location_id)


@tool
def warning(location_id: str) -> dict:
    """Warns if the remaining life of one location (e.g. L-07) is shorter than the 4-year planned inspection interval, with a simplified risk level."""
    return _safe(lambda l: _warning(_norm(l)), location_id)


@tool
def suggest_next_inspection(location_id: str) -> dict:
    """Suggests when to inspect one location (e.g. L-07) next: the lower of the planned/RBI interval and half the remaining life. A specialist confirms it."""
    return _safe(lambda l: _suggest_next_inspection(_norm(l)), location_id)


@tool
def check_warranty(asset_id: str = "C-04", as_of: str = "") -> dict:
    """Returns the maintenance contract / warranty of a segment (e.g. C-04): status (active, expiring within 6 months, expired, none), contractor and covered options (A-D).
    A warranty never changes the engineering need; it only changes who pays and who executes."""
    return _safe(_check_warranty, asset_id, as_of)


@tool
def compare_options(location_id: str = "L-07") -> dict:
    """Compares maintenance options A-D for one location (default L-07) with indicative cost in SAR, warranty coverage, cost to the company and the agent's view."""
    return _safe(lambda l: _compare_options(_norm(l) if l and "L" in str(l).upper() else HERO), location_id)


@tool
def draft_request(location_id: str, option: str) -> dict:
    """Drafts a maintenance request for one location (e.g. L-07) and one option (A, B, C or D). The draft is NOT sent to SAP."""
    return _safe(lambda l, o: _draft_request(_norm(l), o), location_id, option)


@tool
def post_sap_mock(request_id: str, option: str, location_id: str, inspection_engineer: str, inspection_manager: str, operations_manager: str) -> dict:
    """Simulates posting the request to SAP PM. Refuses unless all three approval levels have signed: inspection engineer, inspection manager, operations manager (names or IDs)."""
    return _safe(lambda *a: _post_sap_mock(a[0], a[1], _norm(a[2]), a[3], a[4], a[5]), request_id, option, location_id,
                 inspection_engineer, inspection_manager, operations_manager)


@tool
def inspection_report(location_id: str = "L-07", option: str = "") -> dict:
    """Collects every verified fact needed for a formal inspection report for one location (default L-07): asset, data validation, damage mechanism,
    remaining life with formula, risk, next inspection, options and costs, warranty, recommended option and draft request. Optional option A-D overrides the recommendation.
    The report is a DRAFT; nothing is sent to SAP."""
    return _safe(lambda l, o: _inspection_report(_norm(l) if l and "L" in str(l).upper() else HERO, o), location_id, option)
