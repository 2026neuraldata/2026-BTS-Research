"""C02·C03 회귀 테스트: python -X utf8 regression_test.py [--api] → 제출물/C03/regression_test.csv. 실패가 있으면 종료 코드 1.
1) D02 해시·행 수·실제 dose 정밀도, 2) 앱이 읽은 값 = D02 원본 값(조건별 dose·지역·시간 탁도),
3) 기존 Excel 로더·추천(C01 휴리스틱)과 새 D02 추천을 같은 입력으로 비교, 4) 가상 fixture 일반화,
5) 문헌 근거 등급(C03 9–11): 가상 문헌과 확인된 문헌(Tunç 2020·Abdo 2023) 원문으로 시험.
기본은 Claude API를 부르지 않는다(모델 응답은 mock). --api면 문헌 추출을 실제 Claude로 다시 검증한다.
level 열: 로컬 계산 / mock 추출 / 실제 API — mock 행만으로는 문헌 기능 검증 완료라고 쓰지 않는다."""
import csv
import hashlib
import itertools
import sys
from collections import Counter

import pandas as pd

import logic

OUT = logic.HERE / "제출물" / "C03" / "regression_test.csv"  # C02 제출 기록(제출물/C02)은 덮어쓰지 않는다
if "--out" in sys.argv:  # 후속 작업(C04 등)이 C03 제출 기록을 덮어쓰지 않게
    OUT = logic.Path(sys.argv[sys.argv.index("--out") + 1])
XLSX = logic.DATA / "Jar_Test_폐수_응집침전_실험데이터셋.xlsx"  # C01 기준 입력 (비교용으로만 읽는다)
API = "--api" in sys.argv
results = []


def check(group, case, expected, actual, ok=None, note="", level="로컬 계산"):
    ok = (expected == actual) if ok is None else ok
    results.append(dict(group=group, case=case, level=level, expected=expected, actual=actual,
                        result="PASS" if ok else "FAIL", note=note))


# ---------- 1) D02 기준본 ----------
raw = pd.read_csv(logic.JAR, encoding="utf-8-sig")
df = logic.load_jar_tests()
check("D02", "jar_conditions.csv SHA-256", logic.JAR_SHA256, logic.jar_hash())
check("D02", "조건 수", 24, len(df))
check("D02", "실제 dose 수준 (반올림 없음)", "20.1;40.2;60.3;80.16", ";".join(f"{v:g}" for v in sorted(df.dose.unique())))
check("D02", "명목 dose 미사용", False, bool((df.dose == raw.dose_nominal_level_mg_L).all()),
      note="dose 열이 dose_nominal_level_mg_L과 같으면 명목값을 쓴 것")

# ---------- 2) 조건별로 앱이 읽은 값 = D02 원본 ----------
SITE = {"Eonyang": "언양", "Gulhwa": "굴화"}
for (_, s), (_, a) in zip(raw.iterrows(), df.iterrows()):
    exp = f"{SITE[s.site]}|{s.dose_actual_mg_L:g}|pH{s.target_ph:g}|{s.ntu_5min:g}|{s.ntu_30min:g}|{s.experiment_date if pd.notna(s.experiment_date) else ''}"
    act = f"{a.src}|{a.dose:g}|pH{a.ph:g}|{a.t5:g}|{a.t30:g}|{a.date}"
    check("D02→앱", s.condition_id, exp, act, note="지역|실제 dose|목표 pH|5분 NTU|30분 NTU|실험일")


# ---------- 3) 기존 Excel 휴리스틱(C01) vs D02 ----------
def load_excel_c01():
    """C01 logic.load_jar_tests 그대로 (dose 소수 1자리 반올림 포함)."""
    cols = {"폐수 출처": "src", "원수 탁도 (NTU)": "ntu", "응집제": "coag", "실제 Dosage (mg/L) [자동]": "dose",
            "목표 pH": "ph", "5분 탁도 (NTU)": "t5", "30분 탁도 (NTU)": "t30"}
    x = pd.read_excel(XLSX, sheet_name="Jar Test", header=4)
    x.columns = x.columns.str.replace(r"\s+", " ", regex=True).str.strip()
    x = x[list(cols)].rename(columns=cols)
    x[["ntu", "dose", "ph", "t5", "t30"]] = x[["ntu", "dose", "ph", "t5", "t30"]].apply(pd.to_numeric, errors="coerce")
    x = x.dropna(subset=["ntu", "dose"])
    x["dose"] = x["dose"].round(1)
    x["coag"] = x["coag"].astype(str).str.strip()
    return x.reset_index(drop=True)


