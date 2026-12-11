"""에너지·탄소 계산 (C04). 산식은 E01 formulas.md, 계수는 E01 energy_factors.csv 그대로. UI는 app.py.
logic.py는 C03 평가 실행기 해시(release.json)에 묶여 있어 이 계산을 넣지 않는다."""
import csv
import hashlib
import math
from pathlib import Path

FACTORS = Path(__file__).parent / "data" / "energy_factors.csv"  # E01 인계본 그대로
FACTORS_SHA256 = "5eb71ee7e5043cc64babb23a928abfe443cda3e240bbf5e3aeb77fc6f76c562c"
GRID = "GRID_KR_2023"  # recommended_default. 전력 환산량(kWh-eq)에만 쓴다
# 제조 경로를 모르니 두 경로를 따로 보이고 평균내지 않는다 (E01 F05)
LEGACY_ROUTES = {"FE_PICKLING_ACTIVE_FECL3": "산세 폐액 경로", "FE_OXIDE_ACTIVE_FECL3": "산화철 경로"}
USABLE = {"recommended_default", "scenario_only"}  # legacy_only·deprecated·missing은 신규 산정 금지

# E02 missing_inputs.csv 기준. 미확보는 0이 아니라 missing
MISSING = [("공정 전력 (급속·완속교반)", "M05·M18 실제 소비전력·현장 규모 미확보 · rpm만으로 산정 불가"),
           ("펌프 전력", "M15 사용 여부 미확인 · 0으로 처리하지 않음"),
           ("HCl·NaOH 제조", "M12 비커별 1 M 투입 부피 미확인 · 목표 pH로 역산하지 않음")]
ZERO = [("응집보조제", "미사용 확인 (2026-11-27) → 0")]
EXCLUDED = "약품 운송, 슬러지·후속처리, 직접 CH₄/N₂O, 설비 건설 (E01 기본 경계 밖)"


def load_factors(path=FACTORS):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["factor_id"]: r for r in csv.DictReader(f)}


def factor(fid, table):
    """factor_id로 계수를 고른다. 신규 산정에 쓸 수 없는 상태면 ValueError."""
    r = table[fid]
    if r["status"] not in USABLE:
        raise ValueError(f"{fid}: {r['status']} 계수는 신규 산정에 쓰지 않음")
    return float(r["factor_value"]), r


def factors_ok(path=FACTORS):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() == FACTORS_SHA256


def compare(cur, rec, flow, coag, table=None, *, historical=False):
    """기준(현재 운전) → 추천 주입량(mg/L), 하루 기준. 같은 유량·경계·계수로만 계산한다.
    변화량 = 기준 − 추천 (음수는 증가). FeCl3 제조만 계산되므로 결과는 부분합이고 전체 합계는 None(missing)."""
    for name, v in (("현재 주입량", cur), ("추천 주입량", rec), ("처리유량", flow)):
        if v is None or not math.isfinite(v) or v < 0:
            raise ValueError(f"{name}은 0 이상의 숫자여야 함: {v}")
    if flow <= 0:
        raise ValueError("처리유량은 양수여야 함")
    table = table or load_factors()
    kg_b, kg_r = cur * flow / 1000, rec * flow / 1000  # F01: mg/L × m³ / 1000 = kg
    out = {"kg_base": kg_b, "kg_rec": kg_r, "d_kg": kg_b - kg_r, "routes": [], "total": None,
           "missing": list(MISSING), "zero": ZERO, "excluded": EXCLUDED}
    if coag != "FeCl3":
        out["missing"].insert(0, (f"{coag} 제조계수", "E01에 계수 없음 (FeCl3만 확보)"))
        return out
    out["missing"].insert(0, ("FeCl3 질량 기준", "M10·M11 수화물·순도 미확인 → 주입량을 active FeCl3로 가정"))
    grid, _ = factor(GRID, table)
    routes = LEGACY_ROUTES if historical else POSTER_ROUTES
    if not historical:
        table = {**table, **poster_factors()}
        out["annual_cost_delta_krw"] = out["d_kg"] / 0.38 * 300 * 365
    for fid, name in routes.items():
        ef, r = factor(fid, table)
        c_b, c_r = kg_b * ef, kg_r * ef
        d = c_b - c_r
        out["routes"].append({
            "fid": fid, "name": name, "ef": ef, "unit": r["unit"], "status": r["status"],
            "source": f"{r['source_id']} {r['page/table']}", "c_base": c_b, "c_rec": c_r, "d_c": d,
            "pct": 100 * d / c_b if c_b > 0 else None,
            "kwh_eq": d / grid if d > 0 else None})  # F07: 탄소 감소의 전력 등가값, 실제 절감 전력 아님
    out["grid"] = grid
    if not historical:
        for row in out["routes"]:
            row["annual_t"] = row["d_c"] * 365 / 1000
            row["households"] = row["d_c"] * 365 / (grid * 280 * 12)
    return out


POSTER_ROUTES = {"P03_LOW": "하한", "P03_HIGH": "상한"}


def poster_factors():
    """Scale rounded P03 daily estimates only. Never label these as published LCA factors."""
    reference_mass = (60 - 40.2) * 39734 / 1000
    return {
        key: {"factor_value": daily / reference_mass, "unit": "kgCO2e/kg_active_FeCl3",
              "status": "scenario_only", "source_id": "P03 v2 (INCOPA 2023 인용)",
              "page/table": "그림 I 일일 추정치 비례 환산"}
        for key, daily in zip(POSTER_ROUTES, (227, 277))
    }


def change(v, unit):
    """변화량을 감소/증가로 적는다. 음수를 절감처럼 보이지 않게."""
    if abs(v) < 1e-12:
        return "변화 없음"
    return f"{abs(v):,.{1 if abs(v) >= 1 else 4}f} {unit} {'감소' if v > 0 else '증가'}"
