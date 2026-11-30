"""report.py — 품목별 위반 분석 결과 화면

2단계: data/violations.csv 의 위반 통계·그래프 (디자인: ui.py)
3단계: 성분 ↔ 품목 기준 대조표 (chemical_standards.csv) 를 추가할 예정입니다.

화면 배치 (한 줄에 카드 2개씩)
  [배너] → [숫자 카드 4개]
  [물질 그래프        | 선택한 물질의 행정조치]
  [위반유형별 기록 수  | 자주 기록된 행정조치  ]
  [위반×조치 히트맵    | 안전기준 위반 세부사유]
  [제출 성분] → [상담 카드 2개]
"""
import altair as alt
import pandas as pd
import streamlit as st

import analysis
import ui
from common import NOTICE, breadcrumb, go_to

LABEL_OVERLAP = "제출 성분과 같은 이름"
LABEL_OTHER = "그 밖의 물질"


def pct(part, whole):
    """비율(%) 글자 만들기. 분모가 0이면 '-'"""
    return f"{part / whole * 100:.1f}%" if whole else "-"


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

    # ---------- 배너 ----------
    ui.html(f"""
    <div class="banner">
      <div class="path">{group}  ›  {item}</div>
      <div class="title">{item} 위반·조치 분석</div>
      <div class="desc">확인한 성분과 이 품목의 위반이력을 함께 보여드려요.</div>
    </div>""")
    note_col, btn_col = st.columns([5, 1], vertical_alignment="center")
    note_col.markdown(f'<div class="note-box">{NOTICE.replace("**", "")}</div>', unsafe_allow_html=True)
    btn_col.button("품목 변경", on_click=go_to, args=("select",), use_container_width=True)

    if total == 0:
        st.warning("이 품목의 위반 기록이 데이터에 없습니다.")
        return

    # ---------- 숫자 카드 4개 ----------
    safety = analysis.count_yes(records, "violation_V1")
    label = analysis.count_yes(records, "violation_V3")
    recall = analysis.count_yes(records, "조치유형_회수명령")
    blank = analysis.count_yes(records, analysis.ACTION_BLANK)
    ui.stat_cards([
        ("품목 위반 기록", total, "복수 품목 기록 포함"),
        ("안전기준 위반", safety, f"{pct(safety, total)}의 기록에 기재"),
        ("표시기준 위반", label, f"{pct(label, total)}의 기록에 기재"),
        ("회수명령", recall, f"조치 정보 공란 {blank:,}건"),
    ])

    # ---------- A줄: 물질 그래프 | 선택한 물질의 행정조치 ----------
    draw_chemical_row(records, item)

    # ---------- B줄: 위반유형 | 행정조치 ----------
    b1, b2 = st.columns(2, gap="medium")
    with b1:
        with ui.card("vtypes"):
            ui.card_header("위반유형별 기록 수",
                           "한 기록에 여러 유형이 함께 적힐 수 있어 합계가 전체보다 클 수 있어요.")
            ui.bar_chart(analysis.violation_type_counts(records))
    with b2:
        with ui.card("actions"):
            ui.card_header("자주 기록된 행정조치",
                           f"한 건에 여러 조치가 기록될 수 있어요. 조치 공란 {blank:,}건 제외.")
            ui.bar_chart(analysis.action_counts(records))

    # ---------- C줄: 히트맵 | 안전기준 세부사유 ----------
    c1, c2 = st.columns([3, 2], gap="medium")
    with c1:
        with ui.card("heatmap"):
            ui.card_header("어떤 위반에 어떤 조치가 함께 기록됐을까요?",
                           "칸이 진할수록 함께 기록된 건수가 많아요.")
            table = analysis.violation_action_table(records)
            ui.heatmap(table)
            vtype = st.selectbox("자세히 볼 위반유형", list(table.index), key="heat_vtype")
            draw_heat_sentence(records, table, vtype)
    with c2:
        with ui.card("v1detail"):
            ui.card_header("안전기준 위반 세부사유",
                           f"안전기준 위반 {safety:,}건의 세부 내용이에요.")
            detail = records.loc[records["violation_V1"] == "O", "violation_V1_detail"].value_counts()
            rows = "".join(f'<div class="row-item"><span>{name}</span><b>{n:,}건</b></div>'
                           for name, n in detail.items())
            ui.html(rows or '<div class="card-desc">기록 없음</div>')

    # ---------- 제출 성분 (사용자 서류 — 위 통계와 구분) ----------
    with ui.card("submitted"):
        ui.card_header("제출한 성분명세서 기재 정보",
                       "서류에 기재된 값입니다. 서류에 없는 물질이나 불순물은 확인 범위에 포함되지 않습니다.")
        ingredients = st.session_state.ingredients
        if ingredients is None or ingredients.empty:
            ui.html('<div class="card-desc">품목을 직접 선택한 경우 제출 성분이 없어 이 부분은 비어 있습니다.</div>')
        else:
            st.dataframe(ingredients, use_container_width=True, hide_index=True)
            st.caption("3단계: 품목 기준표(chemical_standards.csv)와의 대조 열이 추가됩니다.")
            st.button("기재 정보 수정", on_click=go_to, args=("review",))

    # ---------- 상담으로 이어가기 ----------
    st.subheader("무엇을 상담하고 싶으신가요?")
    d1, d2 = st.columns(2, gap="medium")
    with d1:
        with ui.card("go_testing"):
            ui.html('<div class="crumb"><b>안전기준</b></div>')
            ui.card_header("시험분석·적합확인 상담", "품목·제형별 시험항목과 적합확인 준비 서류를 문의해요.")
            st.button("시험분석 상담하기", type="primary", on_click=go_to, args=("testing",))
    with d2:
        with ui.card("go_label"):
            ui.html('<div class="crumb"><b>표시기준</b></div>')
            ui.card_header("표시기준 컨설팅",
                           f"이 품목에서 표시기준 위반 {label:,}건. 출시 전 라벨·포장 표시사항을 문의해요.")
            st.button("표시기준 상담하기", on_click=go_to, args=("label",))

    with st.expander("집계 기준과 데이터 범위"):
        st.markdown(
            "- 출처: 생활화학제품 위반제품 공개 자료를 정리한 `violations.csv`\n"
            "- '복수 품목' 기록(예: 방향제 | 탈취제)은 해당하는 각 품목에 모두 포함됩니다.\n"
            "- 물질 그래프는 위반사유에 물질명이 확인된 기록만 대상으로 하며, 한 기록의 여러 물질은 각각 집계합니다.\n"
            "- 숫자는 과거 기록의 빈도이며, 특정 제품의 위반 여부나 법적 적합 여부를 뜻하지 않습니다."
        )


