"""E05 offline reference, scoped to the supplied FeCl3 demonstration cases.

Run verify_e05.py from the parent folder for the independent cross-check.
This module neither edits the original repository nor calls a model or API.
"""
from decimal import Decimal as D, DecimalException, Context, InvalidOperation, Subnormal, localcontext
from functools import lru_cache
from pathlib import Path
import csv
import hashlib
import re

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "reference"
VERSION = "E05-20261223-v1.0.1"
D02 = "557c98b75443bb493de8d3d70150bb0a10aa14d35f42e2957264078f3d7d3648"
FACTOR_SHA = "2a389adea5f40fa972f1e1acd7baddfb87acd8c48200eef97a6980496de373a6"
INPUT_SHA = "9c6e563917b1e7511b17d919fd0f744acee7d98a500fbe5c1ae03f02faa82fb0"
OBS_SHA = "df1a24b5306da2edce8411b81eb4a8f37048884087e3076574306500a9c6a46a"


def read(path, digest=None):
    if digest and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Source hash mismatch: " + path.name)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or any(None in r or None in r.values() for r in rows):
        raise ValueError("Incomplete CSV: " + path.name)
    return rows


@lru_cache(maxsize=1)
def _tables():
    """Authoritative text fields of this reference release. The source files are hash-pinned."""
    factors = read(ROOT / "incopa_2023_factors.csv", FACTOR_SHA)
    obs = read(REF / "d02_e02.csv", OBS_SHA)
    cases = read(REF / "e05_inputs.csv", INPUT_SHA)
    return ({r["factor_id"]: r for r in factors}, {r["condition_id"]: r for r in obs},
            {r["case_id"]: (r["source_id"], r["site"]) for r in cases})


def _validate(case, factors, observations):
    # A direct call must enforce the same evidence as build(), including fields not used in arithmetic.
    canonical, original, provenance = _tables()
    if case.get("case_id") not in provenance or provenance[case["case_id"]] != (
            case.get("source_id"), case.get("site")):
        raise ValueError("Case, site or source does not match E05")
    if len(factors) != len(canonical) or len({f.get("factor_id") for f in factors}) != len(canonical):
        raise ValueError("Three distinct E05 routes required")
    if any(canonical.get(f.get("factor_id")) != f for f in factors):
        raise ValueError("Factor data or provenance conflicts with this release")
    if (len(observations) != len(original) or
            {r.get("condition_id") for r in observations} != set(original)):
        raise ValueError("Missing, duplicate or unknown observation")
    for r in observations:
        expected = original[r["condition_id"]]
        if r == expected:
            continue
        # Permit a missing dose for the hold test. Never replace it with a positive or zero value.
        if r.get("dose_actual_mg_L") in ("", None) and dict(
                r, dose_actual_mg_L=expected["dose_actual_mg_L"]) == expected:
            continue
        raise ValueError("Observation does not match the D02 and E02 extract")
    return list(canonical.values())


def number(x, positive=False):
    if x is None or (isinstance(x, str) and not x.strip()):
        return None
    token = str(x).strip()
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?", token):
        raise ValueError("Invalid numerical input")
    try:
        value = D(token)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid numerical input") from exc
    if not value.is_finite() or value < 0 or (positive and not value) or not (value.is_zero() or value.is_normal()):
        raise ValueError("Out-of-domain numerical input")
    return value if value else D(0)


def select(rows, site, raw, target):
    """30-minute observations only. Keep every exact tie."""
    if site not in ("Eonyang", "Gulhwa") or raw is None or target is None:
        raise ValueError("Confirm site, raw NTU and 30-minute target first")
    eligible = [r for r in rows if r["site"] == site and r["coagulant"] == "FeCl3"
                and r["ntu_30min"] and abs(D(r["initial_ntu"]) - raw) <= raw * D("0.30")]
    passed = [r for r in eligible if D(r["ntu_30min"]) <= target]

    def rank(r):
        return D(r["dose_actual_mg_L"]), D(r["ntu_30min"])

    if not passed:
        return len(eligible), 0, []
    if any(number(r["dose_actual_mg_L"]) is None for r in passed):
        return len(eligible), len(passed), []
    best = min(map(rank, passed))
    tied = sorted((r for r in passed if rank(r) == best), key=lambda r: r["condition_id"])
    return len(eligible), len(passed), tied


def amount(dose, flow):
    if dose is None or flow is None:
        return None
    return dose * flow / 1000


