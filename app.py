"""
app.py — 앱의 시작 파일 (여기서 실행합니다)

하는 일
1. 페이지 기본 설정
2. 왼쪽 사이드바에 '화면 목록' 표시
3. st.session_state.page 값에 따라 알맞은 화면 파일을 불러와 그림

실행:  python -m streamlit run app.py
"""
import streamlit as st

import ui
from common import PAGES, go_to, init_state
from screens import consult, home, report, review, select_item, upload

# 페이지 제목·레이아웃 (반드시 다른 st 명령보다 먼저)
st.set_page_config(page_title="생활화학제품 상담실", page_icon="🧪", layout="wide")

# 세션 상태 기본값 준비
init_state()

# 디자인(글꼴·색·카드 모양) 적용 + 맨 위 로고
ui.apply_style()
ui.brand_bar()

# ------------------------------------------------------------------
# 사이드바: 화면 목록 (시안의 '화면 목록' 메뉴에 해당)
# ------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 생활화학제품 상담실")
    st.caption("화면 목록")
    for key, title in PAGES.items():
        # 현재 화면 버튼은 강조(primary) 색으로 표시
        btn_type = "primary" if st.session_state.page == key else "secondary"
        st.button(title, key=f"nav_{key}", on_click=go_to, args=(key,),
                  type=btn_type, use_container_width=True)

# ------------------------------------------------------------------
# 화면 연결표: page 값 → 그 화면을 그리는 함수
# ------------------------------------------------------------------
ROUTES = {
    "home": home.render,
    "select": select_item.render,
    "upload": upload.render,
    "review": review.render,
    "report": report.render,
    "testing": lambda: consult.render("testing"),
    "label": lambda: consult.render("label"),
}

ROUTES[st.session_state.page]()
