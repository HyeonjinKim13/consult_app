"""stats.py — 전체 위반사례 통계 (참고 자료)

상담 흐름과 별개의 화면입니다. 공개된 위반제품 기록 전체를 요약합니다.
계산은 analysis.py 의 기존 함수를 '전체 기록'에 그대로 적용합니다.
"""
import streamlit as st

import analysis
import ui
from common import breadcrumb, go_to


def render():
    breadcrumb("stats")
    records = analysis.load_data()          # 전체 기록 (품목으로 거르지 않음)
    total = len(records)
    pct = ui.pct

    ui.html("""
    <div class="banner">
      <div class="path">참고 자료 · 상담 흐름과 별개</div>
      <div class="title">전체 위반사례 통계</div>
      <div class="desc">공개된 생활화학제품 위반제품 기록 전체의 요약이에요. 특정 제품에 대한 판정이 아닙니다.</div>
    </div>""")

    # 상담으로 돌아가기: 품목을 고른 적이 있으면 마지막 상담 화면으로, 아니면 처음부터
    started = bool(st.session_state.selected_type)
    back = st.session_state.last_consult_page if started else "product"
    st.button("상담으로 돌아가기" if started else "상담 시작하기", type="primary",
              on_click=go_to, args=(back,))

    if total == 0:
        ui.empty("데이터 없음")
        return

    # ---------- 핵심 지표 (분모는 모두 전체 기록 수) ----------
    items = analysis.item_counts(records)
    safety = analysis.count_yes(records, "violation_V1")
    recall = analysis.count_yes(records, "조치유형_회수명령")
    ui.stat_cards(
        [
            ("전체 위반 기록", total, "위반제품 1개 = 1건"),
            ("기록된 품목 수", len(items), "중분류 기준", "개"),
            ("안전기준 위반", safety, f"전체 {total:,}건 중 {pct(safety, total)}"),
            ("회수명령", recall, f"전체 {total:,}건 중 {pct(recall, total)}"),
        ],
        foot="※ 모든 숫자는 위반 기록 건수입니다. 한 기록에 위반유형·행정조치·품목이 여러 개 적힐 수 있어 "
             "항목별 합계는 전체 건수보다 클 수 있습니다.",
    )

    # ---------- 품목별 기록 수 ----------
    ui.section("품목별 기록 수", "기록이 많은 품목 10개예요.")
    with ui.card("stats_items"):
        ui.card_header("품목별 위반 기록 수 (상위 10)", f"비율 = 전체 {total:,}건 대비", unit="기록 건수")
        ui.bar_chart(items.head(10), base=total, height=360)
        st.caption("여러 품목에 걸친 기록은 각 품목에 포함됩니다. 상담 품목 목록에서 뺀 "
                   "'문신용 염료'(타법 이관)·살생물제 품목 기록도 포함되어 있어요.")

    # ---------- 위반유형 | 행정조치 ----------
    ui.section("위반유형과 행정조치", "전체 기록에 적힌 위반유형과 행정조치예요.")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with ui.card("stats_vtypes"):
            ui.card_header("위반유형별 기록 수", f"비율 = 전체 {total:,}건 대비", unit="기록 건수")
            ui.bar_chart(analysis.violation_type_counts(records), base=total)
    with c2:
        with ui.card("stats_actions"):
            blank = analysis.count_yes(records, analysis.ACTION_BLANK)
            ui.card_header("행정조치별 기록 수",
                           f"비율 = 전체 {total:,}건 대비 · 조치 정보 공란 {blank:,}건", unit="기록 건수")
            ui.bar_chart(analysis.action_counts(records), base=total)