def manufacture(active_kg, factor):
    """kg CO2e for the same functional unit as active_kg, without a product dilution step."""
    if _tables()[0].get(factor.get("factor_id")) != factor:
        raise ValueError("Unverified manufacturing factor")
    with localcontext(Context(prec=36)) as ctx:
        ctx.traps[Subnormal] = True
        return active_kg * D(factor["g_co2e_per_mol_fe"]) / D(factor["g_active_fecl3_per_mol"])


def scenario(case, factors, observations):
    try:
        with localcontext(Context(prec=36)) as ctx:
            ctx.traps[Subnormal] = True
            ordered = _validate(case, factors, observations)
            return _scenario(case, ordered, observations)
    except (KeyError, DecimalException) as exc:
        raise ValueError("Incomplete input or decimal outside the reference range") from exc


def _scenario(c, factors, observations):
    if c["coagulant"] != "FeCl3" or c["dose_unit"] != "mg/L":
        raise ValueError("Confirm chemical and unit")
    if (c["assumption_status"], c["mass_basis"]) not in (
            ("scenario_only", "active_FeCl3_assumed"), ("observation_only", "")):
        raise ValueError("Mass basis unconfirmed or incompatible")
    base = number(c["baseline_mg_L"])
    q = number(c["flow_m3_day"], True)
    days = number(c["days_year"], True)
    frac = number(c["price_product_mass_fraction"], True)
    price = number(c["price_krw_kg_product"])
    grid = number(c["grid_kgCO2e_kWh"], True)
    monthly = number(c["household_month_kWh"], True)
    if (frac is not None and frac > 1) or (days is not None and (days > 366 or days != int(days))):
        raise ValueError("Invalid mass fraction or number of operating days")
    price_source = (c.get("price_source") or "").strip()
    if frac not in (None, D("0.38")) or price not in (None, D(300)):
        raise ValueError("P03 price basis mismatch")
    if (price_source not in ("", "P03_H_assumed") or grid not in (None, D("0.4173"))
            or monthly not in (None, D(280))):
        raise ValueError("Only the E05 reference sources are supported")
    raw, target = number(c["raw_ntu"]), number(c["target_30min_ntu"])
    eligible, passed, chosen = select(observations, c["site"], raw, target)
    pick = chosen[0] if chosen else None
    rec = number(pick["dose_actual_mg_L"]) if pick else None
    status = ("no_observations" if not eligible else "target_unmet" if not passed
              else "missing_recommended_dose" if rec is None else "observation_only"
              if not c["mass_basis"] else "missing_baseline" if base is None
              else "missing_flow" if q is None else "scenario_only")
    if c["site"] == "Gulhwa" and (c["mass_basis"] or any(
            v is not None for v in (base, q, days, frac, price, grid, monthly)) or price_source):
        raise ValueError("The E05 Gulhwa cases are observation-only")
    report = {
        "report_id": VERSION + "-" + c["case_id"], "case_id": c["case_id"],
        "user_inputs": {"source_id": c["source_id"], "site": c["site"], "coagulant": c["coagulant"],
                        "raw_ntu": raw, "target_30min_ntu": target, "dose_unit": c["dose_unit"],
                        "mass_basis": c["mass_basis"] or None, "baseline_mg_L": base,
                        "flow_m3_day": q, "days_year": days, "price_product_mass_fraction": frac,
                        "price_krw_kg_product": price, "price_source": price_source or None,
                        "grid_kgCO2e_kWh": grid, "household_month_kWh": monthly,
                        "assumption_status": c["assumption_status"]},
        "observed_or_predicted": {
            "selected_jar_dose_and_turbidity": "observed" if rec is not None else None,
            "baseline": "assumed" if base is not None else None,
            "active_mass_basis": "assumed" if c["mass_basis"] else None,
            "flow": "assumed" if q is not None else None,
            "days_year": "assumed" if days is not None else None,
            "purchase_price": "assumed" if price is not None and price_source else None,
            "household_month_kWh": "assumed" if monthly is not None else None},
        "eligible": eligible, "passed": passed, "status": status,
        "recommendation": None if rec is None else {
            "condition_ids": [r["condition_id"] for r in chosen],
            "dose_actual_mg_L": rec,
            "observations": [dict(source_row=int(r["source_row"]), dose_input_id=r["dose_input_id"],
                                  initial_ntu=D(r["initial_ntu"]), target_ph=D(r["target_ph"]),
                                  measured_ph=D(r["measured_ph"]), ntu_30min=D(r["ntu_30min"]),
                                  observation_note=r["observation_note"] or None) for r in chosen]},
        "energy_results": {"carbon_total_kgCO2e": None, "delta_carbon_kgCO2e": None,
                           "delta_energy_kWh": None, "comparison": None, "scenarios": []}}
    if status != "scenario_only":
        return report
    inputs_ok = price is not None and frac is not None and bool(price_source)
    mb, mr = amount(base, q), amount(rec, q)
    dm = amount(base - rec, q)
    direction = "decrease" if dm > 0 else "increase" if dm < 0 else "unchanged"

    def cost(m):
        return m * price / frac if inputs_ok else None

    def year_cost(m):
        return m * days * price / frac if inputs_ok and days is not None else None

    out = report["energy_results"]
    out["comparison"] = {
        "direction": direction, "active_kg_day": dm,
        "active_kg_year": dm * days if days is not None else None,
        "dose_reduction_pct": dm * 100 / mb if mb else None,
        "price_product_kg_day": dm / frac if frac is not None else None,
        "cost_krw_day": cost(dm), "cost_krw_year": year_cost(dm),
        "baseline_cost_krw_year": year_cost(mb), "recommended_cost_krw_year": year_cost(mr)}
    for f in factors:
        g = D(f["g_co2e_per_mol_fe"])
        mol = D(f["g_active_fecl3_per_mol"])

        def role(mass, role_name, ids):
            return dict(comparison_role=role_name, condition_ids=ids, active_kg_day=mass,
                        fe_kgCO2e_day=manufacture(mass, f),
                        fe_tCO2e_year=mass*g*days/(mol*1000) if days is not None else None)

        annual_t = dm*g*days/(mol*1000) if days is not None else None
        hh = (dm*g*days/(mol*grid*monthly*12)
              if None not in (days, grid, monthly) else None)
        out["scenarios"].append({
            "comparison_id": report["report_id"] + "-" + f["factor_id"],
            "factor_id": f["factor_id"], "source_id": f["source_id"],
            "manufacturing_route": f["manufacturing_route"], "source_url": f["source_url"],
            "source_location": f["page/table"], "publication_year": int(f["publication_year"]),
            "inventory_year": int(f["inventory_year"]), "mass_basis": f["mass_basis"],
            "factor_status": f["status"], "g_co2e_per_mol_fe": g, "g_active_fecl3_per_mol": mol,
            "factor_value": g/mol, "unit": f["unit"], "boundary": f["boundary"],
            "baseline": role(mb, "baseline", []),
            "recommended": role(mr, "recommended", report["recommendation"]["condition_ids"]),
            "comparison": {"fe_kgCO2e_day": manufacture(dm, f), "fe_tCO2e_year": annual_t,
                           "household_year_equivalent": hh}})
    return report


