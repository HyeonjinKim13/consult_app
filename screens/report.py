"""report.py — 품목별 위반 분석 결과 화면

화면 배치 (위에서 아래로)
  [배너] [안내 + 품목 변경]
  [핵심 지표 4개]                         ← 전체 건수와 핵심 지표만
  ■ 주요 위반 현황   : [위반유형별 기록 수 | 위반사유에 등장한 물질(클릭)]
  ■ 행정조치 현황    : [행정조치별 기록 수 | 선택한 물질의 행정조치]
                       [위반유형 × 행정조치 히트맵]
  ■ 위반유형별 세부내용 : [유형 선택] → [요약] → [행정조치 요약 | 세부 사유]
  [제출 성분] [상담 카드]

숫자의 단위
  - 모든 숫자는 '위반 기록 건수'입니다. 데이터 1행 = 공개된 위반제품 1개 = 1건.
  - 한 기록에 위반유형·행정조치가 여러 개 적힐 수 있어 항목별 합계는 전체보다 클 수 있습니다.

선택 상태 (화면 전체에서 하나의 값만 기준으로 사용)
  - st.session_state["detail_vtype"]       : 세부내용에서 고른 위반유형
  - st.session_state["chem_pick_<품목>"]    : 물질 그래프·선택 상자에서 고른 물질
"""
import altair as alt
import pandas as pd
import streamlit as st

import analysis
import ui
from common import NOTICE, breadcrumb, go_to

LABEL_OVERLAP = "제출 성분과 같은 이름"
LABEL_OTHER = "그 밖의 물질"
pct = ui.pct