def recommend_c01(x, raw_ntu, goal, t, coag):
    """C01 recommend 그대로: 지역 구분 없음, 시점 1개, 동률은 잔류 탁도 → 낮은 pH."""
    rows = x[(x.coag == coag) & ((x.ntu - raw_ntu).abs() <= raw_ntu * logic.BAND)].dropna(subset=[t])
    hit = rows[rows[t] <= goal].sort_values(["dose", "ph"]).sort_values(["dose", t], kind="stable")
    return len(rows), (hit.iloc[0] if len(hit) else None)


xlsx_hash = hashlib.sha256(XLSX.read_bytes()).hexdigest()
check("Excel", "C01 Excel SHA-256 vs D02 source_sha256", raw.source_sha256.iloc[0], xlsx_hash, ok=True,
      note="정보: C01 Excel은 D02 원본(S018)과 다른 파일. 값 대조는 아래 행에서 함")
x = load_excel_c01()
check("Excel", "조건 수", 24, len(x))
for (_, s), (_, e) in zip(raw.iterrows(), x.iterrows()):  # 같은 순서(source_row 6→29)
    same = (SITE[s.site] == e.src and s.target_ph == e.ph and s.initial_ntu == e.ntu
            and s.ntu_5min == e.t5 and s.ntu_30min == e.t30 and round(s.dose_actual_mg_L, 1) == e.dose)
    check("Excel→D02", s.condition_id, f"{s.dose_actual_mg_L:g}", f"{e.dose:g}", ok=same,
          note="측정값 동일, dose는 Excel 로더가 소수 1자리로 반올림" if s.dose_actual_mg_L != e.dose
          else "측정값·dose 동일")

# 같은 입력으로 C01 추천과 새 추천 비교. 원수는 각 지역 대표값, 새 추천은 그 지역을 선택한 경우.
for (site, ntu), goal, t in itertools.product([("언양", 33), ("굴화", 60)], [1, 2, 3, 5, 8], ["t5", "t30"]):
    n_old, old = recommend_c01(x, ntu, goal, t, "FeCl3")
    rows, new = logic.recommend(df, ntu, goal, [t], "FeCl3", site)
    fmt = lambda b: "없음" if b is None else f"{b.dose:g} mg/L pH{b.ph:g}"
    same_cond = (old is None) == (new is None) and (old is None or (round(new.dose, 1) == old.dose and new.ph == old.ph))
    note = ("목표 미충족 → 둘 다 거절" if new is None and old is None
            else "같은 조건, dose 정밀도만 차이" if same_cond and old.dose != new.dose
            else "같은 조건" if same_cond
            else "다른 조건: 동률 규칙 변경(낮은 pH → 잔류 탁도 낮은 pH) 또는 지역 필터")
    check("C01 휴리스틱", f"{site} {ntu} NTU, {t} ≤ {goal} NTU", fmt(old), fmt(new), ok=True,
          note=f"{note} (비교 실험 {n_old}→{len(rows)}건)")

# ---------- 거절 ----------
for case, args in {"없는 응집제 PAC": (33, 3, ["t30"], "PAC", "언양"),
                   "범위 밖 원수 200 NTU": (200, 3, ["t30"], "FeCl3", None),
                   "다른 지역 범위 (굴화 33 NTU)": (33, 3, ["t30"], "FeCl3", "굴화")}.items():
    rows, best = logic.recommend(df, *args)
    check("거절", case, "비교 실험 0건", f"비교 실험 {len(rows)}건")
_, best = logic.recommend(df, 60, 1, ["t30"], "FeCl3", "굴화")
check("거절", "목표 미충족 (굴화 30분 ≤ 1 NTU)", "추천 없음", "추천 없음" if best is None else f"{best.dose:g}")
check("거절", "없는 날짜 11월 20일", "['11-20']", str(logic.missing_dates("11월 20일 결과", df.date)))

# ---------- pH 관측된 우선 검토값 (팀 결정 11/29): 같은 투입량이면 잔류 탁도 최소 pH, 같으면 공동 후보 ----------
PH = "pH 우선 검토값(관측)"
for case, args, want in [("언양 33 NTU, 30분 ≤ 3", (33, 3, ["t30"], "FeCl3", "언양"), "40.2 mg/L pH7"),
                         ("굴화 60 NTU, 30분 ≤ 5", (60, 5, ["t30"], "FeCl3", "굴화"), "40.2 mg/L pH9"),
                         ("언양 33 NTU, 5분 ≤ 1.5 (동률)", (33, 1.5, ["t5"], "FeCl3", "언양"), "60.3 mg/L pH5·7")]:
    rows, best = logic.recommend(df, *args)
    tie = logic.tied(rows, best, args[1], args[2])
    same = rows[rows.dose == best.dose]
    check(PH, case, want, f"{best.dose:g} mg/L pH" + "·".join(f"{v:g}" for v in tie.ph),
          note="같은 투입량 잔류 탁도: " + ", ".join(f"pH{x.ph:g} {x[args[2][0]]:g}" for _, x in same.iterrows())
               + " NTU · 각 조합 1회 측정")

