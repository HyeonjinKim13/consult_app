"""upload.py — 서류 업로드 화면

1단계에서는 파일을 '받기만' 하고 내용은 읽지 않습니다.
(PDF 판독은 4단계, OCR·AI는 5단계에서 추가)
"""
import streamlit as st

from common import breadcrumb, go_to


def render():
    breadcrumb("upload")
    st.header("신청서와 성분명세서를 올려 주세요")
    st.write("신청서의 품목·용도·제형과 기업에서 보관 중인 완제품 성분명세서를 함께 확인합니다.")

    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.subheader("확인신청서 첫 장")
            st.caption("품목·제품명·용도·제형이 기재된 PDF")
            application = st.file_uploader("신청서 PDF", type=["pdf"], key="up_application")
    with col2:
        with st.container(border=True):
            st.subheader("완제품 성분명세서")
            st.caption("성분명세표·배합성분표 등 기업 자체 양식 PDF. 물질명과 배합비·단위가 보이는 자료")
            ingredient_doc = st.file_uploader("성분명세서 PDF", type=["pdf"], key="up_ingredients")

    st.info("개인·기업 식별정보가 있는 실제 접수서류는 시험용으로 올리지 말고, 가상 예시 서류를 사용해 주세요.")

    b1, b2 = st.columns(2)
    b1.button("품목 직접 선택", on_click=go_to, args=("select",))

    # 두 파일이 모두 있어야 '서류 읽기' 버튼이 눌림
    both_ready = application is not None and ingredient_doc is not None
    if b2.button("서류 읽기", type="primary", disabled=not both_ready):
        # 1단계: 파일 이름만 기억하고 확인 화면으로 이동 (내용 추출 없음)
        st.session_state.uploaded_names = [application.name, ingredient_doc.name]
        st.session_state.came_from = "upload"
        st.session_state.page = "review"
        st.rerun()

    if not both_ready:
        st.caption("두 파일을 모두 올리면 '서류 읽기'를 누를 수 있습니다.")
