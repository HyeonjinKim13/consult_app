"""
common.py — 여러 화면이 함께 쓰는 설정과 도우미 함수

- 화면 이름 목록(PAGES)과 상담 단계 목록(CONSULT_STEPS)
- 화면 이동 함수(go_to)
- 세션 상태 초기값(init_state)
- 품목 선택 여부 확인(require_item)
"""
import streamlit as st

# ------------------------------------------------------------------
# 1) 화면 목록
#    왼쪽: 코드 안에서 쓰는 이름(영문), 오른쪽: 사용자에게 보이는 이름
# ------------------------------------------------------------------
PAGES = {
    "home": "시작",
    "product": "품목·제품 정보",
    "report": "과거 위반사례",
    "ingredients": "성분 입력",
    "screening": "성분 기준 스크리닝",
    "testing": "시험분석·적합확인 상담",
    "label": "표시기준 컨설팅",
    "stats": "전체 위반사례 통계",
}

# 상담 흐름 단계 (단계 표시줄·사이드바·이전/다음 버튼이 모두 이 목록을 씀)
#   (단계 이름, 그 단계에 속하는 화면들)  ※ 첫 화면이 그 단계의 대표 화면
CONSULT_STEPS = [
    ("① 품목·제품 정보", ["product"]),
    ("② 과거 위반사례", ["report"]),
    ("③ 성분 입력", ["ingredients"]),
    ("④ 성분 기준 스크리닝", ["screening"]),
    ("⑤ 상담", ["testing", "label"]),
]
CONSULT_PAGES = [p for _, pages in CONSULT_STEPS for p in pages]

# 과거 위반사례 화면에 반복해서 보여줄 안내 문구
NOTICE = (
    "이 결과는 **사전 검토 참고 정보**입니다. 과거 위반사례의 기록 빈도를 보여줄 뿐, "
    "제품의 법적 적합 여부를 판정하지 않습니다."
)


def init_state():
    """앱이 처음 열릴 때 한 번만 기본값을 넣어 둡니다.
    st.session_state 는 화면을 이동해도 유지되는 '메모장' 같은 저장공간입니다."""
    defaults = {
        "page": "home",               # 현재 화면
        "prev_page": None,            # 바로 전에 그린 화면 (화면에 '새로 들어왔는지' 판단용)
        "last_consult_page": "product",  # 마지막으로 본 상담 화면 (통계 화면에서 돌아갈 곳)
        "selected_group": None,       # 선택된 대분류
        "selected_type": None,        # 선택된 중분류 (= 품목)
        "product_info": {},           # 제품명·용도·제형 (① 화면에서 입력)
        "ingredients": None,          # 저장된 성분표 (pandas DataFrame)
        "ingredients_draft": None,    # 성분표 편집 중 임시본 (화면을 떠나도 입력 유지용)
        "ingredient_source": None,    # '직접 입력' / '예시' / '시험 세트' / '성분명세서'
        "link_excluded": [],          # ④에서 '아니에요'를 누른 원문 성분명 (기타로 이동)
        "typo_answers": {},           # ④ '이 물질이 맞나요?' 답 {원문 성분명: 'yes' / 'no'}
        # 서류 올리기 (파일 자체는 저장하지 않고, 읽어 낸 값만 기억 — screens/doc_upload.py)
        "application_filled": None,   # ① '이 내용으로 채우기'를 누른 파일
        "composition_loaded": None,   # 성분 표에 넣은 성분명세서 파일
        "composition_origin": None,   # 성분명세서를 올린 화면 ('①' / '③')
        "unclear_names": [],          # 스캔본에서 흐릿해 확인이 필요한 성분명
        "scan_sent": [],              # 스캔본을 AI로 읽은 기록 [{서류, 쪽}] (안내 문구용)
        "loaded_docs": {},            # ①에서 불러온 서류 요약 {서류: 문구} (다시 왔을 때 안내용)
        "consult_inputs": {},         # ⑤ 상담 입력값 (준비 단계·상담 항목·메모·연락처) — 화면 이동 후에도 유지
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def go_to(page):
    """화면 이동. 버튼의 on_click 에 넣어 사용합니다.
    예) st.button("다음", on_click=go_to, args=("report",))"""
    st.session_state.page = page


def step_index(page):
    """화면이 상담 몇 번째 단계인지 (0부터). 상담 화면이 아니면 None."""
    for i, (_, pages) in enumerate(CONSULT_STEPS):
        if page in pages:
            return i
    return None


def breadcrumb(page):
    """화면 위쪽에 '상담 / 현재 화면' 또는 '참고 자료 / 현재 화면' 경로를 표시합니다."""
    area = "참고 자료" if page == "stats" else "상담"
    st.markdown(f'<div class="crumb"><b>{area}</b>  /  {PAGES[page]}</div>',
                unsafe_allow_html=True)


def selected_item_text():
    """선택된 품목을 '대분류 › 중분류' 글자로 돌려줍니다. 없으면 None."""
    group = st.session_state.selected_group
    item = st.session_state.selected_type
    if group and item:
        return f"{group}  ›  {item}"
    return None


def require_item():
    """품목이 정해졌는지 확인합니다.
    없으면 안내와 '① 품목 정보로 가기' 버튼을 보여주고 False 를 돌려줍니다.
    사용법: if not require_item(): return"""
    if st.session_state.selected_type:
        return True
    st.info("먼저 ① 품목·제품 정보에서 품목을 선택해 주세요.")
    st.button("① 품목 정보로 가기", type="primary", on_click=go_to, args=("product",))
    return False