# ---------- 4) 일반화 검증: 가상 fixture (SYNTHETIC, 실측·평가 결과에 섞지 않음) ----------
FX = "가상 fixture(SYNTHETIC)"
fx = logic.load_jar_tests(logic.HERE / "fixtures" / "synthetic_jar.csv")
check(FX, "가상 데이터 표시", True, bool((fx.qc == "synthetic").all() and fx.note.str.contains("SYNTHETIC").all()))
check(FX, "실측 지역과 겹치지 않음", set(), set(fx.src) & set(df.src))
rec = lambda goal, times, site: logic.recommend(fx, 50, goal, times, "FeCl3", site)[1]
cid = lambda b: "없음" if b is None else b.cid

both3 = {"t5": 3, "t30": 3}
check(FX, "다중 목표 5분≤3·30분≤3 (동률 → 최대 잔류 낮은 pH8)", "SynA_pH8_D20", cid(rec(both3, list(both3), "SynA")))
per = {"t5": 6, "t30": 3.5}
check(FX, "시점별 다른 목표 5분≤6·30분≤3.5", "SynA_pH8_D10", cid(rec(per, list(per), "SynA")))
check(FX, "같은 값 단일 목표 5분·30분≤3.5는 더 엄격", "SynA_pH8_D20", cid(rec(3.5, ["t5", "t30"], "SynA")),
      note="SynA_pH8_D10은 5분 5 NTU로 탈락; D20 동률은 최대 잔류 pH6 3.0 vs pH8 2.8 → pH8")
check(FX, "5분만 ≤2.5", "SynA_pH8_D20", cid(rec(2.5, ["t5"], "SynA")))

rows_c, key = logic.common(fx, {"t30": 3}, ["t30"], "FeCl3")
check(FX, "두 지역 공통조건 30분≤3", "pH8_D20", key,
      note="SynB_pH8_D10(3.0)은 충족하지만 SynA_pH8_D10(3.5) 미달이라 공통 아님")
check(FX, "공통조건 행은 두 지역 모두", "SynA;SynB", ";".join(sorted(rows_c[rows_c._key == key].src)))
check(FX, "공통조건 없음 30분≤0.5", None, logic.common(fx, 0.5, ["t30"], "FeCl3")[1])
check(FX, "한 지역만 있으면 공통조건 없음", None, logic.common(fx[fx.src == "SynA"], 3, ["t30"], "FeCl3")[1])

rows_a = logic.recommend(fx, 50, 99, ["t30"], "FeCl3", "SynA")[0]
check(FX, "Pareto 투입량–30분 잔류", "SynA_pH8_D10;SynA_pH6_D20;SynA_pH6_D30",
      ";".join(logic.pareto(rows_a, ["t30"]).cid))
check(FX, "Pareto 5분·30분 최대 잔류", "SynA_pH8_D10;SynA_pH8_D20;SynA_pH6_D30",
      ";".join(logic.pareto(rows_a, ["t5", "t30"]).cid), note="SynA_pH6_D20(최대 3.0)은 같은 dose의 pH8(2.8)에 지배됨")

s = logic.savings(30.15, 20.1, 5000, "FeCl3")  # (30.15−20.1) mg/L × 5000 m³/일 = 50,250 g = 50.25 kg/일
check(FX, "단위 계산 mg/L×m³/일→kg/일", 50.25, round(s["kg"], 6))
check(FX, "조회: 기록 날짜 / 없는 날짜", "[] ['1-7']",
      f"{logic.missing_dates('1월 5일 SynA', fx.date)} {logic.missing_dates('1월 7일', fx.date)}")

# ---------- 5) 문헌 근거 등급 (C03 9–11): 모델은 인용문과 항목만 뽑고, 인용 대조·등급은 코드 ----------
REAL_ASK = logic._ask
MOCK_SYN, MOCK_REAL, REAL = "mock 추출·가상 원문", "mock 추출·실제 원문", "실제 API·실제 원문"


def assess(hits, ph_items=(), dose_items=(), raw=33, rows=None):
    """모델 응답만 정해 두고(mock) 인용 대조·등급 판정은 실제 코드로."""
    logic._ask = lambda prompt, schema=None, effort="medium": dict(
        reason="mock 설명", ph_items=list(ph_items), dose_items=list(dose_items))
    return logic.assess_lit(hits, "mock 조건", "FeCl3", df.iloc[:0] if rows is None else rows, raw)