def draw_heat_sentence(records, table, vtype):
    """선택한 위반유형에서 가장 많이 함께 기록된 조치를 문장으로 안내"""
    col = [c for c, name in analysis.VIOLATION_TYPES.items() if name == vtype][0]
    base = analysis.count_yes(records, col)
    row = table.loc[vtype].sort_values(ascending=False)
    top_action, top_n = row.index[0], int(row.iloc[0])
    ui.html(f'<div class="note-box">{vtype} {base:,}건 중 <b>{top_n:,}건({pct(top_n, base)})</b>에 '
            f'{top_action}이 함께 기록됐습니다.</div>')


def draw_chemical_row(records, item):
    """물질 그래프(왼쪽) + 누른 물질의 행정조치(오른쪽)"""
    chem_table, chem_records = analysis.chemical_counts(records)
    left, right = st.columns([3, 2], gap="medium")

    with left:
        with ui.card("chem"):
            ui.card_header(f"{item} 위반사유에 등장한 물질",
                           f"물질명이 확인된 {chem_records:,}건 기준 · 복수 물질 중복 집계 · "
                           "막대를 누르면 오른쪽에 행정조치가 표시돼요.")
            if chem_table.empty:
                ui.html('<div class="card-desc">이 품목에는 위반사유에 물질명이 확인된 기록이 없습니다.</div>')
                return

            # 제출 성분과 이름이 같은 물질 찾기
            names = analysis.submitted_names(st.session_state.ingredients)
            overlaps = analysis.find_overlaps(chem_table, names)
            if overlaps:
                badges = " ".join(f'{n}<span class="badge">내 성분</span>' for n in overlaps)
                ui.html(f'<div class="overlap">제출 성분과 겹치는 물질 {len(overlaps)}종 · {badges}</div>')
                st.caption("과거 위반사유에 이 이름이 기록된 횟수예요. 제출한 제품이 위반이라는 뜻이 아닙니다.")
            elif names:
                st.caption("제출 성분 중 아래 물질과 이름이 같은 것은 없어요. "
                           "(지금은 이름이 똑같을 때만 비교해요)")

            # 그래프용 표: 상위 12개 + 겹치는 물질은 순위와 상관없이 포함
            top = chem_table.head(12)
            extra = chem_table[chem_table["물질명"].isin(overlaps) & ~chem_table["물질명"].isin(top["물질명"])]
            data = pd.concat([top, extra]).rename(columns={"물질명": "chem", "건수": "count"})
            data["group"] = data["chem"].apply(lambda n: LABEL_OVERLAP if n in overlaps else LABEL_OTHER)
            # 막대 왼쪽 이름표에 건수도 함께 표시 (예: 메틸이소티아졸리논 · 144건)
            data["label"] = data.apply(lambda r: f"{r['chem']} · {r['count']:,}건", axis=1)

            # 클릭 선택: 막대를 누르면 그 막대의 chem 값이 선택됨
            pick = alt.selection_point(fields=["chem"], name="pick")
            chart = alt.Chart(data).mark_bar(size=20, cornerRadiusEnd=5).encode(
                y=alt.Y("label:N", sort=alt.EncodingSortField("count", order="descending"),
                        title=None, axis=alt.Axis(labelLimit=260)),
                x=alt.X("count:Q", title=None, axis=None),
                color=alt.Color("group:N",
                                scale=alt.Scale(domain=[LABEL_OVERLAP, LABEL_OTHER],
                                                range=[ui.HIGHLIGHT, ui.PRIMARY]),
                                legend=alt.Legend(orient="top", title=None) if overlaps else None),
                opacity=alt.condition(pick, alt.value(1.0), alt.value(0.35)),
                tooltip=[alt.Tooltip("chem:N", title="물질명"),
                         alt.Tooltip("count:Q", title="기록 건수", format=",")],
            ).add_params(pick).properties(height=max(140, 36 * len(data)))

            event = st.altair_chart(ui.finish_chart(chart), use_container_width=True, theme=None,
                                    on_select="rerun", key=f"chem_chart_{item}")

    # 클릭한 물질 꺼내기 (없으면 겹치는 물질 → 1위 물질 순으로 기본값)
    clicked = None
    try:
        selected = event["selection"]["pick"]
        if selected:
            clicked = selected[0]["chem"]
    except (KeyError, TypeError, IndexError):
        pass
    options = list(data["chem"])
    if clicked not in options:   # 품목을 바꾼 직후 등 이전 클릭값이 남아 있을 때 대비
        clicked = None
    default = clicked or (overlaps[0] if overlaps else options[0])

    with right:
        with ui.card("chem_actions"):
            ui.card_header("물질별 행정조치", "왼쪽 막대를 누르거나 아래에서 물질을 고르세요.")
            # 그래프를 누르기 어려울 때를 위한 선택 상자 (그래프 클릭과 같은 역할)
            chemical = st.selectbox("행정조치를 볼 물질", options, index=options.index(default))
            sub = analysis.records_with_chemical(records, chemical)
            badge = '<span class="badge">내 성분</span>' if chemical in overlaps else ""
            ui.html(f'<div class="overlap">{chemical}{badge}</div>'
                    f'<div class="card-desc">위반사유에 언급된 {len(sub):,}건의 행정조치</div>')
            color = ui.HIGHLIGHT if chemical in overlaps else ui.PRIMARY
            ui.bar_chart(analysis.action_counts(sub), color=color)
