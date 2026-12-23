"""Verify the handoff, with no package installation, network or file writes."""
from decimal import Decimal as D, localcontext, ROUND_HALF_UP, Context
from fractions import Fraction as Q
from pathlib import Path
import argparse
import csv
import hashlib
import json
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
REF = ROOT / "reference"
VERSION = "E05-20261223-v1.0.1"
ROUTES = {"INC23_MSP": 47, "INC23_SP": 47, "INC23_M": 57}
FILES = {"e05_handoff.md", "incopa_2023_factors.csv", "e05_checks.csv", "verify_e05.py",
         "reference/e05_reference.py", "reference/e05_inputs.csv", "reference/d02_e02.csv",
         "reference/e05_results.json", "reference/poster_comparison.csv"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        require(rows and len(reader.fieldnames) == len(set(reader.fieldnames)), path.name)
        require(all(None not in r and None not in r.values() for r in rows), "CSV shape: " + path.name)
        return rows


def number(q):
    if q is None:
        return None
    with localcontext() as ctx:
        ctx.prec = 36
        return D(q.numerator) / D(q.denominator)


def show(v):
    return "null" if v is None else format(v, "f") if isinstance(v, D) else str(v)


def inspect_results(ref):
    """The saved Decimal results are tested against independent rational arithmetic."""
    checks = []

    def check(case, item, expected, actual, unit="", route=""):
        if isinstance(expected, Q):
            expected = number(expected)
        require(expected == actual, f"{case} {item} {route}: {actual} != {expected}")
        checks.append(dict(check_id=f"E05-{len(checks)+1:03}", case_id=case, route_id=route,
                           metric=item, unit=unit, expected=show(expected),
                           calculated=show(actual), result="PASS"))

    factors = read(ROOT / "incopa_2023_factors.csv")
    obs = read(REF / "d02_e02.csv")
    cases = read(REF / "e05_inputs.csv")
    results = json.loads((REF / "e05_results.json").read_text(encoding="utf-8"), parse_float=D)
    require(results["calc_version"] == ref.VERSION == VERSION, "Version mismatch")
    require(results == ref.build(), "Saved reports differ from fresh calculations")
    require(len(factors) == 3 and [f["route_id"] for f in factors] == list(ROUTES), "Route IDs")
    for f in factors:
        fid = f["route_id"]
        require(f["factor_id"] == fid and f["source_id"] == "INCOPA_LCA_2023"
                and f["source_url"].endswith(".pdf#page=3") and "Table 2" in f["page/table"]
                and f["publication_year"] == "2023" and f["inventory_year"] == "2022"
                and f["boundary"] == "cradle-to-gate" and f["mass_basis"] == "active_FeCl3"
                and D(f["literature_fecl3_mass_fraction"]) == D("0.40")
                and D(f["literature_fe_mass_fraction"]) == D("0.138"), "Source or units: " + fid)
        check("E01", "Figure 1", ROUTES[fid], int(f["g_co2e_per_mol_fe"]), "g CO2e/mol Fe", fid)
        check("E01", "factor_value", Q(ROUTES[fid]*10, 1622), D(f["factor_value"]), f["unit"], fid)
    check("E02", "D02 unique conditions", 24, len({r["condition_id"] for r in obs}), "rows")
    require(len(obs) == 24 and all(r["d02_sha256"] == ref.D02 and r["dose_input_id"] and
            "active_basis_unconfirmed" in r["dose_mass_basis"] for r in obs), "D02/E02 link")
    expected_cases = ["EY03", "EY15", "EY03R", "LOW", "SAME", "NO_BASE", "ZERO", "NO_FLOW",
                      "NO_HIT", "NO_ROWS", "GH60", "GH58", "GH5799", "NO_MASS", "NO_PRICE",
                      "NO_DAYS", "NO_GRID"]
    reports = results["reports"]
    require([c["case_id"] for c in cases] == [r["case_id"] for r in reports] == expected_cases,
            "Case IDs or order")
    hold = {"NO_BASE": "missing_baseline", "NO_FLOW": "missing_flow", "NO_HIT": "target_unmet",
            "NO_ROWS": "no_observations", "NO_MASS": "observation_only"}
    for c, r in zip(cases, reports):
        name = c["case_id"]
        require(r["report_id"] == VERSION + "-" + name, "Report ID: " + name)
        gh = name.startswith("GH")
        if gh:
            choice = (11 if name == "GH5799" else 12, 3, "Gulhwa_pH7_D80")
        elif name == "EY15":
            choice = (12, 6, "Eonyang_pH5_D60")
        elif name in {"NO_HIT", "NO_ROWS"}:
            choice = (12 if name == "NO_HIT" else 0, 0, None)
        else:
            choice = (12, 9, "Eonyang_pH7_D40")
        rec = r["recommendation"]
        check(name, "eligible", choice[0], r["eligible"], "rows")
        check(name, "passed", choice[1], r["passed"], "rows")
        check(name, "condition_id", choice[2], ",".join(rec["condition_ids"]) if rec else None)
        check(name, "status", "observation_only" if gh else hold.get(name, "scenario_only"), r["status"])
        er = r["energy_results"]
        require(all(er[k] is None for k in ("delta_carbon_kgCO2e", "delta_energy_kWh",
                                             "carbon_total_kgCO2e")), name + " process total")
        if rec:
            want = next(row for row in obs if row["condition_id"] == choice[2])
            require(rec["dose_actual_mg_L"] == D(want["dose_actual_mg_L"]), name + " dose")
            row = rec["observations"][0]
            for key in ("source_row", "initial_ntu", "target_ph", "measured_ph", "ntu_30min"):
                require(D(want[key]) == row[key], name + " " + key)
            require((want["observation_note"] or None) == row["observation_note"]
                    and row["dose_input_id"] == want["dose_input_id"], name + " provenance")
        if gh or name in hold:
            check(name, "comparison", None, er["comparison"])
            check(name, "route_count", 0, len(er["scenarios"]))
            continue
        # Independent method: compute absolute masses (mg -> kg) and prices first.
        before = Q({"LOW": "20.1", "SAME": "40.2", "ZERO": "0"}.get(name, "60"))
        after = Q("60.3" if name == "EY15" else "40.2")
        require((before, after, 39734) == (Q(c["baseline_mg_L"]), Q(rec["dose_actual_mg_L"]),
                                        int(c["flow_m3_day"])), name + " comparison basis")
        mb, mr = [dose * 39734000 / 1000000 for dose in (before, after)]
        delta = mb - mr
        year = name != "NO_DAYS"
        priced = name != "NO_PRICE"
        bcost, rcost = [mass * 100 / 38 * 300 for mass in (mb, mr)]
        h = er["comparison"]
        direct = "decrease" if before > after else "increase" if before < after else "unchanged"
        check(name, "direction", direct, h["direction"])
        for key, expected, unit in (
                ("active_kg_day", delta, "kg active FeCl3/day"),
                ("active_kg_year", delta*365 if year else None, "kg active FeCl3/year"),
                ("dose_reduction_pct", (1-after/before)*100 if before else None, "%"),
                ("price_product_kg_day", delta*100/38, "kg product/day"),
                ("cost_krw_day", bcost-rcost if priced else None, "KRW/day"),
                ("baseline_cost_krw_year", bcost*365 if priced and year else None, "KRW/year"),
                ("recommended_cost_krw_year", rcost*365 if priced and year else None, "KRW/year"),
                ("cost_krw_year", (bcost-rcost)*365 if priced and year else None, "KRW/year")):
            check(name, key, expected, h[key], unit)
        require([s["factor_id"] for s in er["scenarios"]] == list(ROUTES), "Route count and order")
        for s in er["scenarios"]:
            fid = s["factor_id"]
            require(s["comparison_id"] == r["report_id"] + "-" + fid
                    and s["factor_value"] == number(Q(ROUTES[fid]*10, 1622))
                    and s["baseline"]["condition_ids"] == []
                    and s["recommended"]["condition_ids"] == [choice[2]], name + " scenario IDs")
            # Convert kg active -> mol Fe -> g CO2e -> kg CO2e for each side separately.
            emissions = []
            for role, mass in (("baseline", mb), ("recommended", mr)):
                moles = mass * 1000 / Q(1622, 10)
                carbon = moles * ROUTES[fid] / 1000
                emissions.append(carbon)
                require(s[role]["active_kg_day"] == number(mass)
                        and s[role]["fe_kgCO2e_day"] == number(carbon)
                        and s[role]["fe_tCO2e_year"] == (number(carbon*365/1000) if year else None),
                        name + " " + role + " " + fid)
            day = emissions[0]-emissions[1]
            t = day*365/1000 if year else None
            households = (t*1000/Q("1402.128") if year and name != "NO_GRID" else None)
            for key, expected, unit in (("fe_kgCO2e_day", day, "kg CO2e/day"),
                                        ("fe_tCO2e_year", t, "t CO2e/year"),
                                        ("household_year_equivalent", households, "household-year eq")):
                check(name, key, expected, s["comparison"][key], unit, fid)
    a, b, again = reports[:3]
    require([r["energy_results"]["comparison"]["direction"] for r in (a, b, again)] ==
            ["decrease", "increase", "decrease"], "Toggle direction")
    check("EY03R", "repeat_recommendation", True, a["recommendation"] == again["recommendation"])
    check("EY03R", "repeat_cost_and_mass", True, a["energy_results"]["comparison"] ==
          again["energy_results"]["comparison"])
    for x, y in zip(a["energy_results"]["scenarios"], again["energy_results"]["scenarios"]):
        check("EY03R", "repeat_carbon", True, x["comparison"] == y["comparison"], route=x["factor_id"])
    # P03 has two known daily differences. They must remain visible, never used to fit the factors.
    p = read(REF / "poster_comparison.csv")
    require(len(p) == 9, "P03 row count")
    h = a["energy_results"]["comparison"]
    vs = [h[k] / D(100000000) for k in ("baseline_cost_krw_year", "recommended_cost_krw_year",
                                         "cost_krw_year")]
    for key in ("fe_kgCO2e_day", "fe_tCO2e_year", "household_year_equivalent"):
        vs.extend([a["energy_results"]["scenarios"][i]["comparison"][key] for i in (0, 2)])
    posters = ("6.87", "4.60", "2.27", "227", "277", "83", "101", "59", "72")
    for idx, (row, raw, printed) in enumerate(zip(p, vs, posters)):
        diff = {3: 1, 4: -1}.get(idx, 0)
        display = raw.quantize(D("0.01" if idx < 3 else "1"), rounding=ROUND_HALF_UP)
        require(row["poster_display"] == printed and D(row["e05_value"]) == raw and
                D(row["e05_display"]) == display and D(row["e05_minus_poster_display"]) == diff and
                row["comparison"] == ("DIFFERENT" if diff else "MATCH"), "Poster: " + row["metric"])
        check("P03_" + row["panel"], row["metric"] + "_" + row["endpoint"] + "_display_difference",
              diff, display - D(printed), row["unit"])
    # Values that would make a plausible but unsupported result must fail closed.
    def rejected(label, c, f, observations=obs):
        try:
            ref.scenario(c, f, observations)
        except ValueError:
            check("guard", label, "rejected", "rejected")
        else:
            raise ValueError("Invalid input accepted: " + label)
    for k, value in (("baseline_mg_L", "-1"), ("baseline_mg_L", "NaN"), ("flow_m3_day", "0"),
                     ("flow_m3_day", "Infinity"), ("target_30min_ntu", ""), ("days_year", "365.5"),
                     ("mass_basis", "product_solution"), ("coagulant", "PAC"), ("site", ""),
                     ("dose_unit", "g/L"), ("price_product_mass_fraction", "0.40"),
                     ("price_product_mass_fraction", "0"), ("grid_kgCO2e_kWh", "0.4541")):
        rejected(k + " " + (value or "blank"), dict(cases[0], **{k: value}), factors)
    for k, value in (("source_url", ""), ("status", "deprecated"), ("factor_id", "FE_LEGACY"),
                     ("factor_id", "P03_LOW"), ("source_id", "INCOPA_LCA_2014"),
                     ("g_active_fecl3_per_mol", "162.204"), ("g_co2e_per_mol_fe", "57")):
        rejected(k + " " + (value or "blank"), cases[0], [dict(factors[0], **{k: value})] + factors[1:])
    rejected("missing route", cases[0], factors[:2])
    rejected("duplicate route", cases[0], [factors[0], factors[0], factors[2]])
    for key, label in (("baseline_mg_L", "missing_baseline"), ("flow_m3_day", "missing_flow")):
        sample = ref.scenario(dict(cases[0], **{key: None}), factors, obs)
        check("missing", key, label, sample["status"])
        require(sample["energy_results"]["comparison"] is None, "Null input: " + key)
    missing = [dict(row, dose_actual_mg_L="") if row["condition_id"] == "Eonyang_pH7_D40"
               else row for row in obs]
    sample = ref.scenario(cases[0], factors, missing)
    check("missing", "dose_actual_mg_L", "missing_recommended_dose", sample["status"])
    require(sample["recommendation"] is None and sample["energy_results"]["comparison"] is None,
            "Missing recommended dose")
    for key in ("price_source", "price_product_mass_fraction", "household_month_kWh"):
        sample = ref.scenario(dict(cases[0], **{key: ""}), factors, obs)["energy_results"]
        field = (sample["scenarios"][0]["comparison"]["household_year_equivalent"]
                 if key == "household_month_kWh" else sample["comparison"]["cost_krw_year"])
        check("missing", key, None, field)
        require(sample["scenarios"][0]["comparison"]["fe_tCO2e_year"] ==
                a["energy_results"]["scenarios"][0]["comparison"]["fe_tCO2e_year"],
                "Missing ancillary data affected FeCl3 manufacture")
    without = [r for r in obs if r["condition_id"] != "Eonyang_pH7_D40"]
    n, k, ties = ref.select(without, "Eonyang", D(33), D(3))
    check("sensitivity", "passed_of_eligible", "8 of 11", f"{k} of {n}")
    check("sensitivity", "joint_candidates", "Eonyang_pH5_D40,Eonyang_pH9_D40",
          ",".join(r["condition_id"] for r in ties))
    # E02 0.5 L at 40.2 mg/L, FeCl3 only. No mixing, acid or base estimates are added.
    for f in factors:
        fid = f["factor_id"]
        check("E02_JAR", "absolute_manufacture", Q("0.0000201") * ROUTES[fid] / Q("162.2"),
              ref.manufacture(ref.amount(D("40.2"), D("0.0005")), f), "kg CO2e/Jar", fid)
    # Historical E04 input sheet, C5:E11. Compare 2023 results, never reuse 2014 outputs.
    for idx, (base, rec, volume, expected_mass, unit) in enumerate([
            ("50", "40", "1", "0.01", "m3"), ("60", "40.2", "10000", "198", "day"),
            ("80.16", "40.2", "0.0005", "0.00001998", "Jar"),
            ("80.16", "40.2", "10000", "399.6", "day"), ("20.1", "40.2", "1000", "-20.1", "period"),
            ("40.2", "40.2", "1000", "0", "period"), ("0", "40.2", "1", "-0.0402", "m3")], 1):
        kg = ref.amount(D(base), D(volume)) - ref.amount(D(rec), D(volume))
        for f in factors:
            fid = f["factor_id"]
            check(f"E04-0{idx}", "FeCl3_delta_2023", Q(expected_mass) * ROUTES[fid] / Q("162.2"),
                  ref.manufacture(kg, f), "kg CO2e/" + unit, fid)
    # Preserve the original 321 check IDs, then test the direct-call boundary and report fields.
    for key, value in (("publication_year", "2014"), ("inventory_year", "2023"),
                       ("source_url", " "), ("source_url", "incorrect.pdf#page=3"),
                       ("page/table", ""), ("boundary", "cradle-to-grave"),
                       ("manufacturing_route", "magnetite"), ("route_ko", "자철석"),
                       ("substance", "PAC"), ("literature_fecl3_mass_fraction", "0.38"),
                       ("factor_value", "0.6535"), ("source_unit", "kgCO2e/mol_Fe"),
                       ("mass_basis", "product_solution"), ("calc_version", "older")):
        bad = [dict(factors[0], **{key: value})] + factors[1:]
        rejected("factor " + key + " " + (value.strip() or "blank"), cases[0], bad)
    for key, value in (("source_id", ""), ("case_id", ""), ("site", "Gulhwa"),
                       ("baseline_mg_L", "0_6__0_"), ("flow_m3_day", "1e-1000150")):
        rejected("input " + key + " " + (value or "blank"), dict(cases[0], **{key: value}), factors)
    rejected("carry-over of Eonyang inputs", dict(cases[10], flow_m3_day="39734"), factors)
    rejected("duplicate observation", cases[0], factors, obs[:-1] + [obs[0]])
    rejected("incomplete observation table", cases[0], factors, obs[:-1])
    for key, value in (("d02_sha256", "other"), ("dose_input_id", "wrong"), ("ntu_30min", "0")):
        rejected("observation " + key, cases[0], factors, [dict(obs[0], **{key:value})] + obs[1:])
    check("E01", "order_independent", True, a == ref.scenario(cases[0], factors[::-1], obs[::-1]))
    for c, r in zip(cases, reports):
        name = c["case_id"]
        inputs = r["user_inputs"]
        expected_inputs = {}
        for key, value in c.items():
            if key in ("purpose", "case_id"):
                continue
            if not value:
                expected_inputs[key] = None
            elif key in ("source_id", "site", "coagulant", "dose_unit", "mass_basis",
                         "price_source", "assumption_status"):
                expected_inputs[key] = value
            else:
                expected_inputs[key] = D(value)
        require(inputs == expected_inputs, name + " report inputs")
        labels = {
            "selected_jar_dose_and_turbidity": "observed" if r["recommendation"] else None,
            "baseline": "assumed" if c["baseline_mg_L"] else None,
            "active_mass_basis": "assumed" if c["mass_basis"] else None,
            "flow": "assumed" if c["flow_m3_day"] else None,
            "days_year": "assumed" if c["days_year"] else None,
            "purchase_price": "assumed" if c["price_source"] and c["price_krw_kg_product"] else None,
            "household_month_kWh": "assumed" if c["household_month_kWh"] else None}
        check(name, "observation_and_assumption_labels", True, labels == r["observed_or_predicted"])
        for f, s in zip(factors, r["energy_results"]["scenarios"]):
            require(all(s[k] == f[k] for k in ("source_id", "source_url", "manufacturing_route",
                                               "factor_id", "boundary", "unit", "mass_basis"))
                    and s["factor_status"] == f["status"] and s["source_location"] == f["page/table"]
                    and s["publication_year"] == 2023 and s["inventory_year"] == 2022
                    and s["g_co2e_per_mol_fe"] == ROUTES[s["factor_id"]]
                    and s["g_active_fecl3_per_mol"] == D("162.2"), name + " factor trace")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="Optionally compare original Git files byte for byte")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["version"] == VERSION and set(manifest["files"]) == FILES, "Manifest inventory")
    for name, digest in manifest["files"].items():
        require(sha(ROOT / name) == digest, "Unverified file: " + name)
    if args.repo:
        for name, item in manifest["repository"]["sources"].items():
            require(sha(args.repo / name) == item["sha256"], "Source bytes changed: " + name)
        print("Matched repository files:", len(manifest["repository"]["sources"]))
    sys.path.insert(0, str(REF))
    import e05_reference as ref
    with localcontext(Context(prec=28)):
        checks = inspect_results(ref)
    require(read(ROOT / "e05_checks.csv") == checks, "Check log mismatch")
    case_count = len(read(REF / "e05_inputs.csv"))
    require(len(checks) == manifest["checks"] and case_count == manifest["cases"], "Count mismatch")
    require(manifest["task"] == "E05" and not manifest["c10_app_tested"]
            and manifest["release_approval"] is None, "Release scope changed")
    require(manifest["repository"]["commit"] == "594cf7e386e773a358601da5a2f72414b6900f9b"
            and len(manifest["repository"]["sources"]) == 39, "Source inventory mismatch")
    require(manifest["sources"]["INCOPA_LCA_2023"]["url"] + "#page=3" ==
            read(ROOT / "incopa_2023_factors.csv")[0]["source_url"], "Source link mismatch")
    print(VERSION, "PASS:", len(checks), "checks,", case_count, "cases")
    print("Poster I: 227-277 vs 228-276 kg CO2e/day. Both daily differences documented.")
    print("Offline E05 reference only. No live app, LLM, export or deployment approval.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, ArithmeticError, KeyError, OSError, ImportError, csv.Error) as exc:
        sys.exit("FAIL: " + str(exc))
