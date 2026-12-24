"""Recheck the 12/24 demonstration against D02 and E05. No app or network access."""
import csv
import hashlib
import json
from decimal import Decimal as D
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
DATA = HERE / "evidence"
OUTPUTS = HERE.parents[1]


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def require(valid, label):
    if not valid:
        raise ValueError(label)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_files():
    for line in (HERE / "SHA256SUMS").read_text().splitlines():
        digest, path = line.split("  ", 1)
        require(sha(HERE / path) == digest, path)
    index = rows(HERE / "archives.csv")
    archives = {r["archive"]: r["archive_sha256"] for r in index}
    require(len(archives) == 10 and len(index) == 62, "archive index")
    for r in index:
        key = r["source"]
        digest = archives[key] if key in archives else sha(HERE / key)
        require(digest == r["sha256"], key)
    manifests = list(HERE.rglob("manifest.json"))
    require(len(manifests) == 9, "report count")
    for p in manifests:
        metadata = json.loads(p.read_text(encoding="utf-8"))
        require(p.parent.name == metadata["report_id"], p)
        actual = {f.name: sha(f) for f in p.parent.iterdir() if f != p}
        require(actual == metadata["files"], p)
    for folder, count in [("screens", 38), ("review/screens", 16)]:
        require(len(list((HERE / folder).glob("*.jpg"))) == count, folder)


def check_trials():
    full = {r["condition_id"]: r for r in rows(OUTPUTS / "D/D02/jar_conditions.csv")}
    trials = rows(DATA / "data/04_JarTest.csv")
    require(len(full) == len(trials) == 24, "D02")
    for r in trials:
        row = full[r["condition_id"]]
        require(all(r[k] == row[k] for k in r.keys() & row.keys()), r["condition_id"])

    def pick(site, raw, target, early=None):
        # Compare decimal values so observations on both boundaries remain eligible.
        eligible = [r for r in trials if (not site or r["site"] == site)
                    and 7 * D(raw) <= 10 * D(r["initial_ntu"]) <= 13 * D(raw)]
        valid = [r for r in eligible if D(r["ntu_30min"]) <= D(target)
                 and (early is None or D(r["ntu_5min"]) <= D(early))]
        def rank(r):
            return (D(r["dose_actual_mg_L"]), max(D(r["ntu_30min"]),
                    D(r["ntu_5min"]) if early else D(0)))
        return len(eligible), len(valid), min(valid, key=rank)["condition_id"] if valid else None

    require(pick("Eonyang", "33", "3") == (12, 9, "Eonyang_pH7_D40"), "A")
    require(pick("Eonyang", "33", "1.5") == (12, 6, "Eonyang_pH5_D60"), "T")
    require(pick("Eonyang", "100", "3") == (0, 0, None), "O1")
    require(pick("Gulhwa", "60", "3") == (12, 3, "Gulhwa_pH7_D80"), "G1")
    require(pick("Gulhwa", "58", "4.2")[2] == "Gulhwa_pH9_D40", "C11 upper boundary")
    require(pick("Gulhwa", "47", "7.5")[2] == "Gulhwa_pH7_D20", "C11 lower boundary")
    require(pick(None, "44", "3", "2.1") == (18, 10, "Eonyang_pH7_D40"), "X1 pooled")
    def passing(site):
        return {(D(r["dose_actual_mg_L"]), D(r["target_ph"])) for r in trials
                if r["site"] == site and D(r["ntu_30min"]) <= 3 and D(r["ntu_5min"]) <= D("2.1")}
    require(passing("Eonyang") & passing("Gulhwa") == {(D("80.16"), D(7))}, "X1 common")


def check_scenarios():
    factors = rows(OUTPUTS / "E/E05/incopa_2023_factors.csv")
    rates = [D(f["g_co2e_per_mol_fe"]) for f in factors if f["substance"] == "FeCl3"]
    require(rates == [47, 47, 57], "INCOPA 2023")
    scenarios = rows(DATA / "data/05_E05.csv")
    require(len(scenarios) == 6, "E05")
    for target, dose in [("3", "40.2"), ("1.5", "60.3")]:
        delta = (D(60) - D(dose)) * 39734 / 1000
        cost = round(delta / D("0.38") * 300 * 365)
        cases = [r for r in scenarios if r["30분 목표 NTU"] == target]
        require([D(r["g CO2e/mol Fe"]) for r in cases] == rates, target)
        for case, rate in zip(cases, rates):
            carbon = delta * rate / D("162.2") * 365 / 1000
            require(D(case["기준-후보 kg/일"]) == delta, target)
            require(D(case["연 약품비 차이 원(양수는 감소)"]) == cost, target)
            require(D(case["제조 차이 t CO2e/년(양수는 감소)"]) == round(carbon, 4), target)


def check_timings():
    stats = rows(DATA / "logs/03_timings.csv")
    require(len(stats) == 13, "timing metrics")
    for s in stats:
        times = [D(x.strip()) for x in s["개별 측정 초"].split("/")]
        require(len(times) == int(s["횟수"]), s["측정 범위"])
        require(abs(mean(times) - D(s["평균 초"])) <= D("0.000005"), s["측정 범위"])
        require((min(times), max(times)) == (D(s["최소 초"]), D(s["최대 초"])), s["측정 범위"])


if __name__ == "__main__":
    check_files()
    check_trials()
    check_scenarios()
    check_timings()
    print("PASS: P04 files, reports, D02 selection, E05 scenarios and timing summaries")
