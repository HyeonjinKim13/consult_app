"""
ui.py — 화면 디자인 모음 (색상·글꼴·카드·그래프 모양)

- apply_style(): 앱 전체에 CSS(디자인 규칙)를 적용
- 배너·지표 카드·구역 제목 같은 HTML 조각을 만드는 함수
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
DARK = "#143A35"        # 배너 배경·제목 (짙은 초록)
PRIMARY = "#0E7464"     # 버튼·일반 막대
TEXT = "#0F201C"        # 본문 글자 (거의 검정)
SUBTEXT = "#3F534E"     # 보조 글자 (충분히 진하게)
LINE = "#D5DFDB"        # 테두리
HIGHLIGHT = "#C8323C"   # 제출 성분 강조 (쨍한 빨강)
HEAT_LOW = "#EAF4F0"    # 히트맵 적은 값 (연한 초록)
HEAT_HIGH = "#0B5A4C"   # 히트맵 많은 값 (진한 초록)
FONT = "Pretendard"

# 그래프 크기 기준 (같은 줄의 카드 높이를 맞추기 위해 한 곳에서 정함)
CHART_HEIGHT = 260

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
.stApp p, .stApp li {{ color: {TEXT}; font-weight: 500; font-size: 1rem; }}
.stApp label p {{ font-weight: 700 !important; color: {TEXT} !important; font-size: 0.95rem !important; }}
.block-container {{ max-width: 1180px; padding-top: 1.2rem; padding-bottom: 4rem; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* 제목 */
.stApp h1 {{ font-size: 2.4rem; font-weight: 800; color: {DARK}; letter-spacing: -0.03em; }}
.stApp h2 {{ font-size: 1.7rem; font-weight: 800; color: {DARK}; letter-spacing: -0.02em; }}
.stApp h3 {{ font-size: 1.25rem; font-weight: 800; color: {DARK}; }}
[data-testid="stCaptionContainer"], .stApp small {{ color: {SUBTEXT} !important; font-weight: 500; }}

/* 카드: st.container(key="card_...") 로 만든 상자 — 여백·모서리 통일 */
div[class*="st-key-card"] {{
    background: #FFFFFF; border: 1px solid {LINE}; border-radius: 14px;
    padding: 20px 22px; box-shadow: 0 1px 2px rgba(16,36,31,0.04);
}}
/* 다른 화면의 테두리 상자(st.container(border=True))도 흰 카드처럼 */
[data-testid="stVerticalBlockBorderWrapper"] {{ background: #FFFFFF; border-radius: 14px; }}

/* 버튼 */
.stButton > button {{
    border-radius: 10px; font-weight: 700; padding: 0.5rem 1.1rem;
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
.brand {{ display:flex; align-items:center; gap:12px; padding: 4px 0 16px;
          border-bottom: 1px solid {LINE}; margin-bottom: 16px; }}
.brand-logo {{ width:38px; height:38px; border-radius:10px; background:{PRIMARY};
               display:flex; align-items:flex-end; justify-content:center; gap:3px; padding-bottom:9px; }}
.brand-logo span {{ width:5px; background:#fff; border-radius:2px; }}
.brand-name {{ font-size:1.35rem; font-weight:800; color:{DARK}; letter-spacing:-0.02em; }}

.crumb {{ color:{SUBTEXT}; font-size:0.95rem; font-weight:500; margin: 0 0 10px; }}
.crumb b {{ color:{PRIMARY}; font-weight:700; }}

/* 시작 화면 배너 (좁은 화면에서는 위아래로 쌓임) */
.hero {{ display:flex; border-radius:22px; overflow:hidden; min-height:340px; margin-bottom: 20px; }}
.hero-text {{ flex: 1.15; background:{DARK}; padding: 52px 48px; display:flex;
              flex-direction:column; justify-content:center; }}
.hero-text .eyebrow {{ color:#9FD4C7; font-weight:700; font-size:0.95rem; margin-bottom:14px; }}
.hero-text .title {{ color:#FFFFFF; font-weight:800; font-size:3rem; line-height:1.2;
                     letter-spacing:-0.035em; margin-bottom:18px; }}
.hero-text .desc {{ color:#E3EEEB; font-weight:500; font-size:1.08rem; line-height:1.65; }}
.hero-img {{ flex: 1; min-height: 220px; background-size: cover; background-position: center; }}

/* 결과 화면 배너 (작게) */
.banner {{ background:{DARK}; border-radius:16px; padding: 22px 28px; margin-bottom: 12px; }}
.banner .path {{ color:#9FD4C7; font-weight:700; font-size:0.92rem; margin-bottom:6px; }}
.banner .title {{ color:#FFFFFF; font-weight:800; font-size:1.9rem; letter-spacing:-0.03em; }}

/* 핵심 지표 카드: 화면 폭에 맞춰 4칸 → 2칸 → 1칸 */
.stats {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
          gap: 12px; margin: 4px 0 6px; }}
.stat {{ background:#FFFFFF; border:1px solid {LINE}; border-radius:14px; padding: 16px 18px; }}
.stat.main {{ border-color: {PRIMARY}; box-shadow: inset 4px 0 0 {PRIMARY}; }}
.stat .label {{ color:{TEXT}; font-weight:700; font-size:0.95rem; }}
.stat .value {{ color:{DARK}; font-weight:800; font-size:2.1rem; letter-spacing:-0.03em; margin: 4px 0 2px; }}
.stat .value small {{ font-size:1rem; font-weight:700; margin-left:3px; color:{DARK} !important; }}
.stat .note {{ color:{SUBTEXT}; font-weight:600; font-size:0.88rem; }}
.stats-foot {{ color:{SUBTEXT}; font-size:0.88rem; font-weight:500; margin: 0 0 8px; }}

/* 구역 제목: 왼쪽 초록 막대 + 굵은 제목 + 한 줄 설명 */
.section {{ margin: 34px 0 12px; padding-left: 12px; border-left: 5px solid {PRIMARY}; }}
.section .s-title {{ font-size:1.45rem; font-weight:800; color:{DARK}; letter-spacing:-0.02em; }}
.section .s-desc {{ font-size:0.95rem; font-weight:500; color:{SUBTEXT}; margin-top:2px; }}

/* 카드 제목·단위 */
.card-title {{ font-size:1.12rem; font-weight:800; color:{TEXT}; letter-spacing:-0.01em; }}
.card-unit {{ display:inline-block; font-size:0.8rem; font-weight:700; color:{PRIMARY};
              background:#E6F2EE; border-radius:6px; padding: 2px 7px; margin-left: 6px; vertical-align: 2px; }}
.card-desc {{ color:{SUBTEXT}; font-weight:500; font-size:0.9rem; margin: 4px 0 10px; line-height:1.5; }}
.card-icon {{ width:52px; height:52px; border-radius:14px; background:#E3F1EC; color:{PRIMARY};
              display:flex; align-items:center; justify-content:center; font-size:1.6rem; margin-bottom:14px; }}

.overlap {{ font-weight:800; color:{TEXT}; margin: 2px 0 6px; }}
.badge {{ display:inline-block; background:#FDE8EA; color:{HIGHLIGHT}; font-weight:800;
          font-size:0.8rem; padding: 1px 7px; border-radius:6px; margin-left:6px; }}
.note-box {{ background:#EAF1EE; border-radius:10px; padding: 11px 15px; color:{TEXT};
             font-weight:500; font-size:0.92rem; line-height:1.6; }}
.empty {{ background:#F6F8F7; border:1px dashed #B9C8C3; border-radius:10px; padding: 18px;
          color:{SUBTEXT}; font-weight:600; text-align:center; }}

/* 표 형태 목록 (세부 사유 등): 이름 | 건수 | 비율 */
.rows {{ width:100%; border-collapse: collapse; }}
.rows th {{ text-align:left; font-size:0.82rem; color:{SUBTEXT}; font-weight:700;
            border-bottom: 2px solid {LINE}; padding: 6px 4px; }}
.rows td {{ padding: 10px 4px; border-bottom: 1px solid {LINE}; font-weight:600; color:{TEXT}; font-size:0.97rem; }}
.rows td.num, .rows th.num {{ text-align:right; white-space:nowrap; }}
.rows td.num b {{ color:{DARK}; font-weight:800; }}

/* 선택 유형 요약 띠 */
.pick-sum {{ display:flex; flex-wrap:wrap; gap: 8px 24px; align-items:baseline;
             background:#FFFFFF; border:1px solid {LINE}; border-radius:14px; padding: 14px 20px; margin: 6px 0 12px; }}
.pick-sum .name {{ font-size:1.2rem; font-weight:800; color:{DARK}; }}
.pick-sum .big {{ font-size:1.6rem; font-weight:800; color:{DARK}; }}
.pick-sum .sub {{ font-size:0.92rem; font-weight:600; color:{SUBTEXT}; }}

@media (max-width: 760px) {{
  .hero {{ flex-direction: column; }}
  .hero-text {{ padding: 32px 26px; }}
  .hero-text .title {{ font-size: 2.1rem; }}
  .banner .title {{ font-size: 1.5rem; }}
}}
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


def card_header(title, desc=None, unit=None):
    """카드 제목 + (단위 표시) + 한 줄 설명"""
    unit_html = f'<span class="card-unit">{unit}</span>' if unit else ""
    html(f'<div class="card-title">{title}{unit_html}</div>'
         + (f'<div class="card-desc">{desc}</div>' if desc else ""))


def section(title, desc=None):
    """구역 제목 (예: 주요 위반 현황)"""
    html(f'<div class="section"><div class="s-title">{title}</div>'
         + (f'<div class="s-desc">{desc}</div>' if desc else "") + "</div>")


def empty(message):
    """데이터가 없을 때 보여줄 회색 상자"""
    html(f'<div class="empty">{message}</div>')


def pct(part, whole):
    """비율(%) 글자. 분모가 0이면 '-'"""
    return f"{part / whole * 100:.1f}%" if whole else "-"


def stat_cards(items, foot=None):
    """핵심 지표 카드 한 줄. items = [(제목, 숫자, 아래 설명), ...]  첫 칸은 강조"""
    cells = "".join(
        f'<div class="stat{" main" if i == 0 else ""}"><div class="label">{label}</div>'
        f'<div class="value">{value:,}<small>건</small></div>'
        f'<div class="note">{note}</div></div>'
        for i, (label, value, note) in enumerate(items)
    )
    html(f'<div class="stats">{cells}</div>' + (f'<div class="stats-foot">{foot}</div>' if foot else ""))


def rows_table(table, base, name_title="구분"):
    """'구분'·'건수' 표 → 이름 | 건수 | 비율(분모 base) 목록"""
    body = "".join(
        f'<tr><td>{r["구분"]}</td><td class="num"><b>{r["건수"]:,}건</b></td>'
        f'<td class="num">{pct(r["건수"], base)}</td></tr>'
        for _, r in table.iterrows()
    )
    html(f'<table class="rows"><tr><th>{name_title}</th><th class="num">건수</th>'
         f'<th class="num">비율</th></tr>{body}</table>')


# ------------------------------------------------------------------
# 그래프 공통 모양
# ※ 그래프 안의 열 이름은 영문(label, count)을 씁니다. 그래프 도구가 한글 열 이름을
#    계산식에서 잘 처리하지 못할 수 있기 때문입니다. 화면에 보이는 글자는 title 로 한글 지정.
# ------------------------------------------------------------------
def finish_chart(chart):
    """글꼴을 굵고 진하게, 배경 격자는 없애서 또렷하게"""
    return (chart
            .configure(font=FONT, background="#FFFFFF")
            .configure_view(stroke=None)
            .configure_axis(labelFontSize=14, labelColor=TEXT, labelFontWeight=700,
                            titleFontSize=12, titleColor=SUBTEXT, titleFontWeight=600,
                            grid=False, domain=False, ticks=False, labelPadding=8)
            .configure_legend(labelFontSize=13, labelColor=TEXT, labelFontWeight=700))


def bar_chart(table, color=PRIMARY, base=None, height=CHART_HEIGHT):
    """'구분'·'건수' 표 → 가로 막대 + 끝에 '건수 (비율)' 글자
    base 를 주면 비율(건수 ÷ base)도 함께 표시합니다."""
    if table.empty or table["건수"].sum() == 0:
        empty("데이터 없음")
        return
    data = table.rename(columns={"구분": "label", "건수": "count"}).copy()
    if base:
        data["text"] = data["count"].apply(lambda n: f"{n:,}건 ({pct(n, base)})")
    else:
        data["text"] = data["count"].apply(lambda n: f"{n:,}건")

    chart_base = alt.Chart(data).encode(
        y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=150)),
        x=alt.X("count:Q", title=None, axis=None,
                scale=alt.Scale(domain=[0, data["count"].max() * 1.9])),
        tooltip=[alt.Tooltip("label:N", title="구분"), alt.Tooltip("count:Q", title="건수", format=",")],
    )
    bars = chart_base.mark_bar(color=color, size=22, cornerRadiusEnd=5)
    text = chart_base.mark_text(align="left", dx=7, fontSize=14, fontWeight="bold", color=TEXT).encode(
        text="text:N")
    chart = alt.layer(bars, text).properties(height=height)
    st.altair_chart(finish_chart(chart), use_container_width=True, theme=None)


def heatmap(table, height=CHART_HEIGHT):
    """위반유형 × 행정조치 교차표 → 많을수록 진한 초록 히트맵"""
    data = (table.reset_index(names="vtype")
                 .melt(id_vars="vtype", var_name="action", value_name="count"))
    if data["count"].sum() == 0:
        empty("데이터 없음")
        return
    row_order = list(table.index)
    col_order = list(table.columns)
    threshold = data["count"].max() * 0.45   # 이보다 큰 칸은 흰 글씨

    base = alt.Chart(data).encode(
        x=alt.X("action:N", sort=col_order, title=None, axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("vtype:N", sort=row_order, title=None, axis=alt.Axis(labelLimit=200)),
        tooltip=[alt.Tooltip("vtype:N", title="위반유형"), alt.Tooltip("action:N", title="행정조치"),
                 alt.Tooltip("count:Q", title="건수", format=",")],
    )
    rects = base.mark_rect(cornerRadius=5, stroke="#FFFFFF", strokeWidth=3).encode(
        color=alt.Color("count:Q", legend=None, scale=alt.Scale(range=[HEAT_LOW, HEAT_HIGH])))
    text = base.mark_text(fontSize=14, fontWeight="bold").encode(
        text=alt.Text("count:Q", format=","),
        color=alt.condition(f"datum.count > {threshold}", alt.value("#FFFFFF"), alt.value(TEXT)))
    chart = alt.layer(rects, text).properties(height=height)
    st.altair_chart(finish_chart(chart), use_container_width=True, theme=None)