def render():
    breadcrumb("report")

    group = st.session_state.selected_group
    item = st.session_state.selected_type
    if not item:
        st.warning("아직 품목이 선택되지 않았습니다.")
        st.button("품목 선택하러 가기", on_click=go_to, args=("select",))
        return

    records = analysis.filter_item(item)   # 이 품목의 위반 기록만
    total = len(records)

    # ---------- 배너 + 안내 ----------
    ui.html(f"""
    <div class="banner">
      <div class="path">{group}  ›  {item}</div>
      <div class="title">{item} 위반·조치 분석</div>
    </div>""")
    note_col, btn_col = st.columns([5, 1], vertical_alignment="center")
    note_col.markdown(f'<div class="note-box">{NOTICE.replace("**", "")}</div>', unsafe_allow_html=True)
    btn_col.button("품목 변경", on_click=go_to, args=("select",), use_container_width=True)

    if total == 0:
        ui.empty("데이터 없음 — 이 품목의 위반 기록이 데이터에 없습니다.")
        return

    # ---------- 핵심 지표 (분모는 모두 전체 기록 수) ----------
    safety = analysis.count_yes(records, "violation_V1")
    label = analysis.count_yes(records, "violation_V3")
    recall = analysis.count_yes(records, "조치유형_회수명령")
    ui.stat_cards(
        [
            ("전체 위반 기록", total, "위반제품 1개 = 1건"),
            ("안전기준 위반", safety, f"전체 {total:,}건 중 {pct(safety, total)}"),
            ("표시기준 위반", label, f"전체 {total:,}건 중 {pct(label, total)}"),
            ("회수명령", recall, f"전체 {total:,}건 중 {pct(recall, total)}"),
        ],
        foot="※ 모든 숫자는 위반 기록 건수입니다. 한 기록에 위반유형·행정조치가 여러 개 적힐 수 있어 "
             "항목별 합계는 전체 건수보다 클 수 있습니다. 여러 품목에 걸친 제품은 해당 품목마다 포함됩니다.",
    )

    chem_data, overlaps, chem_records = prepare_chemicals(records)
    chem_key = f"chem_pick_{item}"

    # ==================================================================
    # ■ 주요 위반 현황
    # ==================================================================
    ui.section("주요 위반 현황", "이 품목의 위반 기록에 어떤 위반유형과 물질이 적혔는지 보여드려요.")
    a1, a2 = st.columns(2, gap="medium")
    with a1:
        with ui.card("vtypes"):
            ui.card_header("위반유형별 기록 수", f"비율 = 전체 {total:,}건 대비", unit="기록 건수")
            ui.bar_chart(analysis.violation_type_counts(records), base=total)
    with a2:
        with ui.card("chem"):
            draw_chemical_chart(chem_data, overlaps, chem_records, item, chem_key)

    # ==================================================================
    # ■ 행정조치 현황
    # ==================================================================
    blank = analysis.count_yes(records, analysis.ACTION_BLANK)
    ui.section("행정조치 현황", "위반 기록에 함께 적힌 행정조치예요. 한 기록에 조치가 여러 개 적힐 수 있어요.")
    b1, b2 = st.columns(2, gap="medium")
    with b1:
        with ui.card("actions"):
            ui.card_header("행정조치별 기록 수",
                           f"비율 = 전체 {total:,}건 대비 · 조치 정보 공란 {blank:,}건",
                           unit="기록 건수")
            ui.bar_chart(analysis.action_counts(records), base=total)
    with b2:
        with ui.card("chem_actions"):
            draw_chemical_actions(records, chem_data, overlaps, chem_key)

    with ui.card("heatmap"):
        ui.card_header("위반유형 × 행정조치",
                       "두 항목이 같은 기록에 함께 적힌 건수예요. 칸이 진할수록 건수가 많아요.",
                       unit="기록 건수")
        ui.heatmap(analysis.violation_action_table(records))

    # ==================================================================
    # ■ 위반유형별 세부내용  (선택값 하나로 건수·조치·세부 사유를 모두 계산)
    # ==================================================================
    ui.section("위반유형별 세부내용", "위반유형을 고르면 아래 숫자가 모두 그 유형의 기록만 기준으로 바뀌어요.")
    draw_violation_detail(records)

    # ---------- 제출 성분 (사용자 서류 — 위 통계와 구분) ----------
    ui.section("제출한 성분명세서 기재 정보", "서류에 기재된 값이에요. 위의 과거 위반 통계와는 별개의 정보입니다.")
    with ui.card("submitted"):
        ingredients = st.session_state.ingredients
        if ingredients is None or ingredients.empty:
            ui.empty("품목을 직접 선택한 경우 제출 성분이 없어 이 부분은 비어 있어요.")
        else:
            st.dataframe(ingredients, use_container_width=True, hide_index=True)
            st.caption("서류에 없는 물질이나 불순물은 확인 범위에 포함되지 않습니다. "
                       "품목 기준표 대조는 3단계에서 추가됩니다.")
            st.button("기재 정보 수정", on_click=go_to, args=("review",))

    # ---------- 상담으로 이어가기 ----------
    ui.section("무엇을 상담하고 싶으신가요?")
    d1, d2 = st.columns(2, gap="medium")
    with d1:
        with ui.card("go_testing"):
            ui.card_header("시험분석·적합확인 상담", "품목·제형별 시험항목과 적합확인 준비 서류를 문의해요.")
            st.button("시험분석 상담하기", type="primary", on_click=go_to, args=("testing",))
    with d2:
        with ui.card("go_label"):
            ui.card_header("표시기준 컨설팅",
                           f"이 품목의 표시기준 위반 {label:,}건. 출시 전 라벨·포장 표시사항을 문의해요.")
            st.button("표시기준 상담하기", on_click=go_to, args=("label",))

    with st.expander("집계 기준과 데이터 범위"):
        st.markdown(
            "- 출처: 생활화학제품 위반제품 공개 자료를 정리한 `violations.csv` (1행 = 위반제품 1개)\n"
            "- '복수 품목' 기록(예: 방향제 | 탈취제)은 해당하는 각 품목에 모두 포함됩니다.\n"
            "- 물질 그래프는 위반사유에 물질명이 확인된 기록만 대상으로 하며, 한 기록의 여러 물질은 각각 집계합니다.\n"
            "- 세부 사유는 데이터에 세부 분류가 있는 '안전기준 위반', '확인·신고 등 미이행'에만 있습니다.\n"
            "- 숫자는 과거 기록의 빈도이며, 특정 제품의 위반 여부나 법적 적합 여부를 뜻하지 않습니다."
        )


