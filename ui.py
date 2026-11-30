"""
ui.py — 화면 디자인 모음 (색상·글꼴·카드·그래프 모양)

- apply_style(): 앱 전체에 CSS(디자인 규칙)를 적용
- 배너·숫자 카드·제목 같은 HTML 조각을 만드는 함수
- 그래프 공통 모양(굵은 글씨, 진한 색)을 정하는 함수

색을 바꾸고 싶으면 아래 '색상' 부분의 값만 고치면 됩니다.
"""
import base64
import textwrap
from pathlib import Path

import altair as alt
import streamlit as st

# ------------------------------------------------------------------
# 색상 (시안 기준)
# ------------------------------------------------------------------
DARK = "#143A35"        # 배너 배경 (짙은 초록)
PRIMARY = "#0E7464"     # 버튼·일반 막대
TEXT = "#10241F"        # 본문 글자
SUBTEXT = "#4A5F5A"     # 보조 글자
LINE = "#DCE5E1"        # 테두리
HIGHLIGHT = "#C8323C"   # 제출 성분 강조 (쨍한 빨강)
HEAT_LOW = "#EAF4F0"    # 히트맵 적은 값 (연한 초록)
HEAT_HIGH = "#0B5A4C"   # 히트맵 많은 값 (진한 초록)
FONT = "Pretendard"

ASSETS = Path(__file__).parent / "assets"

