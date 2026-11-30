"""select_item.py — 품목 직접 선택 화면 (대분류 → 중분류)"""
import streamlit as st

import analysis
from common import breadcrumb, go_to


def choose_item(group, item):
    """선택한 품목을 저장하고 분석 결과 화면으로 이동"""
    st.session_state.selected_group = group
    st.session_state.selected_type = item
    st.session_state.came_from = "select"
    st.session_state.ingredients = None   # 직접 선택 경로에는 제출 성분이 없음
    go_to("report")


def render():
    breadcrumb("select")
    st.header("품목을 선택해 주세요")
    st.write("제품의 용도에 맞는 대분류를 고른 뒤, 그 안에서 중분류를 선택하세요.")

    main, side = st.columns([2, 1])

    categories = analysis.get_item_categories()   # 위반 데이터에서 만든 품목 목록

    with main:
        groups = list(categories.keys())
        # 이전에 고른 값이 있으면 그 값을 기본으로 보여줌
        prev_group = st.session_state.selected_group
        group = st.selectbox("대분류", groups,
                             index=groups.index(prev_group) if prev_group in groups else 0)

        items = categories[group]
        prev_item = st.session_state.selected_type
        item = st.selectbox("중분류", items,
                            index=items.index(prev_item) if prev_item in items else 0)

        b1, b2 = st.columns(2)
        b1.button("처음으로", on_click=go_to, args=("home",))
        b2.button("이 품목의 위반사례 보기", type="primary",
                  on_click=choose_item, args=(group, item))

    with side:
        with st.container(border=True):
            st.caption("선택한 품목")
            st.markdown(f"**{group}  ›  {item}**")
            st.caption("위반 기록")
            st.markdown(f"### {analysis.count_item(item):,}건")
            st.caption("복수 품목 기록은 각 해당 품목에 포함됩니다.")
