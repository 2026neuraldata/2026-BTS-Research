import datetime as dt

import anthropic
import streamlit as st

import energy
import logic

st.set_page_config(page_title="BTS 응집공정")


@st.cache_resource(show_spinner="문헌 색인을 준비하는 중… (처음 한 번)")
def library():
    return logic.make_search(logic.load_pages())


def why(e):
    if isinstance(e, anthropic.AuthenticationError):
        return "API 키 인증에 실패했습니다. .env의 키를 확인하세요."
    if isinstance(e, anthropic.APIConnectionError):
        return "Claude API에 연결하지 못했습니다. 인터넷 연결을 확인하세요."
    return f"{type(e).__name__}: {e}"


def md(text):
    # Streamlit 마크다운은 $…$를 수식, ~…~를 취소선으로 그려서 "pH 4~9 … 5.5~7" 같은 범위가 깨진다
    return text.replace("$", r"\$").replace("~", r"\~")


def source_lines(pages):
    return "\n".join(f"- [{p['n']}] {p['title']} — {logic.page_label(p)}" for p in pages)


df = logic.load_jar_tests()
TNAME = {"t5": "5분", "t30": "30분"}

st.title("응집공정 추천")
if logic.jar_hash() != logic.JAR_SHA256:
    st.warning("data/jar_conditions.csv가 D02 기준본(SHA-256 557c98…)과 다릅니다. 결과를 평가·보고에 쓰지 마세요.")
st.caption("Jar Test 실험 데이터와 수처리 문헌을 근거로 응집제 주입량과 목표 pH를 제안합니다.")
# 흰 입력창(#fff)과 배경(#f4f6f7)의 대비가 1.08:1이라 칸이 잘 안 보인다 → 테두리만 진하게.
# #7d8b93은 배경 대비 3.2:1, 입력창 대비 3.5:1 (WCAG 비텍스트 3:1). 테마 색은 그대로 둔다.
st.markdown("<style>[data-baseweb='input'], [data-baseweb='select'] > div, [data-baseweb='textarea']"
            "{border-color:#7d8b93 !important}"
            # 세그먼트 버튼 좌우 여백을 줄여 칸 안에 들어가게 (Streamlit 1.66 button kind 기준)
            "button[kind^='segmented_control']{padding-left:.7rem;padding-right:.7rem}</style>",
            unsafe_allow_html=True)
rec_tab, ask_tab = st.tabs(["원수 → 추천", "문헌 질문"])