CSS = f"""
<style>
/* 글꼴: Pretendard (또렷한 한글 웹폰트). 인터넷이 없으면 맑은 고딕으로 표시 */
@import url("https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css");

.stApp, .stApp p, .stApp li, .stApp label, .stApp td, .stApp th,
.stApp input, .stApp textarea, .stApp button, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
    font-family: '{FONT}', 'Malgun Gothic', sans-serif !important;
    -webkit-font-smoothing: antialiased;
}}
.stApp {{ background: #F4F6F3; color: {TEXT}; }}
.stApp p, .stApp li {{ color: {TEXT}; font-weight: 500; }}
.block-container {{ max-width: 1180px; padding-top: 1.2rem; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* 제목: 굵고 진하게 */
.stApp h1 {{ font-size: 2.6rem; font-weight: 800; color: {DARK}; letter-spacing: -0.03em; }}
.stApp h2 {{ font-size: 1.8rem; font-weight: 800; color: {DARK}; letter-spacing: -0.02em; }}
.stApp h3 {{ font-size: 1.3rem; font-weight: 800; color: {DARK}; }}
/* 작은 설명 글씨도 너무 흐리지 않게 */
[data-testid="stCaptionContainer"], .stApp small {{ color: {SUBTEXT} !important; font-weight: 500; }}

/* 카드: st.container(key="card_...") 로 만든 상자 */
div[class*="st-key-card"] {{
    background: #FFFFFF; border: 1px solid {LINE}; border-radius: 16px;
    padding: 22px 24px; box-shadow: 0 1px 2px rgba(16,36,31,0.04);
}}

/* 다른 화면의 테두리 상자(st.container(border=True))도 흰 카드처럼 */
[data-testid="stVerticalBlockBorderWrapper"] {{ background: #FFFFFF; border-radius: 16px; }}

/* 버튼 */
.stButton > button {{
    border-radius: 10px; font-weight: 700; padding: 0.55rem 1.15rem;
    border: 1px solid #A9BAB5; color: {TEXT}; background: #FFFFFF;
}}
.stButton > button[kind="primary"], button[data-testid="stBaseButton-primary"] {{
    background: {PRIMARY}; border-color: {PRIMARY}; color: #FFFFFF;
}}
.stButton > button:hover {{ border-color: {PRIMARY}; color: {PRIMARY}; }}
.stButton > button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover {{
    background: #0A5D50; color: #FFFFFF;
}}

/* 파일 올리기 칸 */
[data-testid="stFileUploaderDropzone"] {{
    background: #F3F7F5; border: 1px dashed #8FAAA3; border-radius: 12px;
}}

/* 사이드바 */
section[data-testid="stSidebar"] {{ background: #FFFFFF; border-right: 1px solid {LINE}; }}

/* ---- 직접 만든 HTML 조각 ---- */
.brand {{ display:flex; align-items:center; gap:12px; padding: 4px 0 18px;
          border-bottom: 1px solid {LINE}; margin-bottom: 18px; }}
.brand-logo {{ width:38px; height:38px; border-radius:10px; background:{PRIMARY};
               display:flex; align-items:flex-end; justify-content:center; gap:3px; padding-bottom:9px; }}
.brand-logo span {{ width:5px; background:#fff; border-radius:2px; }}
.brand-name {{ font-size:1.35rem; font-weight:800; color:{DARK}; letter-spacing:-0.02em; }}

.crumb {{ color:{SUBTEXT}; font-size:0.95rem; font-weight:500; margin: 0 0 10px; }}
.crumb b {{ color:{PRIMARY}; font-weight:600; }}

.hero {{ display:flex; border-radius:22px; overflow:hidden; min-height:340px; margin-bottom: 20px; }}
.hero-text {{ flex: 1.15; background:{DARK}; padding: 52px 48px; display:flex;
              flex-direction:column; justify-content:center; }}
.hero-text .eyebrow {{ color:#9FD4C7; font-weight:700; font-size:0.95rem; margin-bottom:14px; }}
.hero-text .title {{ color:#FFFFFF; font-weight:800; font-size:3rem; line-height:1.2;
                     letter-spacing:-0.035em; margin-bottom:18px; }}
.hero-text .desc {{ color:#E3EEEB; font-weight:500; font-size:1.08rem; line-height:1.65; }}
.hero-img {{ flex: 1; background-size: cover; background-position: center; }}

.banner {{ background:{DARK}; border-radius:20px; padding: 30px 34px; margin-bottom: 14px; }}
.banner .path {{ color:#9FD4C7; font-weight:700; font-size:0.95rem; margin-bottom:8px; }}
.banner .title {{ color:#FFFFFF; font-weight:800; font-size:2.4rem; letter-spacing:-0.03em; }}
.banner .desc {{ color:#E3EEEB; font-weight:500; font-size:1.05rem; margin-top:10px; }}

.stats {{ display:grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 6px 0 18px; }}
.stat {{ background:#FFFFFF; border:1px solid {LINE}; border-radius:16px; padding: 20px 22px; }}
.stat .label {{ color:{SUBTEXT}; font-weight:600; font-size:0.95rem; }}
.stat .value {{ color:{DARK}; font-weight:800; font-size:2.5rem; letter-spacing:-0.03em; margin: 6px 0 4px; }}
.stat .value small {{ font-size:1rem; font-weight:700; margin-left:3px; color:{DARK} !important; }}
.stat .note {{ color:{SUBTEXT}; font-weight:500; font-size:0.9rem; }}

.card-title {{ font-size:1.35rem; font-weight:800; color:{DARK}; letter-spacing:-0.02em; margin-bottom:4px; }}
.card-desc {{ color:{SUBTEXT}; font-weight:500; font-size:0.93rem; margin-bottom:12px; line-height:1.55; }}
.card-icon {{ width:52px; height:52px; border-radius:14px; background:#E3F1EC; color:{PRIMARY};
              display:flex; align-items:center; justify-content:center; font-size:1.6rem; margin-bottom:14px; }}
.overlap {{ font-weight:800; color:{TEXT}; margin: 2px 0 6px; }}
.badge {{ display:inline-block; background:#FDE8EA; color:{HIGHLIGHT}; font-weight:800;
          font-size:0.82rem; padding: 2px 8px; border-radius:6px; margin-left:6px; }}
.note-box {{ background:#EEF4F1; border-radius:12px; padding: 12px 16px; color:{TEXT};
             font-weight:500; font-size:0.93rem; margin-top: 8px; line-height:1.7; }}
.row-item {{ display:flex; justify-content:space-between; padding: 11px 0;
             border-bottom: 1px solid {LINE}; font-weight:600; color:{TEXT}; }}
.row-item b {{ color:{PRIMARY}; font-weight:800; }}
</style>
"""


def apply_style():
    """앱 전체에 디자인 규칙(CSS)을 적용합니다. app.py 에서 한 번 부릅니다."""
    st.markdown(CSS, unsafe_allow_html=True)


def html(text):
    """HTML 조각을 화면에 그립니다.
    (앞쪽 들여쓰기를 없애야 코드 상자로 잘못 표시되지 않음)"""
    st.markdown(textwrap.dedent(text).strip(), unsafe_allow_html=True)


def brand_bar():
    """화면 맨 위 로고 + 서비스 이름"""
    html('<div class="brand"><div class="brand-logo">'
         '<span style="height:9px"></span><span style="height:15px"></span><span style="height:20px"></span>'
         '</div><div class="brand-name">생활화학제품 상담실</div></div>')


