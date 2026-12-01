"""home.py — 시작 화면: 상담 시작 버튼 + 상담 진행 순서 안내 + 준비할 서류(양식 내려받기)

전체 위반사례 통계는 여기 넣지 않고 별도 화면(stats.py)에 둡니다.
"""
import streamlit as st

import ui
from common import CONSULT_STEPS, go_to
from screens import doc_upload

# 상담 단계별 한 줄 설명 (CONSULT_STEPS 순서와 같게)
STEP_DESC = [
    "신청서·성분명세서 PDF를 올리거나, 품목을 직접 골라요.",
    "같은 품목에서 과거에 기록된 위반유형·물질·행정조치를 봐요.",
    "성분명세서의 성분을 확인하고 고쳐요. 성분명세서를 더 올릴 수도 있어요.",
    "입력한 성분이 안전기준에 등재된 물질인지 확인해요.",
    "시험분석·적합확인 또는 표시기준 상담을 요청해요.",
]


def render():
    # ---------- 큰 배너 (왼쪽 글, 오른쪽 그림) ----------
    # 그림을 바꾸려면 assets 폴더에 파일을 넣고 아래 "hero.svg" 를 그 파일 이름으로 바꾸세요.
    image = ui.image_data_uri("hero.svg")
    ui.html(f"""
    <div class="hero">
      <div class="hero-text">
        <div class="eyebrow">생활화학제품 기업 사전상담</div>
        <div class="title">어떤 제품을<br>검토하고 계신가요?</div>
        <div class="desc">품목의 과거 위반사례와 우리 제품 성분을 차례로 살펴보고, 필요한 시험분석 상담으로 이어가세요.</div>
      </div>
      <div class="hero-img" style="background-image:url('{image}')"></div>
    </div>
    """)

    # ---------- 상담 진행 순서 + 시작 버튼 ----------
    with ui.card("start"):
        ui.card_header("상담은 이렇게 진행돼요",
                       "제품의 법적 적합 여부를 판정하지 않는 사전 검토 도구예요.")
        rows = "".join(
            f'<tr><td><b>{label}</b></td><td>{desc}</td></tr>'
            for (label, _), desc in zip(CONSULT_STEPS, STEP_DESC)
        )
        ui.html(f'<table class="rows">{rows}</table>')
        st.write("")
        b1, b2 = st.columns([1, 3], vertical_alignment="center")
        b1.button("상담 시작하기", type="primary", on_click=go_to, args=("product",),
                  use_container_width=True)
        b2.button("전체 위반사례 통계 보기 (참고 자료)", on_click=go_to, args=("stats",))

    # ---------- 준비할 서류 (양식 내려받기) ----------
    with ui.card("forms"):
        ui.card_header("준비할 서류 (있으면 더 빨라요)",
                       "아래 양식을 작성한 뒤 한글에서 'PDF로 저장'하거나, 종이에 작성해 스캔한 PDF로 "
                       "① 품목·제품 정보 화면에서 올려 주세요. 서류가 없어도 직접 입력으로 상담할 수 있어요.")
        doc_upload.form_downloads("forms_home")