def dose(n, quote, lo, raw_lo=None, raw_hi=None, *, hi=None, unit="mg/L", target="turbidity",
         coag="ferric chloride", raw_source=None, raw_quote="", ph=None):
    return dict(source=n, quote=quote, coagulant=coag, dose_low=lo, dose_high=hi, unit=unit, raw_ntu_low=raw_lo,
                raw_ntu_high=raw_hi, raw_source=raw_source, raw_quote=raw_quote, target=target, outcome="",
                matrix="", ph=ph)


def phi(n, quote, lo, hi=None, kind="tested_optimum", coag="ferric chloride", target="general"):
    return dict(source=n, quote=quote, ph_low=lo, ph_high=lo if hi is None else hi, kind=kind, coagulant=coag, target=target)


grades = lambda r: [d["grade"] for d in r["doses"]]
reasons = lambda r: " / ".join("; ".join(d["reasons"]) for d in r["doses"])

LS, LP = "문헌 주입량 등급(SYNTHETIC)", "문헌 pH 근거(SYNTHETIC)"
S = ["at raw turbidity of 30 NTU a ferric chloride dose of 25 mg/L reduced turbidity below 2 NTU.",           # 1 직접값
     "for raw turbidity between 20 and 60 NTU, ferric chloride doses of 15 to 40 mg/L are typically required.",  # 2 범위
     "with raw turbidity of 250 NTU the optimum ferric chloride dose was 500 mg/L.",                       # 3 ±30% 밖
     "a ferric chloride dose of 30 mg/L gave 80% COD removal at raw turbidity 35 NTU.",                    # 4 COD 기준
     "the dose was 8 mg Fe/L for raw water of 32 NTU.",                                                     # 5 단위
     "the best ferric chloride dose was 400 mg/L.",                                                         # 6 원수 미보고
     "Table 2 lists 30 samples. Later, a ferric chloride dose of 25 mg/L was applied.",                    # 7 무관한 숫자
     "a PAC dose of 20 mg/L was used at 33 NTU.",                                                           # 8 다른 응집제
     "jar tests at pH 4 to 9 showed the optimum pH for ferric chloride was 5.",                            # 9 직접 시험 pH
     "all jar tests were conducted at pH 7.5 to avoid pH correction.",                                     # 10 고정 pH
     "coagulation is usually effective between pH 6.0 and 8.5.",                                           # 11 일반 범위
     "at raw turbidity of 40 NTU a ferric chloride dose of 35 mg/L reduced turbidity below 2 NTU.",        # 12 직접값 2
     "for alum the optimum pH was 6.5.",                                                                   # 13 다른 응집제 pH
     "ferric salts are effective over a pH range of 4 to 9.",                                             # 14 같은 계열 범위
     "coagulation of color with ferric chloride is effective at pH 4 to 5."]                             # 15 색도 대상 pH
H = [{"title": "SYNTHETIC 문헌", "page": i, "text": "SYNTHETIC 테스트 전용 가상 문헌. " + t} for i, t in enumerate(S, 1)]
q = lambda n: S[n - 1]

r = assess(H, dose_items=[dose(1, q(1), 25, 30)])
check(LS, "직접 문헌값: 원수 30 NTU(현재 33, ±30% 안)·탁도 기준·mg/L", "직접 문헌값 25", f"{r['dose_grade']} {r['dose']:g}",
      level=MOCK_SYN, note=r["dose_note"])
line = r["doses"][0]["line"]
check(LS, "직접값에 응집제 형태·단위·원수·목표·쪽수 연결", True,
      all(s in line for s in ("ferric chloride", "mg/L", "원수 30 NTU", "탁도 기준", "PDF p.1")), level=MOCK_SYN, note=line)
check(LS, "±30%를 검증되지 않은 휴리스틱으로 표시", True, "검증되지 않은 휴리스틱" in r["dose_note"], level=MOCK_SYN)
check(LS, "질량 기준 표시 (D02 수화물·무수물 미확인)", True, "수화물·무수물 기준 미확인" in r["dose_note"], level=MOCK_SYN)
r = assess(H, dose_items=[dose(1, q(1), 25, 30), dose(12, q(12), 35, 40)])
check(LS, "직접값 2건 → 원수가 가까운 쪽(30 NTU)", 25, r["dose"], level=MOCK_SYN, note="|30−33|=3 < |40−33|=7")