with rec_tab:
    # st.form이 아니라 테두리 칸: 폼 안 위젯은 제출 전까지 다시 그려지지 않아, 지역을 바꿔도
    # '두 지역 공통 조건' 체크박스를 바로 켜고 끌 수 없다. 추천·문헌 호출은 여전히 버튼을 눌렀을 때만.
    with st.container(border=True):
        # 필수(①②) → 선택(③④) 순. 같은 성격끼리 한 행, 라벨은 "항목 (단위)", 긴 설명은 ⓘ 툴팁으로.
        st.markdown("**① 원수와 목표** :primary-badge[필수]")
        a, b, c = st.columns(3)
        raw = a.number_input("원수 탁도 (NTU)", min_value=0.1, value=33.0, step=1.0, format="%g")
        goals = {"t5": b.number_input("5분 목표 (NTU 이하)", min_value=0.1, value=None, step=0.5, format="%g",
                                      placeholder="비우면 평가 안 함",
                                      help="5분·30분 중 하나 이상 넣으세요. 넣은 시점을 모두 충족해야 추천합니다."),
                 "t30": c.number_input("30분 목표 (NTU 이하)", min_value=0.1, value=3.0, step=0.5, format="%g",
                                       placeholder="비우면 평가 안 함",
                                       help="5분·30분 중 하나 이상 넣으세요. 넣은 시점을 모두 충족해야 추천합니다.")}

        st.markdown("**② 비교할 Jar Test** :primary-badge[필수]")
        # 선택지가 적은 단일 선택 → 둘 다 세그먼트 (required: 선택 해제로 빈 값이 되지 않게).
        # 지역은 버튼 3개라 1/3 칸에서 넘쳐 가로 스크롤(오른쪽 페이드)이 생겼다 → 칸을 넓히고 wrap=True로
        # 그래도 좁은 화면(태블릿 세로)에서는 잘리지 않고 다음 줄로 넘긴다.
        a, b, _ = st.columns([2, 1, 1])
        site = a.segmented_control("지역", ["언양", "굴화", "두 지역 모두"], default="언양", required=True, wrap=True,
                                   help="다른 지역 실험 결과가 이 원수에 맞는지는 검증되지 않았습니다.")
        both_sites = site == "두 지역 모두"
        # 지역 바로 아래: 두 지역을 볼 때만 의미가 있어 그 외에는 비활성화
        want_common = a.checkbox("두 지역 공통 조건도 찾기", disabled=not both_sites,
                                 help="'두 지역 모두'를 고르면 쓸 수 있습니다. 언양·굴화 모두에서 목표를 충족한 같은 "
                                      "설계조건(목표 pH·투입량 수준)을 찾습니다. 각 지역 자기 원수 실험 기준이며 "
                                      "원수 ±30%는 쓰지 않습니다.") and both_sites  # 체크한 채 지역을 바꿔도 무시
        coag = b.segmented_control("응집제", sorted(df.coag.unique()), default=sorted(df.coag.unique())[0],
                                   required=True, wrap=True,  # 응집제가 데이터에 추가되면 버튼이 늘어난다 (PAC, Alum 등)
                                   help="Jar Test를 한 응집제만 고를 수 있습니다. 다른 응집제는 추가 Jar Test가 필요합니다.")

        st.markdown("**③ 변화 계산** :gray-badge[선택]")  # 증가도 나오므로 '절감'이라 하지 않음
        a, b, _ = st.columns(3)
        cur = a.number_input("현재 운전 주입량 (mg/L)", min_value=0.0, value=None, step=1.0, format="%g",
                             placeholder="예: 60",  # 숫자만 쓰면 입력한 값처럼 보여 비운 채 제출하게 된다
                             help="넣으면 추천 주입량과 비교해 약품량·약품 제조 탄소의 변화를 가정 시나리오로 계산합니다. "
                                  "현재 주입량이 같은 목표를 충족하는지는 확인하지 않습니다.")
        flow = b.number_input("처리유량 (m³/일)", min_value=1.0, value=10000.0, step=1000.0, format="%g")

        st.markdown("**④ 참고 정보** :gray-badge[선택]")
        a, b, c = st.columns([1, 1, 2])
        ph0 = a.number_input("현재 pH", min_value=0.0, max_value=14.0, value=None, step=0.1, format="%g",
                             placeholder="7.2", help="문헌 검색과 설명에만 씁니다. 추천 pH는 실험 잔류 탁도로 고릅니다.")
        temp = b.number_input("수온 (℃)", value=None, step=1.0, format="%g", placeholder="18",
                              help="문헌 검색과 설명에만 씁니다.")
        memo = c.text_input("특이사항", placeholder="강우 직후, 조류 발생기", help="문헌 검색과 설명에만 씁니다.")
        submitted = st.button("추천 받기", type="primary", width="stretch")

    goal = {t: v for t, v in goals.items() if v is not None}
    if submitted and not goal:
        st.error("5분 또는 30분 목표 탁도를 하나 이상 넣으세요.")
    elif submitted:
        times = list(goal)
        when = " · ".join(f"{TNAME[t]} ≤ {v:g}" for t, v in goal.items()) + " NTU"
        rows, best = logic.recommend(df, raw, goal, times, coag, None if site == "두 지역 모두" else site)
        com = logic.common(df, goal, times, coag) if want_common else None
        cond = ", ".join(filter(None, [
            f"원수 탁도 {raw:g} NTU", f"목표 탁도 {when} (침전 후)", f"응집제 {coag}",
            best is not None and f"추천 주입량 {best.dose:g} mg/L",
            ph0 is not None and f"현재 pH {ph0:g}", temp is not None and f"수온 {temp:g}℃",
            memo.strip() and f"특이사항: {memo.strip()}"]))
        st.session_state.rec = dict(raw=raw, goal=goal, times=times, when=when, coag=coag, site=site, rows=rows,
                                    best=best, cond=cond, cur=cur, flow=flow, com=com)
        st.session_state.decision = None  # 새 추천이면 이전 판단은 지운다

    r = st.session_state.get("rec")
    if r:
        rows, best, times, cur = r["rows"], r["best"], r["times"], r["cur"]
        n = len(rows)
        if r["site"] == "두 지역 모두":
            st.warning("두 지역 실험을 함께 봅니다. 지역 간 전이 가능성은 검증되지 않았으므로 참고용으로만 쓰세요.")
        # 기준이 추천보다 적어도 계산한다: 증가도 보여야 한다 (음수를 절감처럼 숨기지 않음)
        s = energy.compare(cur, best.dose, r["flow"], r["coag"]) if best is not None and cur is not None else None
        a, b = st.columns(2)
        with a.container(border=True):  # 실험 쪽은 로컬 계산이라 문헌 답을 기다리지 않고 먼저 보인다
            st.markdown("**우리 실험 데이터**")
            st.metric("추천 주입량", f"{best.dose:g} mg/L" if best is not None else "—")
            st.caption(f"{best.src} · {r['coag']} · 탁도 실측 "
                       + " · ".join(f"{TNAME[t]} {best[t]:g}" for t in times) + " NTU"
                       if best is not None
                       else f"실험 최대 {rows.dose.max():g} mg/L로도 미달" if n else "비교 실험 없음")
            tie = logic.tied(rows, best, r["goal"], times)  # 같은 투입량·잔류 탁도면 공동 후보
            st.metric("pH 우선 검토값 (관측)", " · ".join(f"{p:g}" for p in tie.ph) if best is not None else "—")
            st.caption(("공동 후보 (잔류 탁도 같음) · " if len(tie) > 1 else f"조정 후 실측 {best.ph_adj:g} · ")
                       + "각 조합 1회 측정" if best is not None else "추천 실험 없음")
        if best is not None:  # 절감 효과도 로컬 계산이라 문헌 칸(b)보다 먼저 그린다. 화면에서는 두 카드 바로 아래
            with st.container(border=True):  # 계산할 수 없어도 칸은 남긴다. 위 카드처럼 —와 이유를 보인다
                st.markdown("**추천대로 조정하면 · 하루 기준 · 가정 비교**" + (
                    f" ({cur:g} → {best.dose:g} mg/L, {r['flow']:,.0f} m³/일)" if s else ""))
                # 2×2: 4칸 한 줄이면 칸 폭 156px라 "(kgCO₂e)" 라벨이 잘림 (11/30 브라우저 확인). 두 경로는 같은 줄에
                m1, m4 = st.columns(2)  # a·b는 위 카드 칸이라 다른 이름을 쓴다
                m2, m3 = st.columns(2)
                # 단위·감소/증가는 라벨에 둔다. 값에 다 쓰면 칸에서 잘려 "…"가 붙는다
                way = lambda v: "감소" if v > 0 else "증가" if v < 0 else "변화"  # noqa: E731
                m1.metric(f"{r['coag']} {way(s['d_kg']) if s else '변화'} (kg)", f"{abs(s['d_kg']):,.1f}" if s else "—")
                routes = s["routes"] if s else []
                for i, m in enumerate((m2, m3)):
                    x = sorted(routes, key=lambda item: item["d_c"])[i] if routes else None
                    m.metric(f"제조 배출량 차이 · {('하한', '상한')[i]} (kgCO₂e/일)",
                             f"{x['d_c']:,.1f}" if x else "—")
                if routes:
                    low, high = sorted(routes, key=lambda item: item["d_c"])
                    st.markdown(f"**연간 기준 − 추천** · 약품비 {s['annual_cost_delta_krw']/1e8:,.2f}억 원 · "
                                f"제조 배출량 {low['annual_t']:,.0f}–{high['annual_t']:,.0f} t CO₂e · "
                                f"전력 배출량 환산 {low['households']:,.0f}–{high['households']:,.0f}가구")
                    st.caption("INCOPA 2023 인용 포스터 그림 I의 227–277 kg CO₂e/일을 질량 차이에 비례해 환산한 가정임. "
                               "원문 정밀 계수 미검증 · 365일 · 38% 제품 300원/kg · 가구당 280 kWh/월 · 음수는 증가")
                m4.metric("공정 전력", "미확보" if s else "—")
                st.caption("약품 탄소는 FeCl₃ 제조만 센 부분합이며 전체 합계는 미산정 (교반·펌프 전력, 산·염기 미확보) · "
                           "주입량을 active FeCl₃로 가정한 문헌 시나리오 · 0.5 L Jar 결과를 유량으로 확대한 가정이며 "
                           "현장 실측 절감 아님 · 현재 주입량의 목표 충족은 미검증 · 계산 방법은 아래 근거 보기"
                           if routes else f"{r['coag']}의 제조 배출계수가 없어 탄소는 계산하지 않습니다."
                           if s else "위에 현재 운전 주입량을 넣으면 계산합니다.")
        with b.container(border=True):
            st.markdown("**문헌 기준**")
            if "lit" not in r:
                with st.spinner("문헌에서 주입량과 목표 pH를 찾는 중…"):
                    try:
                        r["lit"] = logic.suggest_lit(library(), r["cond"], r["coag"], rows, r["raw"])
                    except Exception as e:  # 인터넷·API가 안 돼도 왼쪽 실험 값은 그대로 보인다
                        r["lit"], r["err"] = None, why(e)
            lit = r["lit"]
            rng = lit["dose_range"] if lit else None  # 근거 있는 추정은 점이 아니라 문헌 범위로 보인다
            st.metric("주입량", f"{lit['dose']:g} mg/L" if lit and lit["dose"] is not None
                      else f"{logic.span(*rng)} mg/L" if rng else "—")
            st.caption(md(f"{lit['dose_grade']} · {lit['dose_note']}") if lit else f"문헌 확인 실패: {r['err']}")
            st.metric("문헌 pH", lit["ph_text"] if lit and lit["ph_text"] else "—")
            st.caption(md(f"{lit['ph_grade'] or 'pH 근거 없음'} · {lit['ph_note']}") if lit
                       else f"문헌 확인 실패: {r['err']}")
            if lit and lit["ph_warn"]:  # 비교 가능한 직접 시험끼리 충돌할 때만
                st.warning(md(lit["ph_warn"]))

        if not n:
            have = df[(df.coag == r["coag"]) & ((r["site"] == "두 지역 모두") | (df.src == r["site"]))]
            st.error(f"원수 {r['raw']:g} NTU와 비교 가능한 {r['site']} {r['coag']} 실험이 없습니다. " + (
                f"보유 {r['coag']} 실험의 원수 범위는 {have.ntu.min():g}–{have.ntu.max():g} NTU입니다." if len(have)
                else f"보유 실험의 응집제는 {', '.join(df.coag.unique())}뿐입니다.") + " 추가 Jar Test가 필요합니다.")
        elif best is None:
            st.error(f"비교 실험 {n}건 중 목표({r['when']})를 만족한 조건이 없습니다. "
                     "추가 Jar Test가 필요합니다.")
        else:
            k = int(logic.meets(rows, r["goal"], times).sum())
            st.success(f"비교 실험 {n}건 중 {k}건이 목표({r['when']})를 충족했고, 그중 가장 적은 주입량입니다. "
                       f"({logic.TIE_RULE}) · 최소 주입량은 pH 조정 약품을 뺀 기준이라 최소 총비용·탄소를 뜻하지 않습니다.")
            choice = st.segmented_control(
                "운전 판단", ["현재 조건 유지", "추천대로 조정"], key="decision",
                on_change=lambda: st.session_state.update(decided_at=dt.datetime.now().strftime("%H:%M")))
            if choice:
                st.caption(f"✓ {choice} · {st.session_state.decided_at}")

        if r.get("com") is not None:
            both, key = r["com"]
            with st.container(border=True):
                st.markdown("**두 지역 공통 조건** · 각 지역 자기 원수 실험 기준 (지역 간 전이 미검증)")
                if key is None:
                    st.error(f"언양·굴화 모두에서 목표({r['when']})를 충족한 같은 설계조건이 없습니다. 추가 Jar Test가 필요합니다.")
                else:
                    pick = both[both._key == key]
                    st.metric("공통 최소 주입량", f"{pick.dose.max():g} mg/L")
                    st.caption(f"목표 pH {pick.ph.iloc[0]:g} · " + " · ".join(
                        f"{x.src} " + "/".join(f"{TNAME[t]} {x[t]:g}" for t in times) for _, x in pick.iterrows())
                               + " NTU")
                    st.dataframe(both[list(logic.LABELS)].rename(columns=logic.LABELS), hide_index=True)

        if n or lit:
            with st.expander(f"근거 보기 · 실험 {n}건 · 문헌 {len(lit['cited']) if lit else 0}쪽"
                             + (" · 에너지·탄소 계산" if s else "")):
                if n:
                    lo, hi = r["raw"] * (1 - logic.BAND), r["raw"] * (1 + logic.BAND)
                    st.markdown(f"**Jar Test** · {r['site']} · {r['coag']}, 원수 {lo:.1f}–{hi:.1f} NTU "
                                "(±30%: 검증되지 않은 휴리스틱 기준)")
                    tbl = rows[list(logic.LABELS)].rename(columns=logic.LABELS)
                    ok = logic.meets(rows, r["goal"], times)
                    tbl.insert(9, "판정", ["충족 · 추천" if best is not None and i == best.name
                                         else "충족" if v else "미달" for i, v in ok.items()])
                    st.dataframe(tbl, hide_index=True)
                    par = logic.pareto(rows, times)
                    st.markdown(f"**투입량–잔류 탁도 Pareto** · 위 실험 중 투입량과 최대 잔류 탁도({'·'.join(TNAME[t] for t in times)}"
                                " 중 큰 값)가 둘 다 더 나은 조건이 없는 것 · 목표 충족 여부와 별개")
                    st.dataframe(par[["cid", "src", "dose", "ph", *times]].assign(
                        최대잔류=par[times].max(axis=1)).rename(columns=logic.LABELS), hide_index=True)
                if lit:
                    st.markdown("**문헌** · 원문 인용문과 숫자를 코드로 대조한 항목만 등급을 매깁니다")
                    st.markdown(md(lit["reason"]))
                    st.markdown(md(logic.evidence_lines(lit)))
                    st.markdown(source_lines(lit["cited"]))
                if s:
                    st.markdown("**에너지·탄소 계산** · 기준(현재 운전)과 추천을 같은 유량·경계·계수로 계산 · "
                                "변화 = 기준 − 추천, 음수는 증가 · 가정 시나리오이며 현장 실측 아님")
                    lines = [f"- case: 기준 = 현재 운전 {cur:g} mg/L (사용자 입력, Jar 조건 아님) / 추천 = `{best.cid}` "
                             f"(D02 condition_id, E02 매핑) · 기능단위: 처리수 {r['flow']:,.0f} m³/일 (하루) · "
                             "경계: 약품 제조만 계산한 부분합 · E01 전체 경계는 미산정",
                             f"- {r['coag']} 사용량 (계산):{cur:g} mg/L × {r['flow']:,.0f} m³/일 ÷ 1000 = "
                             f"{s['kg_base']:,.2f} kg/일 → {best.dose:g} mg/L: {s['kg_rec']:,.2f} kg/일 · "
                             f"{energy.change(s['d_kg'], 'kg/일')}"]
                    for x in s["routes"]:
                        lines.append(
                            f"- 약품 제조 탄소 · {x['name']} (가정, `{x['fid']}` {x['status']}): × {x['ef']:g} {x['unit']} "
                            f"= {x['c_base']:,.2f} → {x['c_rec']:,.2f} kgCO₂e/일 · {energy.change(x['d_c'], 'kgCO₂e/일')}"
                            + (f" ({x['pct']:.1f}%)" if x["pct"] is not None and x["d_c"] else "")
                            + (f" · 전력 환산량 {x['kwh_eq']:,.1f} kWh-eq (÷ {s['grid']} `{energy.GRID}`, "
                               "같은 탄소를 내는 전력량이며 실제 절감 전력 아님)" if x["kwh_eq"] else "")
                            + f" · 출처 {x['source']}")
                    lines += [f"- {k}: **미확보** — {v}" for k, v in s["missing"]]
                    lines += [f"- {k}: {v}" for k, v in s["zero"]]
                    lines += [f"- 제외: {s['excluded']}",
                              "- 전체 합계: **미산정** (포함 항목에 미확보가 있어 위 약품 탄소는 부분합)"]
                    st.markdown("\n".join(lines))
                    st.caption("전력 환산은 E01 GRID_KR_2023 기준임. 이전 INCOPA 2014 계수는 과거 검산 전용임."
                               + ("" if energy.factors_ok() else " ⚠ E01 파일 해시 불일치"))