# ======================================================================
# 위반유형별 세부내용
# ======================================================================
def draw_violation_detail(records):
    names = list(analysis.VIOLATION_TYPES.values())
    name_to_col = {name: col for col, name in analysis.VIOLATION_TYPES.items()}

    # 기본 선택값: 처음엔 목록의 첫 항목(안전기준 위반). 이후엔 사용자가 고른 값 유지
    if st.session_state.get("detail_vtype") not in names:
        st.session_state["detail_vtype"] = names[0]
    vtype = st.selectbox("자세히 볼 위반유형", names, key="detail_vtype")

    # ↓ 아래 숫자는 모두 이 한 번의 계산 결과(info)에서 나옵니다.
    info = analysis.violation_detail(records, name_to_col[vtype])
    base, total = info["base"], info["total"]

    ui.html(f"""
    <div class="pick-sum">
      <span class="name">{info['name']}</span>
      <span class="big">{base:,}건</span>
      <span class="sub">전체 {total:,}건 중 {pct(base, total)}</span>
      <span class="sub">조치 정보 공란 {info['blank']:,}건</span>
    </div>""")

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with ui.card("detail_actions"):
            ui.card_header(f"{info['name']} · 행정조치 요약",
                           f"비율 = {info['name']} {base:,}건 대비", unit="기록 건수")
            if base == 0:
                ui.empty("데이터 없음")
            else:
                ui.bar_chart(info["actions"], base=base)
    with c2:
        with ui.card("detail_reasons"):
            ui.card_header(f"{info['name']} · 세부 사유",
                           f"비율 = {info['name']} {base:,}건 대비", unit="기록 건수")
            if base == 0:
                ui.empty("데이터 없음")
            elif info["details"] is None or info["details"].empty:
                ui.empty("해당 세부 사유 없음<br><small>원본 데이터에 이 위반유형의 세부 분류가 없습니다.</small>")
            else:
                ui.rows_table(info["details"], base, name_title="세부 사유")
                st.caption(f"세부 사유 합계 {int(info['details']['건수'].sum()):,}건 = {info['name']} {base:,}건 "
                           "(한 기록에 세부 사유 1개)")


# ======================================================================
# 물질 그래프 (주요 위반 현황) + 선택한 물질의 행정조치 (행정조치 현황)
# ======================================================================
def prepare_chemicals(records):
    """그래프용 물질 표, 제출 성분과 겹치는 물질, 물질명이 확인된 기록 수"""
    chem_table, chem_records = analysis.chemical_counts(records)
    if chem_table.empty:
        return None, [], 0
    names = analysis.submitted_names(st.session_state.ingredients)
    overlaps = analysis.find_overlaps(chem_table, names)
    # 상위 10개 + 겹치는 물질은 순위와 상관없이 포함
    top = chem_table.head(10)
    extra = chem_table[chem_table["물질명"].isin(overlaps) & ~chem_table["물질명"].isin(top["물질명"])]
    data = pd.concat([top, extra]).rename(columns={"물질명": "chem", "건수": "count"})
    data["group"] = data["chem"].apply(lambda n: LABEL_OVERLAP if n in overlaps else LABEL_OTHER)
    data["label"] = data.apply(lambda r: f"{r['chem']}  {r['count']:,}건", axis=1)
    return data.reset_index(drop=True), overlaps, chem_records


def on_chem_click(chart_key, pick_key):
    """그래프 막대를 누르면 → 선택 상자 값(pick_key)을 그 물질로 바꿈 (선택값을 하나로 유지)"""
    try:
        points = st.session_state[chart_key]["selection"]["pick"]
        if points:
            st.session_state[pick_key] = points[0]["chem"]
    except (KeyError, TypeError, IndexError):
        pass