def build():
    factors = read(ROOT / "incopa_2023_factors.csv", FACTOR_SHA)
    observations = read(REF / "d02_e02.csv", OBS_SHA)
    cases = read(REF / "e05_inputs.csv", INPUT_SHA)
    return {
        "calc_version": VERSION, "kind": "E05_reference_only", "app_commit": None,
        "timestamp": None, "verification_status": "no_external_verification",
        "input_data_version": {"D02_sha256": D02, "E05_factors_sha256": FACTOR_SHA,
                               "D02_E02_extract_sha256": OBS_SHA, "E05_inputs_sha256": INPUT_SHA},
        "sources": {"case_id": "e05_inputs.csv", "condition_ids": "d02_e02.csv",
                    "factor_id": "../incopa_2023_factors.csv", "source_links": "../manifest.json"},
        "scope": "FeCl3 manufacture and product purchase cost scenarios where enabled. Baseline performance unverified.",
        "sign": "baseline minus recommended. Negative means increase.",
        "included_manufacturing_items": ["raw_materials", "inbound_transport", "manufacturing_energy",
                                         "other_manufacturing_impacts"],
        "comparison_units": {"active_kg_day": "kg active FeCl3/day", "active_kg_year": "kg active FeCl3/year",
                             "price_product_kg_day": "kg product/day","cost_krw_day": "KRW/day",
                             "cost_krw_year": "KRW/year", "fe_kgCO2e_day": "kg CO2e/day",
                             "fe_tCO2e_year": "t CO2e/year", "dose_reduction_pct": "%",
                             "household_year_equivalent": "four-person household-year emissions equivalent"},
        "missing_items": ["mixing_power", "pump_use_and_power", "acid_base_volumes",
                          "supplier_route_purity_hydration", "site_performance"],
        "excluded_items": ["product_delivery", "equipment_and_buildings", "sludge_and_downstream",
                           "direct_process_emissions", "model_inference"],
        "reports": [scenario(c, factors, observations) for c in cases]}