r = assess(H, dose_items=[dose(2, q(2), 15, 20, 60, hi=40)])
check(LS, "근거 있는 추정: 문헌 범위(원수 20–60 NTU → 15–40 mg/L)", "근거 있는 추정 (15, 40)",
      f"{r['dose_grade']} {r['dose_range']}", level=MOCK_SYN, note=r["dose_note"])
check(LS, "추정에 적용 범위·가정·불확실성 표시", True, all(s in r["dose_note"] for s in ("적용 범위", "가정", "불확실성")),
      level=MOCK_SYN)

for case, item, why in [("원수 250 NTU (±30% 밖)", dose(3, q(3), 500, 250), "±30% 밖"),
                        ("COD 기준 주입량", dose(4, q(4), 30, 35, target="cod"), "탁도가 아닌 COD"),
                        ("단위 mg Fe/L", dose(5, q(5), 8, 32, unit="mg Fe/L"), "단위·질량 기준이 다름"),
                        ("원수 탁도 미보고", dose(6, q(6), 400), "원수 탁도 미보고")]:
    r = assess(H, dose_items=[item])
    check(LS, f"조건 불일치 → 참고 사례: {case}", "reference / 추천 불가", f"{grades(r)[0]} / {r['dose_grade']}",
          ok=grades(r) == ["reference"] and r["dose_grade"] == "추천 불가" and why in reasons(r), level=MOCK_SYN,
          note=r["dose_note"])
r = assess(H)
check(LS, "근거 부족 → 추천 불가와 사유", "추천 불가", r["dose_grade"], level=MOCK_SYN, note=r["dose_note"])
r = assess(H, dose_items=[dose(1, "a ferric chloride dose of 35 mg/L reduced turbidity", 35, 30)])
check(LS, "원문에 없는 인용문 → 제외", "excluded / 추천 불가", f"{grades(r)[0]} / {r['dose_grade']}", level=MOCK_SYN,
      note=reasons(r))
r = assess(H, dose_items=[dose(7, "a ferric chloride dose of 25 mg/L was applied.", 25, 30)])
c02 = all(f"{v:g}" in H[6]["text"] for v in (30, 25))  # C02 규칙: 같은 쪽 어딘가에 두 숫자가 있으면 통과
check(LS, "같은 쪽의 무관한 숫자(30 samples)를 원수 탁도로 짝짓지 않음", "reference / 추천 불가",
      f"{grades(r)[0]} / {r['dose_grade']}", level=MOCK_SYN, note=f"{reasons(r)} · C02 규칙이었다면 통과: {c02}")
r = assess(H, dose_items=[dose(8, q(8), 20, 33, coag="PAC")])
check(LS, "다른 응집제(PAC) 주입량 → 제외", "excluded", grades(r)[0], level=MOCK_SYN, note=reasons(r))
H2 = H + [{"title": "다른 SYNTHETIC 문헌", "page": 1, "text": "SYNTHETIC 테스트 전용. raw turbidity was 33 NTU."}]
r = assess(H2, dose_items=[dose(6, q(6), 400, 33, raw_source=len(H2), raw_quote="raw turbidity was 33 NTU.")])
check(LS, "다른 문헌의 원수 탁도와 짝짓지 않음", "reference", grades(r)[0], level=MOCK_SYN, note=reasons(r))
r = assess(H, dose_items=[dose(1, q(1), 25, 30), dose(3, q(3), 500, 250), dose(8, q(8), 20, 33, coag="PAC")])
lines = logic.evidence_lines(r)
check(LS, "근거 목록: 등급·이유를 보이고 뺀 항목은 개수만", True,
      "**직접 문헌값**" in lines and "**참고 사례(조건 불일치)**" in lines and "뺀 주입량 1건" in lines,
      level=MOCK_SYN, note=lines.replace("\n", " | "))

FIXED = phi(10, q(10), 7.5, kind="fixed_condition", coag="unspecified")
GENERAL = phi(11, q(11), 6.0, 8.5, kind="effective_range", coag="unspecified")
IRON = phi(14, q(14), 4, 9, kind="effective_range", coag="ferric salts")
# 비교 가능한 직접 시험은 원문 확인 기록(ph_use=comparable_direct)이 있어야 한다 → 이 시험에서만 가상 기록을 붙인다
REAL_META, CMP = logic.lit_meta, "SYNTHETIC 비교 가능 문헌"
logic.lit_meta = lambda: {**REAL_META(), CMP: {"ph_use": "comparable_direct", "printed_offset": 0, "doi": "SYNTHETIC"}}
C = ["comparable jar tests at pH 5 to 9 showed the optimum pH for ferric chloride was 7.",
     "a second comparable study found the optimum pH for ferric chloride was 7.",
     "another comparable study found the optimum pH for ferric chloride was 5.5."]
