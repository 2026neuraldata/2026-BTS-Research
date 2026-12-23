"""Independent public D02 and INCOPA 2023 reference, without an API or app imports."""
import argparse
import base64
import re
import csv
import hashlib
import json
from decimal import Decimal as D
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Site, raw NTU, 30-minute target, eligible, passing, first observed candidate.
CASES = [
    ("Eonyang", "33", "3", 12, 9, "Eonyang_pH7_D40"),
    ("Eonyang", "33", "1.5", 12, 6, "Eonyang_pH5_D60"),
    ("Gulhwa", "60", "3", 12, 3, "Gulhwa_pH7_D80"),
    ("Eonyang", "33", "0.4", 12, 0, None),
    ("Eonyang", "100", "3", 0, 0, None),
    ("Gulhwa", "58", "3", 12, 3, "Gulhwa_pH7_D80"),
    ("Gulhwa", "57.99", "3", 11, 3, "Gulhwa_pH7_D80"),
]


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def select(rows, site, raw, target, width=D("0.30")):
    # Compare decimal strings. In binary floating point 75.4 - 58 can exceed 58 * 0.3.
    matches = [r for r in rows if r["site"] == site and r["coagulant"] == "FeCl3"
               and r["ntu_30min"] and abs(D(r["initial_ntu"]) - raw) <= raw * width]
    passing = sorted((r for r in matches if D(r["ntu_30min"]) <= target),
                     key=lambda r: (D(r["dose_actual_mg_L"]), D(r["ntu_30min"]), r["condition_id"]))
    return matches, passing


def check_sensitivity(rows):
    """Descriptive checks only. Do not change the stored data or the app's window."""
    for site, raw, target, expected in [
        ("Eonyang", 33, "3", [(9, 12, "Eonyang_pH7_D40")] * 3),
        ("Eonyang", 33, "1.5", [(6, 12, "Eonyang_pH5_D60")] * 3),
        ("Gulhwa", 60, "3", [(0, 5, None), (1, 7, "Gulhwa_pH7_D80"), (3, 12, "Gulhwa_pH7_D80")]),
    ]:
        for pct, reference in zip((10, 20, 30), expected):
            eligible, passed = select(rows, site, D(raw), D(target), D(pct) / 100)
            result = len(passed), len(eligible), passed[0]["condition_id"] if passed else None
            require(result == reference, f"Window check: {site} {raw} {target} {pct}%")
            print(f"{site} raw={raw} target={target} +/-{pct}%: {result[0]}/{result[1]} {result[2] or 'HOLD'}")

    # Remove just the flagged beaker in this sensitivity check, not in the main result.
    flagged = "Eonyang_pH7_D40"
    require(any(r["condition_id"] == flagged and r["observation_note"] for r in rows), "Check disturbance note")
    subset = [r for r in rows if r["condition_id"] != flagged]
    eligible, passed = select(subset, "Eonyang", D(33), D(3))
    require((len(eligible), len(passed)) == (11, 8), "Unexpected counts after excluding flagged beaker")
    best = min((D(r["dose_actual_mg_L"]), D(r["ntu_30min"])) for r in passed)
    tied = {r["condition_id"] for r in passed if (D(r["dose_actual_mg_L"]), D(r["ntu_30min"])) == best}
    require(best == (D("40.2"), D("1.9")) and tied == {"Eonyang_pH5_D40", "Eonyang_pH9_D40"},
            "Report all tied pH levels when excluding the flagged beaker")
    print(f"Without {flagged}: 8/11, 40.2 mg/L, 1.9 NTU, tied target pH 5 and 9")


def scenario(routes, current, proposed, flow):
    if any(x is None for x in (current, proposed, flow)):
        return None
    require(current >= 0 and proposed >= 0 and flow > 0, "Invalid dose or flow")
    mass = (current - proposed) * flow / 1000
    cost = mass / D("0.38") * 300 * 365
    by_route = {}
    for r in routes:
        daily = mass * D(r["g_co2e_per_mol_fe"]) / D(r["g_active_fecl3_per_mol"])
        annual = daily * 365 / 1000
        households = daily * 365 / (D("0.4173") * 280 * 12)
        by_route[r["route_id"]] = (daily, annual, households)
    return mass, cost, by_route


