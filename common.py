"""
common.py — 여러 화면이 함께 쓰는 설정과 도우미 함수

- 화면 이름 목록(PAGES)
- 화면 이동 함수(go_to)
- 세션 상태 초기값(init_state)
"""
import streamlit as st

# ------------------------------------------------------------------
# 1) 화면 목록
#    왼쪽: 코드 안에서 쓰는 이름(영문), 오른쪽: 사용자에게 보이는 이름
# ------------------------------------------------------------------
PAGES = {
    "home": "시작하기",
    "select": "품목 직접 선택",
    "upload": "서류 선택",
    "review": "품목·성분 확인",
    "report": "품목별 위반 분석",
    "testing": "시험분석·적합확인 상담",
    "label": "표시기준 컨설팅",
}

# ※ 품목 목록(대분류 → 중분류)은 2단계부터 analysis.py 의
#   get_item_categories() 가 위반 데이터에서 직접 만듭니다.

# 결과 화면 등에 반복해서 보여줄 안내 문구
NOTICE = (
    "이 결과는 **사전 검토 참고 정보**입니다. 과거 위반사례의 기록 빈도를 보여줄 뿐, "
    "제품의 법적 적합 여부를 판정하지 않습니다."
)


def init_state():
    """앱이 처음 열릴 때 한 번만 기본값을 넣어 둡니다.
    st.session_state 는 화면을 이동해도 유지되는 '메모장' 같은 저장공간입니다."""
    defaults = {
        "page": "home",              # 현재 화면
        "selected_group": None,      # 선택된 대분류
        "selected_type": None,       # 선택된 중분류
        "came_from": None,           # 'select'(직접 선택) 또는 'upload'(서류)
        "uploaded_names": [],        # 올린 파일 이름 (1단계에서는 이름만 기억)
        "product_info": {},          # 제품명·용도·제형 (확인 화면에서 입력)
        "ingredients": None,         # 확인된 성분표 (pandas DataFrame)
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def go_to(page):
    """화면 이동. 버튼의 on_click 에 넣어 사용합니다.
    예) st.button("품목 선택하기", on_click=go_to, args=("select",))"""
    st.session_state.page = page


def breadcrumb(page):
    """화면 위쪽에 '시작 / 현재 화면' 경로를 표시합니다."""
    st.markdown(f'<div class="crumb"><b>시작</b>  /  {PAGES[page]}</div>',
                unsafe_allow_html=True)


def selected_item_text():
    """선택된 품목을 '대분류 › 중분류' 글자로 돌려줍니다. 없으면 None."""
    group = st.session_state.selected_group
    item = st.session_state.selected_type
    if group and item:
        return f"{group}  ›  {item}"
    return None