def draw_chemical_chart(data, overlaps, chem_records, item, pick_key):
    ui.card_header(f"위반사유에 등장한 물질",
                   f"물질명이 확인된 {chem_records:,}건 기준 · 한 기록의 여러 물질은 각각 셈 · 막대를 누르면 아래 '행정조치 현황'에 표시",
                   unit="언급 건수")
    if data is None:
        ui.empty("데이터 없음 — 위반사유에 물질명이 확인된 기록이 없어요.")
        return

    options = list(data["chem"])
    if st.session_state.get(pick_key) not in options:   # 기본값: 겹치는 물질 → 1위 물질
        st.session_state[pick_key] = overlaps[0] if overlaps else options[0]
    current = st.session_state[pick_key]

    if overlaps:
        badges = " ".join(f'{n}<span class="badge">내 성분</span>' for n in overlaps)
        ui.html(f'<div class="overlap">제출 성분과 이름이 같은 물질 {len(overlaps)}종 · {badges}</div>')

    # 현재 선택된 물질만 진하게 (선택값은 session_state 하나로 관리)
    data = data.copy()
    data["is_current"] = data["chem"] == current
    chart_key = f"chem_chart_{item}"
    pick = alt.selection_point(fields=["chem"], name="pick")
    chart = alt.Chart(data).mark_bar(size=20, cornerRadiusEnd=5).encode(
        y=alt.Y("label:N", sort=alt.EncodingSortField("count", order="descending"),
                title=None, axis=alt.Axis(labelLimit=260)),
        x=alt.X("count:Q", title=None, axis=None),
        color=alt.Color("group:N",
                        scale=alt.Scale(domain=[LABEL_OVERLAP, LABEL_OTHER], range=[ui.HIGHLIGHT, ui.PRIMARY]),
                        legend=alt.Legend(orient="top", title=None) if overlaps else None),
        opacity=alt.condition("datum.is_current", alt.value(1.0), alt.value(0.45)),
        tooltip=[alt.Tooltip("chem:N", title="물질명"), alt.Tooltip("count:Q", title="언급 건수", format=",")],
    ).add_params(pick).properties(height=max(ui.CHART_HEIGHT, 30 * len(data)))

    st.altair_chart(ui.finish_chart(chart), use_container_width=True, theme=None, key=chart_key,
                    on_select=lambda: on_chem_click(chart_key, pick_key))
    st.caption("과거 위반사유에 이 이름이 기록된 횟수예요. 제출한 제품이 위반이라는 뜻이 아닙니다.")


def draw_chemical_actions(records, data, overlaps, pick_key):
    if data is None:
        ui.card_header("선택한 물질의 행정조치", unit="기록 건수")
        ui.empty("데이터 없음")
        return
    options = list(data["chem"])
    chemical = st.session_state[pick_key]
    sub = analysis.records_with_chemical(records, chemical)
    badge = '<span class="badge">내 성분</span>' if chemical in overlaps else ""
    sub_blank = analysis.count_yes(sub, analysis.ACTION_BLANK)
    ui.card_header("선택한 물질의 행정조치",
                   f"비율 = 이 물질이 언급된 {len(sub):,}건 대비 · 조치 정보 공란 {sub_blank:,}건",
                   unit="기록 건수")
    # 그래프 클릭과 같은 값(pick_key)을 쓰는 선택 상자
    st.selectbox("물질 선택 (위 그래프의 막대를 눌러도 바뀌어요)", options, key=pick_key)
    ui.html(f'<div class="overlap">{chemical}{badge} · 언급 기록 {len(sub):,}건</div>')
    color = ui.HIGHLIGHT if chemical in overlaps else ui.PRIMARY
    ui.bar_chart(analysis.action_counts(sub), color=color, base=len(sub), height=200)
