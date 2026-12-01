"""
app.py — 앱의 시작 파일 (여기서 실행합니다)

하는 일
1. 페이지 기본 설정과 디자인 적용
2. 왼쪽 사이드바: '상담 진행' 단계와 '참고 자료'(전체 통계)를 나눠 표시
3. st.session_state.page 값에 따라 알맞은 화면 파일을 불러와 그림

실행:  python -m streamlit run app.py
"""
import streamlit as st

import ui
from common import CONSULT_PAGES, CONSULT_STEPS, go_to, init_state
from screens import consult, home, report, review, screening, select_item, stats

# 페이지 제목·레이아웃 (반드시 다른 st 명령보다 먼저)
st.set_page_config(page_title="생활화학제품 상담실", page_icon="🧪", layout="wide")

# 세션 상태 기본값 준비
init_state()

# ------------------------------------------------------------------
# 화면에 '새로 들어왔는지' 기록 (성분 입력 화면에서 입력 유지에 사용)
# ------------------------------------------------------------------
page = st.session_state.page
st.session_state.just_entered = st.session_state.prev_page != page
st.session_state.prev_page = page
if page in CONSULT_PAGES:
    st.session_state.last_consult_page = page   # 통계 화면에서 돌아올 곳

# 디자인(글꼴·색·카드 모양) 적용 + 맨 위 로고
ui.apply_style()
ui.brand_bar()

# ------------------------------------------------------------------
# 사이드바: 상담 진행 / 참고 자료
# ------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 생활화학제품 상담실")

    st.caption("상담 진행")
    st.button("시작", key="nav_home", on_click=go_to, args=("home",),
              type="primary" if page == "home" else "secondary", use_container_width=True)
    for label, pages in CONSULT_STEPS:
        # 현재 화면이 그 단계에 속하면 강조(primary) 색으로 표시
        st.button(label, key=f"nav_{pages[0]}", on_click=go_to, args=(pages[0],),
                  type="primary" if page in pages else "secondary", use_container_width=True)

    st.write("")
    st.caption("참고 자료")
    st.button("전체 위반사례 통계", key="nav_stats", on_click=go_to, args=("stats",),
              type="primary" if page == "stats" else "secondary", use_container_width=True)

# ------------------------------------------------------------------
# 화면 연결표: page 값 → 그 화면을 그리는 함수
# ------------------------------------------------------------------
ROUTES = {
    "home": home.render,
    "product": select_item.render,
    "report": report.render,
    "ingredients": review.render,
    "screening": screening.render,
    "testing": lambda: consult.render("testing"),
    "label": lambda: consult.render("label"),
    "stats": stats.render,
}

try:
    ROUTES.get(page, home.render)()
except FileNotFoundError as error:
    # 데이터 파일이 없을 때 빨간 오류 대신 알기 쉬운 안내
    st.error(f"데이터 파일을 찾지 못했어요: {error.filename}\n\n"
             "consult_app/data 폴더에 파일이 있는지 확인해 주세요.")