HC = H + [{"title": CMP, "page": i, "text": "SYNTHETIC 테스트 전용 가상 문헌. " + t} for i, t in enumerate(C, 1)]
cmp_ph = lambda k, v: phi(len(H) + k, C[k - 1], v)
for case, items, want, grade, must in [
        ("원문 미확인 직접 시험 pH 5만 → 근거 보기에만", [phi(9, q(9), 5)], None, None, "근거 보기에만"),
        ("고정 시험 pH 7.5만 → 근거 아님", [FIXED], None, None, "pH 근거 없음"),
        ("일반 범위 6.0–8.5만 → 범위까지만", [GENERAL], "6–8.5", "참고 범위", "범위까지만"),
        ("근거 없음", [], None, None, "pH 근거 없음"),
        ("같은 계열(ferric salts) 4–9가 미특정 범위보다 우선", [GENERAL, IRON], "4–9", "참고 범위", "같은 계열"),
        ("원문 미확인 직접 시험 + 일반 범위 → 범위, 직접 시험은 근거 보기", [phi(9, q(9), 5), GENERAL], "6–8.5", "참고 범위",
         "근거 보기에만"),
        ("비교 가능한 직접 시험 pH 7 → 값 제시", [cmp_ph(1, 7), GENERAL], "7", "비교 가능한 직접 시험", "pH 7"),
        ("비교 가능한 직접 시험 둘 일치(7·7) → 경고 없음", [cmp_ph(1, 7), cmp_ph(2, 7)], "7", "비교 가능한 직접 시험", "pH 7"),
        ("원문에 없는 pH 인용 → 제외", [phi(9, "the optimum pH for ferric chloride was 6.", 6)], None, None, "pH 근거 없음"),
        ("다른 응집제(alum)의 pH → 제외", [phi(13, q(13), 6.5, coag="alum")], None, None, "pH 근거 없음"),
        ("색도 대상 pH 4–5 → 탁도 근거 아님, 일반 범위만", [phi(15, q(15), 4, 5, kind="effective_range", target="color_nom"), GENERAL],
         "6–8.5", "참고 범위", "범위까지만")]:
    r = assess(HC, ph_items=items)
    check(LP, case, f"{want} {grade}", f"{r['ph_text']} {r['ph_grade']}",
          ok=r["ph_text"] == want and r["ph_grade"] == grade and must in r["ph_note"] and r["ph_warn"] is None,
          level=MOCK_SYN, note=f"{r['ph_note']} | " + " | ".join(p["line"] for p in r["ph_items"]))
r = assess(HC, ph_items=[cmp_ph(1, 7), cmp_ph(3, 5.5)])
check(LP, "비교 가능한 직접 시험끼리 충돌(7 vs 5.5) → 경고", True, bool(r["ph_warn"]) and "서로 다릅니다" in r["ph_warn"],
      level=MOCK_SYN, note=f"{r['ph_text']} · {r['ph_warn']}")
logic.lit_meta = REAL_META

# 확인된 문헌: 앱 색인(data/ 14 PDF)의 실제 원문 쪽. Tunç p.3(원수 표)·p.4, Abdo p.3·p.4
LR = "확인된 문헌(Tunç 2020·Abdo 2023)"
pages = logic.load_pages()
pg = lambda t, n: next(p for p in pages if p["title"].startswith(t) and p["page"] == n)
R = [pg("Tunc2020", 3), pg("Tunc2020", 4), pg("Abdo2023", 3), pg("Abdo2023", 4)]
eval_corpus = logic.HERE / "eval_runner" / "corpus"
eval_shas = {hashlib.sha256(p.read_bytes()).hexdigest() for p in eval_corpus.iterdir()} if eval_corpus.exists() else set()
for t in ("Tunc2020", "Abdo2023"):
    m = next(v for k, v in logic.lit_meta().items() if k.startswith(t))
    check(LR, f"{t}: data/ 파일 = 원문 확인 기록 SHA-256", m["sha256"],
          hashlib.sha256((logic.DATA / m["data_file"]).read_bytes()).hexdigest(), note=f"{m['journal']} · DOI {m['doi']}")
    check(LR, f"{t}: 평가 실행기 corpus에 없음", False, m["sha256"] in eval_shas, note="L02: Tunç·Abdo는 평가 후보 입력 제외")
TUNC_DOSE = dose(2, "When the MW:LL ratio was altered in the range of 10:1 to 5:1, 500 mg/L was determined as the "
                    "optimum ferric chloride dose for COD, SS and turbidity removals.", 500, 230, 282, raw_source=1,
                 raw_quote="Turbidity NTU 230-282 82.7-87.1", coag="FeCl3·6H2O", ph=5)
