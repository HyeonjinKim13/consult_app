"""review.py — 품목·성분 확인 화면 (빈 구조)

추출 결과를 사용자가 원문과 비교하고 직접 고치는 화면입니다.
1단계에서는 추출 기능이 없으므로 빈 표를 보여주고, 사용자가 직접 입력할 수 있게만 합니다.
4단계에서 PDF 추출값이 이 표에 미리 채워지게 됩니다.
"""
import pandas as pd
import streamlit as st

import analysis
from common import breadcrumb, go_to

# 성분표의 열 구성 (원문 이름과 대조용 이름을 따로 둠 → AI가 임의로 확정하지 않도록)
INGREDIENT_COLUMNS = ["원문 성분명", "대조에 사용할 이름", "기재 배합비", "단위"]


def empty_ingredients():
    """빈 성분표 (행 3개)"""
    return pd.DataFrame([["", "", float("nan"), "%"] for _ in range(3)], columns=INGREDIENT_COLUMNS)


def render():
    breadcrumb("review")
    st.header("읽어온 품목과 성분이 맞나요?")
    st.write("원문과 대조하고, 빠진 항목이나 단위를 수정해 주세요.")

    if st.session_state.uploaded_names:
        st.caption("올린 파일: " + " · ".join(st.session_state.uploaded_names))
    st.warning("1단계에서는 서류 내용을 아직 읽지 않습니다. 아래 칸은 비어 있으며 직접 입력해 볼 수 있습니다.")

    # ------------------------------------------------------------------
    # 제품 정보
    # ------------------------------------------------------------------
    st.subheader("제품 정보")
    info = st.session_state.product_info
    c1, c2 = st.columns(2)
    categories = analysis.get_item_categories()
    groups = list(categories.keys())
    # 이미 고른 품목이 있으면 그 값을 기본으로 표시
    prev_group = st.session_state.selected_group
    group = c1.selectbox("대분류", groups,
                         index=groups.index(prev_group) if prev_group in groups else 0)
    items = categories[group]
    prev_item = st.session_state.selected_type
    item = c2.selectbox("중분류", items,
                        index=items.index(prev_item) if prev_item in items else 0)
    c3, c4, c5 = st.columns(3)
    name = c3.text_input("제품명", value=info.get("제품명", ""))
    use = c4.text_input("용도", value=info.get("용도", ""))
    form = c5.text_input("제형", value=info.get("제형", ""))

    # ------------------------------------------------------------------
    # 기재 성분 (행 추가·삭제 가능한 표)
    # ------------------------------------------------------------------
    st.subheader("기재 성분")
    st.caption("원문 성분명, 대조에 사용할 이름, 기재 배합비 순서입니다. "
               "연결할 이름이 모호하면 원문을 확인해 수정하세요.")

    start_table = st.session_state.ingredients
    if start_table is None:
        start_table = empty_ingredients()

    edited = st.data_editor(
        start_table,
        num_rows="dynamic",          # 행 추가·삭제 허용
        use_container_width=True,
        key="ingredient_editor",
        column_config={
            "기재 배합비": st.column_config.NumberColumn(format="%.2f"),
            "단위": st.column_config.SelectboxColumn(options=["%", "w/w%", "ppm", "mg/kg", "기타"]),
        },
    )
    st.caption("혼합향료처럼 세부 물질명이 없는 행은 원료사 자료로 보완해 주세요.")

    # ------------------------------------------------------------------
    # 이동 버튼
    # ------------------------------------------------------------------
    b1, b2 = st.columns(2)
    b1.button("서류 선택으로", on_click=go_to, args=("upload",))
    if b2.button("확인하고 위반사례 보기", type="primary"):
        # 사용자가 확인한 값을 저장 (빈 행은 제외)
        filled = edited[edited["원문 성분명"].fillna("").str.strip() != ""]
        st.session_state.ingredients = filled.reset_index(drop=True)
        st.session_state.product_info = {"제품명": name, "용도": use, "제형": form}
        st.session_state.selected_group = group
        st.session_state.selected_type = item
        st.session_state.page = "report"
        st.rerun()