def check_carbon():
    routes = read_csv(ROOT / "deliverables/E/E05/routes_draft.csv")
    expected = {"INC23_MSP": "47", "INC23_SP": "47", "INC23_M": "57"}
    require(len(routes) == 3 and {r["route_id"]: r["g_co2e_per_mol_fe"] for r in routes} == expected,
            "Check Figure 1 and route IDs")
    require(all(D(r["g_active_fecl3_per_mol"]) == D("162.2") for r in routes), "Check mass basis")
    base, rec, flow = D("60"), D("40.2"), D("39734")
    mass, cost, values = scenario(routes, base, rec, flow)
    require((mass, round(cost)) == (D("786.7332"), 226703383), "H mismatch")
    for key, (daily, annual, households) in values.items():
        reference = ("276.4722", "100.9124", 72) if key == "INC23_M" else ("227.9683", "83.2084", 59)
        require((round(daily, 4), round(annual, 4), round(households))
                == (D(reference[0]), D(reference[1]), reference[2]), key + " I/J mismatch")
        print(f"{key}  {daily:.4f} kg CO2e/d  {annual:.4f} t CO2e/y  {households:.2f} household-eq")
    for before, after, direction in [(rec, base, -1), (rec, rec, 0)]:
        delta, price, changes = scenario(routes, before, after, flow)
        require((delta, price) == (mass * direction, cost * direction), "Sign error")
        for key, triple in values.items():
            require(changes[key] == tuple(v * direction for v in triple), key + " sign error")
    for args in [(None, rec, flow), (base, None, flow), (base, rec, None)]:
        require(scenario(routes, *args) is None, "Missing input treated as zero")

    # Keep the 60 mg/L comparator fixed as the visitor switches targets.
    strict = scenario(routes, base, D("60.3"), flow)
    delta, price, impacts = strict
    require((delta, round(price)) == (D("-11.9202"), -3434900), "1.5 NTU cost direction")
    for route, (_, annual, _) in impacts.items():
        require(round(annual, 4) == D("-1.5290" if route == "INC23_M" else "-1.2607"),
                "1.5 NTU manufacturing emissions direction")
    require(scenario(routes, base, rec, flow) == (mass, cost, values), "Baseline reproducibility")
    print(f"60 -> 60.3 mg/L: additional {-delta} kg/d, {-price:.0f} KRW/y, 1.26-1.53 t CO2e/y")


def offline_card(site, raw, target, matches, passing):
    name = {"Eonyang": "언양", "Gulhwa": "굴화"}[site]
    label = f"{name} · 원수 {raw} NTU · 목표 {target} NTU 이하"
    reason = "목표를 만족한 조건 없음" if matches else "해당 원수 범위의 관측 없음"
    line = "추천 보류"
    if passing:
        r = passing[0]
        line = f"{r['dose_actual_mg_L']} mg/L · 목표 pH {r['target_ph']}"
        reason = (f"30분 관측 {r['ntu_30min']} NTU · 비커 초기 {r['initial_ntu']} NTU"
                  f" · 조정 후 pH {r['measured_ph']} · {r['condition_id']}")
        if r["observation_note"]:
            reason += " · 5분 측정 시 교란 기록, 재확인 필요"
    return (f"<details><summary>{escape(label)}</summary><h2>{escape(line)}</h2>"
            f"<p>비교 {len(matches)}건 중 목표 충족 {len(passing)}건</p>"
            f"<p>{escape(reason)}</p></details>")