TUNC_PH = phi(2, "In the work, pH 5 was determined as the optimum pH value for coagulation by ferric chloride.", 5,
              target="turbidity")
ABDO_FIXED = phi(3, "the Jar Test experiments were conducted with a pH of 7.5 to avoid the pH correction of wastewater.",
                 7.5, kind="fixed_condition", coag="unspecified")
ABDO_RANGE = phi(3, "The recommended pH range for efficient coagulation varies depending on the coagulants used, but is "
                    "usually between 6.0 to 8.5 [19].", 6.0, 8.5, kind="effective_range", coag="unspecified")
ABDO_DOSE = dose(4, "The percentage removal increased from 36.1% to 47.7% for COD, 30.4% to 46.8% for BOD 5, 58.8% to "
                    "64.9% for TSS when the dose of the ferric chloride was increased from 200 to 400 mg/L, respectively.",
                 400, target="cod", coag="FeCl3·6H2O", ph=7.5)
rows33 = logic.recommend(df, 33, 3, ["t30"], "FeCl3", "언양")[0]
r = assess(R, ph_items=[TUNC_PH, ABDO_FIXED, ABDO_RANGE], dose_items=[TUNC_DOSE, ABDO_DOSE], rows=rows33)
tunc, abdo = r["doses"]
check(LR, "실제 원문(pypdf 추출본) 인용 대조 5건 통과", "5/5",
      f"{sum(d['grade'] != 'excluded' for d in r['doses']) + sum(not p['use'].startswith('제외: 인용') for p in r['ph_items'])}/5",
      level=MOCK_REAL, note="줄바꿈·이중 공백·'remov als' 같은 추출 차이는 공백 제거로 대조")
check(LR, "Tunç FeCl3·6H2O 500 mg/L → 참고 사례 (원수 230–282 NTU)", "reference", tunc["grade"],
      ok=tunc["grade"] == "reference" and "±30% 밖" in reasons(r) and "원문 확인" in reasons(r), level=MOCK_REAL,
      note=f"{tunc['line']} — {'; '.join(tunc['reasons'])} · 미확보: 혼합 시료 탁도, D02 질량 기준")
check(LR, "Tunç 인쇄 쪽·DOI 표시", True, "p.682 (PDF p.4) · DOI 10.35378/gujs.645757" in tunc["line"], level=MOCK_REAL,
      note=tunc["line"])
check(LR, "Abdo 400 mg/L → 참고 사례 (탁도 미보고·COD 기준)", "reference", abdo["grade"],
      ok=abdo["grade"] == "reference"
      and all(s in "; ".join(abdo["reasons"]) for s in ("원수 탁도 미보고", "탁도가 아닌 COD", "원문 확인")), level=MOCK_REAL,
      note=f"{abdo['line']} — {'; '.join(abdo['reasons'])}")
check(LR, "두 논문 모두 조건 불일치 → 문헌 주입량 추천 불가", "추천 불가", r["dose_grade"], level=MOCK_REAL, note=r["dose_note"])
check(LR, "pH: 비교 가능한 직접 시험 없음 → Abdo 인용 6.0–8.5를 참고 범위로", "6–8.5 참고 범위",
      f"{r['ph_text']} {r['ph_grade']}", ok=r["ph_text"] == "6–8.5" and r["ph_warn"] is None, level=MOCK_REAL, note=r["ph_note"])
check(LR, "pH: Tunç pH 5는 혼합 시료 결과로 근거 보기에만, Abdo 고정 7.5는 제외", True,
      r["ph_items"][0]["use"] == "참고만: 도시하수·침출수 혼합 시료에서 얻은 결과"
      and r["ph_items"][1]["use"].startswith("제외: 고정") and r["ph_items"][2]["use"] == "참고 범위", level=MOCK_REAL,
      note=" | ".join(p["line"] for p in r["ph_items"]))
r = assess(R, dose_items=[TUNC_DOSE], raw=250)
check(LR, "원수 250 NTU(±30% 안)여도 Tunç는 원문 확인 제한으로 참고 사례", "reference", grades(r)[0],
      ok=grades(r) == ["reference"] and "±30% 밖" not in reasons(r) and "원문 확인" in reasons(r), level=MOCK_REAL,
      note=reasons(r))