def image_data_uri(filename):
    """assets 폴더의 그림을 HTML 안에 넣을 수 있는 글자로 바꿉니다."""
    path = ASSETS / filename
    mime = "image/svg+xml" if path.suffix == ".svg" else f"image/{path.suffix[1:]}"
    data = base64.b64encode(path.read_bytes()).decode()
    return f"data:{mime};base64,{data}"


def card(key):
    """흰색 카드 상자. 사용법: with ui.card("이름"): ..."""
    return st.container(key=f"card_{key}")


def card_header(title, desc=None):
    html(f'<div class="card-title">{title}</div>'
         + (f'<div class="card-desc">{desc}</div>' if desc else ""))


def stat_cards(items):
    """숫자 카드 여러 개를 한 줄로. items = [(제목, 숫자, 아래 설명), ...]"""
    cells = "".join(
        f'<div class="stat"><div class="label">{label}</div>'
        f'<div class="value">{value:,}<small>건</small></div>'
        f'<div class="note">{note}</div></div>'
        for label, value, note in items
    )
    html(f'<div class="stats">{cells}</div>')


# ------------------------------------------------------------------
# 그래프 공통 모양
# ※ 그래프 안의 열 이름은 영문(label, count)을 씁니다. 그래프 도구가 한글 열 이름을
#    계산식에서 잘 처리하지 못할 수 있기 때문입니다. 화면에 보이는 글자는 title 로 한글 지정.
# ------------------------------------------------------------------
def finish_chart(chart):
    """글꼴을 굵고 진하게, 배경 격자는 없애서 또렷하게"""
    return (chart
            .configure(font=FONT)
            .configure_view(stroke=None)
            .configure_axis(labelFontSize=13, labelColor=TEXT, labelFontWeight=600,
                            titleFontSize=12, titleColor=SUBTEXT, titleFontWeight=600,
                            grid=False, domain=False, ticks=False, labelPadding=8)
            .configure_legend(labelFontSize=13, labelColor=TEXT, labelFontWeight=600))


def bar_chart(table, color=PRIMARY):
    """'구분'·'건수' 표 → 가로 막대 + 끝에 건수 글자"""
    if table.empty:
        html('<div class="card-desc">표시할 기록이 없습니다.</div>')
        return
    data = table.rename(columns={"구분": "label", "건수": "count"})
    base = alt.Chart(data).encode(
        y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=180)),
        x=alt.X("count:Q", title=None, axis=None,
                scale=alt.Scale(domain=[0, data["count"].max() * 1.18])),
        tooltip=[alt.Tooltip("label:N", title="구분"), alt.Tooltip("count:Q", title="건수", format=",")],
    )
    bars = base.mark_bar(color=color, size=20, cornerRadiusEnd=5)
    text = base.mark_text(align="left", dx=6, fontSize=13, fontWeight="bold", color=TEXT).encode(
        text=alt.Text("count:Q", format=","))
    chart = alt.layer(bars, text).properties(height=max(120, 40 * len(data)))
    st.altair_chart(finish_chart(chart), use_container_width=True, theme=None)


def heatmap(table):
    """위반유형 × 행정조치 교차표 → 많을수록 진한 초록 히트맵"""
    data = (table.reset_index(names="vtype")
                 .melt(id_vars="vtype", var_name="action", value_name="count"))
    row_order = list(table.index)
    col_order = list(table.columns)
    threshold = data["count"].max() * 0.45   # 이보다 큰 칸은 흰 글씨

    base = alt.Chart(data).encode(
        x=alt.X("action:N", sort=col_order, title=None, axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("vtype:N", sort=row_order, title=None, axis=alt.Axis(labelLimit=200)),
        tooltip=[alt.Tooltip("vtype:N", title="위반유형"), alt.Tooltip("action:N", title="행정조치"),
                 alt.Tooltip("count:Q", title="건수", format=",")],
    )
    rects = base.mark_rect(cornerRadius=6, stroke="#FFFFFF", strokeWidth=4).encode(
        color=alt.Color("count:Q", legend=None,
                        scale=alt.Scale(range=[HEAT_LOW, HEAT_HIGH])))
    text = base.mark_text(fontSize=14, fontWeight="bold").encode(
        text=alt.Text("count:Q", format=","),
        color=alt.condition(f"datum.count > {threshold}", alt.value("#FFFFFF"), alt.value(TEXT)))
    chart = alt.layer(rects, text).properties(height=58 * len(row_order))
    st.altair_chart(finish_chart(chart), use_container_width=True, theme=None)
