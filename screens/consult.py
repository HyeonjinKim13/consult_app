"""consult.py — 상담 유형 선택 화면

시험분석·적합확인 상담(testing)과 표시기준 컨설팅(label)은 모양이 같아서
한 파일에서 kind 값만 바꿔 함께 그립니다.
1단계에서는 실제 전송 없이 '문의 내용 미리보기'만 보여줍니다.
"""
import streamlit as st

import analysis

from common import breadcrumb, go_to, selected_item_text

# 상담 종류별로 다른 부분만 모아 둔 표
CONSULT_TYPES = {
    "testing": {
        "title": "시험분석·적합확인 상담",
        "desc": "제품에 적용되는 시험항목과 적합확인 준비사항을 정리해 보세요.",
        "topics": ["품목·제형별 시험항목", "특정 물질의 분석 가능 여부", "적합확인 준비 서류"],
        "count_col": "violation_V1",           # 함께 보여줄 위반유형
        "count_label": "안전기준 위반 기록",
    },
    "label": {
        "title": "표시기준 컨설팅",
        "desc": "검토받고 싶은 라벨과 포장 표시사항을 선택해 주세요.",
        "topics": ["제품 라벨 표시사항", "용기·포장 표시사항", "표시 문구 검토"],
        "count_col": "violation_V3",
        "count_label": "표시기준 위반 기록",
    },
}

STAGES = ["기획·배합 검토 중", "출시 준비 중", "유통 중", "갱신 준비 중"]


def render(kind):
    cfg = CONSULT_TYPES[kind]
    breadcrumb(kind)
    st.header(cfg["title"])
    st.write(cfg["desc"])

    left, right = st.columns([3, 2])

    with left:
        st.subheader("문의할 내용")
        stage = st.radio("제품 준비 단계", STAGES, horizontal=True, key=f"{kind}_stage")
        topics = st.multiselect("상담 항목", cfg["topics"], key=f"{kind}_topics")
        memo = st.text_area("담당자에게 묻고 싶은 점 (선택)", key=f"{kind}_memo")
        st.button("분석 결과로", on_click=go_to, args=("report",))

    with right:
        with st.container(border=True):
            st.markdown("**문의 내용 미리보기**")
            st.caption("분석 화면에서 가져온 정보")
            st.write(f"품목: {selected_item_text() or '선택 안 됨'}")
            form = st.session_state.product_info.get("제형")
            if form:
                st.write(f"제형: {form}")
            st.write(f"준비 단계: {stage}")
            st.write(f"상담 항목: {', '.join(topics) if topics else '—'}")
            if memo:
                st.write(f"메모: {memo}")
            item = st.session_state.selected_type
            if item:
                records = analysis.filter_item(item)
                n = analysis.count_yes(records, cfg["count_col"])
                st.write(f"{cfg['count_label']}: {n:,}건")
                st.caption("상담에 참고할 동일 품목의 과거 기록입니다.")