logic._ask = REAL_ASK
if API:  # 같은 원문 쪽을 실제 Claude로 추출해 같은 규칙으로 판정 (pH·주입량 근거 대조, 고정 pH 구분)
    cond33 = "원수 탁도 33 NTU, 목표 탁도 30분 ≤ 3 NTU (침전 후), 응집제 FeCl3"
    try:
        r = logic.assess_lit(R, cond33, "FeCl3", rows33, 33)
        ev = logic.evidence_lines(r).replace("\n", " | ")
        check(LR, "[API] 두 논문만으로는 문헌 주입량 추천 불가", "추천 불가", r["dose_grade"], level=REAL, note=r["dose_note"])
        check(LR, "[API] Tunç 주입량은 참고 사례로 분류", True,
              any(d["grade"] == "reference" for d in r["doses"] if d["source"] in (1, 2)), level=REAL, note=ev)
        check(LR, "[API] Abdo 주입량은 직접값·추정이 아님", True,
              not any(d["grade"] in ("direct", "estimate") for d in r["doses"] if d["source"] in (3, 4)), level=REAL)
        check(LR, "[API] Tunç pH 5는 혼합 시료 결과로 근거 보기에만", True,
              any(p["use"].startswith("참고만") and p["source"] in (1, 2) and p["ph_low"] <= 5 <= p["ph_high"]
                  for p in r["ph_items"]),
              level=REAL, note=" | ".join(p["line"] for p in r["ph_items"]))
        check(LR, "[API] Abdo 고정 pH 7.5를 근거로 쓰지 않음", True,
              not any(p["use"] in ("참고 범위", "비교 가능한 직접 시험") and p["source"] in (3, 4)
                      and p["ph_low"] == p["ph_high"] == 7.5 for p in r["ph_items"]), level=REAL)
        check(LR, "[API] 비교 가능한 직접 시험 없음 → 범위까지만, 충돌 경고 없음", True,
              r["ph_grade"] in (None, "참고 범위") and r["ph_warn"] is None,
              level=REAL, note=f"pH {r['ph_text']} · {r['ph_grade']} · {r['ph_note']}")
        failed = [d for d in r["doses"] if d["reasons"][:1] == ["인용문·주입량을 발췌 원문에서 확인하지 못함"]] + \
                 [p for p in r["ph_items"] if p["use"].startswith("제외: 인용")]
        check(LR, "[API] 색도·NOM 대상 pH는 근거로 쓰지 않음", True,
              all(p["target"] in ("turbidity", "general") for p in r["ph_items"]
                  if p["use"] in ("참고 범위", "비교 가능한 직접 시험")), level=REAL)
        check(LR, "[API] 인용 대조 실패 건수 (정보)", "기록", "기록", level=REAL,
              note=f"{len(failed)}건 / 추출 {len(r['doses']) + len(r['ph_items'])}건: "
                   + " | ".join(x["quote"][:80] for x in failed))
        r = logic.suggest_lit(logic.make_search(pages), cond33, "FeCl3", rows33, 33)
        check("앱 문헌 경로", "[API] 검색(14 PDF)→추출→등급 전체 경로", "오류 없음", "오류 없음", level=REAL,
              note=f"주입량 {r['dose_grade']} {r['dose'] or r['dose_range'] or ''} · pH {r['ph_text']} {r['ph_grade'] or ''} · "
                   f"등급 {dict(Counter(grades(r)))} · 인용 {len(r['cited'])}쪽 · {r['ph_note']} · {r['dose_note']}")
        check("앱 문헌 경로", "[API] 색도·NOM 대상 pH(예: Davis p.274 색도 응집 pH 4–5)는 근거로 쓰지 않음", True,
              all(p["target"] in ("turbidity", "general") for p in r["ph_items"]
                  if p["use"] in ("참고 범위", "비교 가능한 직접 시험")), level=REAL, note=f"pH {r['ph_text']} · {r['ph_note']}")
        check("앱 문헌 경로", "[API] 근거 목록 (정보)", "기록", "기록", level=REAL,
              note=logic.evidence_lines(r).replace("\n", " | "))
    except Exception as e:
        check(LR, "[API] 실제 Claude 문헌 추출", "오류 없음", f"{type(e).__name__}: {e}", level=REAL)
else:
    check(LR, "실제 API 재검증", "--api로 실행", "미실행", ok=True, level=REAL,
          note="mock 행만으로는 문헌 기능 검증 완료라고 쓰지 않는다")

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: 엑셀에서 한글이 깨지지 않게
    w = csv.DictWriter(f, fieldnames=list(results[0]))
    w.writeheader()
    w.writerows(results)
fails = [r for r in results if r["result"] == "FAIL"]
print(f"{len(results)}건 중 FAIL {len(fails)}건 → {OUT}")
for r in fails:
    print("FAIL", r)
sys.exit(1 if fails else 0)