def offline_page(cards):
    return """<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>카본로직 | 오프라인 관측 비교</title>
<style>
body{max-width:52rem;margin:4vh auto;padding:0 5%;background:#f1f6f5;color:#103543;
font:1.12rem/1.55 system-ui,sans-serif;word-break:keep-all;overflow-wrap:anywhere}
h1,h2{line-height:1.28}h2,strong{color:#006454}
details{margin:.65rem 0;padding:.25rem 1.2rem;background:white;border:1px solid #bfd3d1;border-radius:10px}
summary{padding:.85rem 0;cursor:pointer;font-weight:650}summary:focus-visible{outline:3px solid #00796a}
@media print{body{font-size:11pt}details{break-inside:avoid}}
</style>
<main><strong>카본로직 · 67번 부스 · 오프라인 예시</strong>
<h1>목표 탁도를 바꾸면 주입량도 바뀔까?</h1>
<p>조건을 눌러 두 결과를 비교해 보세요. 미리 계산한 실험표 예시이며 실시간 LLM 기능은 꺼져 있습니다.</p>
""" + "\n".join(cards) + """
<p>같은 처리장의 초기 탁도가 입력값 ±30%인 FeCl₃ 실험을 비교합니다.
30분 목표를 만족하는 최소 주입량에서 잔류 탁도가 가장 낮은 조건을 표시합니다.</p>
<p>출처 · D02 Jar Test 24조건, 각 1회 관측. ±30%는 연구용 비교 기준입니다.
실제 운전 전에는 새 시료로 재검증이 필요합니다.</p>
<button type="button" onclick="document.querySelectorAll('details').forEach(d=>d.open=false)"
style="font:inherit;padding:.5rem 1rem">모두 접기</button></main></html>
"""


def monitor_page(rows, template, with_qr):
    """Check the standalone exhibit against the D02 table, then optionally embed a private PNG."""
    page = (ROOT / template).read_text(encoding="utf-8")
    block = re.search(r'<script type="application/json" id="observations">(.*?)</script>', page, re.S)
    require(block is not None, "Missing monitor observation table")
    values = json.loads(block.group(1), parse_float=D)
    matches, _ = select(rows, "Eonyang", D(33), D(3))
    cells = {(D(row["dose_actual_mg_L"]), int(row["target_ph"])): D(row["ntu_30min"])
             for row in matches}
    reference = [[dose, *(cells[dose, ph] for ph in (5, 7, 9))]
                 for dose in sorted({key[0] for key in cells})]
    require(len(cells) == 12 and values == reference, "Monitor numbers differ from D02")
    tag = '<img id="qr"'
    require(page.count(tag) == 1 and 'src=' not in page, "Public template must have no QR image source")
    if with_qr:
        png = (ROOT / "private/monitor_qr.png").read_bytes()
        require(png.startswith(bytes.fromhex("89504e470d0a1a0a0000000d49484452")) and
                png[16:20] == png[20:24] and len(png) >= 45, "Use a square QR PNG")
        uri = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
        page = page.replace(tag, tag + ' src="' + uri + '"')
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", action="store_true", help="Build private/booth.html for offline use")
    parser.add_argument("--monitor-qr", action="store_true",
                        help="With --html, embed the approved private/monitor_qr.png for the monitor")
    args = parser.parse_args()
    if args.monitor_qr and not args.html:
        parser.error("--monitor-qr requires --html")
    config = json.loads((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg = config["data"]
    path = ROOT / cfg["jar_path"]
    require(hashlib.sha256(path.read_bytes()).hexdigest() == cfg["jar_sha256"], "D02 hash mismatch")
    rows = read_csv(path)
    require(len(rows) == len({r["condition_id"] for r in rows}) == 24, "D02 row IDs")
    cards = []
    for site, raw, target, total, hits, expected in CASES:
        matches, passing = select(rows, site, D(raw), D(target))
        chosen = passing[0]["condition_id"] if passing else None
        require((len(matches), len(passing), chosen) == (total, hits, expected), f"{site} {raw} {target}")
        print(f"{site} raw={raw} target={target}  {hits}/{total}  {chosen or 'HOLD'}")
        if len(cards) < 5:
            cards.append(offline_card(site, raw, target, matches, passing))
    check_sensitivity(rows)
    check_carbon()
    template = config["demo"]["display"]["template"]
    display = monitor_page(rows, template, args.monitor_qr)
    print("PASS: all 12 display observations match D02")
    if args.html:
        page = ROOT / "private/booth.html"
        page.parent.mkdir(exist_ok=True)
        page.write_text(offline_page(cards), encoding="utf-8")
        print(page)
        screen = ROOT / "private/monitor.html"
        screen.write_text(display, encoding="utf-8")
        print(screen, "(embedded PNG, verify destination before use)" if args.monitor_qr else "(no QR)")
    print("PASS: independent D02 and INCOPA references only. No app, live URL, API or QR tested.")


if __name__ == "__main__":
    main()
