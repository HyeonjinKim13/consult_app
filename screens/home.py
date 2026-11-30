"""home.py — 시작 화면: 서류로 시작할지, 품목을 직접 고를지 선택"""
import streamlit as st

import ui
from common import go_to


def start_with(path):
    """어느 경로로 시작했는지 기억하고 해당 화면으로 이동"""
    st.session_state.came_from = path
    go_to(path)


def render():
    # ---------- 큰 배너 (왼쪽 글, 오른쪽 그림) ----------
    # 그림을 바꾸려면 assets 폴더에 파일을 넣고 아래 "hero.svg" 를 그 파일 이름으로 바꾸세요.
    image = ui.image_data_uri("hero.svg")
    ui.html(f"""
    <div class="hero">
      <div class="hero-text">
        <div class="eyebrow">생활화학제품 기업 사전상담</div>
        <div class="title">어떤 제품을<br>검토하고 계신가요?</div>
        <div class="desc">제품의 품목을 찾고, 같은 품목에서 반복된 위반사례와<br>우리 제품의 확인사항을 살펴보세요.</div>
      </div>
      <div class="hero-img" style="background-image:url('{image}')"></div>
    </div>
    """)

    # ---------- 시작 방법 카드 두 개 ----------
    left, right = st.columns(2, gap="medium")

    with left:
        with ui.card("start_upload"):
            ui.html('<div class="card-icon">▤</div>')
            ui.card_header("제품 서류로 분석하기",
                           "신청서 첫 장과 기업의 완제품 성분명세서로 품목 기준과 과거 위반사례를 대조해요.")
            st.button("서류로 시작하기", type="primary",
                      on_click=start_with, args=("upload",))

    with right:
        with ui.card("start_select"):
            ui.html('<div class="card-icon">▦</div>')
            ui.card_header("품목을 직접 선택할게요",
                           "대분류와 중분류를 골라 해당 품목의 위반사례를 확인해요.")
            st.button("품목 선택하기", on_click=start_with, args=("select",))