with ask_tab:
    chat = st.session_state.setdefault("chat", [])
    log = st.container(height=450)  # 높이가 고정이라 새 말풍선이 생기면 맨 아래로 스크롤된다
    if q := (st.chat_input("문헌·실험 데이터에 질문 (예: 탁도가 높을 때 FeCl₃의 최적 pH 범위는?)") or "").strip():
        chat.append({"q": q})
    with log:  # 입력창이 탭 안이라 화면 하단에 고정되지 않고 이 칸 바로 아래에 붙는다
        st.chat_message("assistant").markdown("응집공정 문헌과 우리 Jar Test 실험 데이터를 근거로 답합니다. "
                                              "앞 질문에 이어서 물어도 됩니다.")
        for i, m in enumerate(chat):
            st.chat_message("user").markdown(md(m["q"]))
            with st.chat_message("assistant"):
                if "answer" not in m and "err" not in m:  # 새 질문만 묻는다. 이전 턴은 저장한 답을 다시 그린다
                    with st.spinner("문헌과 실험 데이터를 찾는 중…"):
                        try:
                            past = [(p["q"], p["answer"]) for p in chat[:i] if "answer" in p]  # 실패한 턴은 뺀다
                            m["answer"], m["pages"] = logic.ask_literature(library(), df, m["q"], past)
                        except Exception as e:
                            m["err"] = why(e)
                if "err" in m:
                    st.error(f"답변을 만들지 못했습니다. {m['err']}")
                else:
                    st.markdown(md(m["answer"]))
                    st.markdown(source_lines(m["pages"]) or "인용한 문헌 쪽이 없습니다.")
