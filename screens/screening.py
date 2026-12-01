"""screening.py — ④ 성분 확인 결과 (제출 성분 사전 스크리닝)

과거 위반사례 통계(②)와 구분되는 '내가 입력한 서류 기준' 화면입니다.

기업이 볼 내용만 세 칸으로 정리합니다. (계산: standards.organize)
  ■ 함유금지 물질      ■ 함량제한 물질      ■ 확인이 필요한 성분
  + '이 물질이 맞나요?' 질문 (꼭 필요할 때만, 예/아니오)
  + 기타 성분 (접힘), 이 결과는 어떻게 만들었나요? (접힘)

- 같은 물질은 한 줄로 합치고 '입력한 이름'을 함께 보여줍니다.
- 잘못 연결된 줄은 '아니에요'로 기타로 뺄 수 있습니다. (수기 입력 없음)
- 확인이 애매한 이름은 AI로 한 번 더 검토합니다 (llm.py). 'AI가 같은 물질로 확인'한 이름은 묻지 않고 넣고,
  '아니에요'로 뺄 수 있습니다. 어떤 AI·API를 썼는지는 화면에 밝히지 않습니다.
- 화면 문구 원칙: 적합/부적합·위반·실제 함유 단정·배합비 안내·점수·내부 용어는 보여주지 않습니다.
"""
from html import escape

import streamlit as st

import matching
import standards
import ui
from common import breadcrumb, go_to, require_item

LIMIT_NOTICE = ("입력한 성분명을 자동으로 연결한 사전 스크리닝 결과예요. "
                "특이한 표기나 혼합물로 적힌 성분은 놓칠 수 있으니, 시험분석 상담에서 함께 확인해 주세요.")

# 안전기준 목록에 이름이 있을 때의 고정 안내 (실제 함유·위반을 확정하는 표현으로 바꾸지 않음)
LISTED_SENTENCE = ("안전기준에 해당 물질명이 등재되어 있습니다. 이 성분이 제품에 실제로 포함되어 있는지, "
                   "얼마나 들어 있는지 원료 자료 또는 시험분석으로 확인해 주세요.")


def current_organized():
    """지금 성분표·품목·사용자 답으로 정리한 결과 (④·⑤·②가 같은 함수를 씀)"""
    return standards.organize(st.session_state.ingredients, st.session_state.selected_type,
                              st.session_state.typo_answers, st.session_state.link_excluded, use_ai=True)


# ----------------------------------------------------------------------
# 버튼 동작
# ----------------------------------------------------------------------
def answer(name, value):
    """'이 물질이 맞나요?' 답 저장 (value: 'yes' / 'no')"""
    answers = dict(st.session_state.typo_answers)
    answers[name] = value
    st.session_state.typo_answers = answers


def exclude(names):
    """'아니에요': 이 물질 줄의 입력 이름들을 기타로 뺌"""
    st.session_state.link_excluded = list(dict.fromkeys(list(st.session_state.link_excluded) + list(names)))


def restore(name):
    """기타로 뺀 성분 되돌리기 ('아니에요'·'아니오' 취소)"""
    st.session_state.link_excluded = [n for n in st.session_state.link_excluded if n != name]
    answers = dict(st.session_state.typo_answers)
    answers.pop(name, None)
    st.session_state.typo_answers = answers


# ----------------------------------------------------------------------
# 화면 조각
# ----------------------------------------------------------------------
def substance_rows(entries, kind, key_prefix):
    """함유금지·함량제한 칸의 물질 줄들 (오른쪽에 '아니에요' 버튼)"""
    tag_class = "s-ban" if kind == "함유금지" else "s-limit"
    for i, e in enumerate(entries):
        left, right = st.columns([6, 1], vertical_alignment="center")
        extra = ""
        if kind == "함유금지" and e["함량제한도"]:
            extra += '<div class="both">함량제한 기준도 함께 있어요.</div>'
        if e["메모"]:
            extra += f'<div class="sub">{escape(e["메모"])}</div>'
        left.markdown(
            f'<div class="srow"><span class="sname">{escape(e["물질"])}</span>'
            f'<span class="chip {tag_class}">{kind}</span>'
            f'<div class="sub">입력한 이름: {escape(", ".join(e["입력"]))}</div>{extra}</div>',
            unsafe_allow_html=True)
        right.button("아니에요", key=f"{key_prefix}_no_{i}", on_click=exclude, args=(e["입력"],),
                     help="이 성분이 아니라면 눌러 주세요. 기타로 옮겨져요.", use_container_width=True)


def draw_questions(questions):
    with ui.card("questions"):
        ui.card_header(f"이 물질이 맞나요? {len(questions)}개",
                       "표기가 비슷한 안전기준 물질이 있어요. 답하지 않아도 다음으로 갈 수 있고, "
                       "그 경우 상담에서 함께 확인해요.")
        for i, q in enumerate(questions):
            left, b1, b2 = st.columns([5, 1, 1], vertical_alignment="center")
            left.markdown(f'<div class="srow"><span class="sname">{escape(q["성분"])}</span>'
                          f'<div class="sub">→ \'{escape(q["후보"])}\'이(가) 맞나요?</div></div>',
                          unsafe_allow_html=True)
            b1.button("예", key=f"q_yes_{i}", on_click=answer, args=(q["성분"], "yes"), type="primary",
                      use_container_width=True)
            b2.button("아니오", key=f"q_no_{i}", on_click=answer, args=(q["성분"], "no"),
                      use_container_width=True)


def draw_others(organized):
    others = organized["기타"]
    if not others:
        return
    undoable = [n for n in others
                if n in st.session_state.link_excluded or st.session_state.typo_answers.get(n) == "no"]
    with st.expander(f"기타 성분 {len(others)}개"):
        st.caption("안전기준 물질과 연결되지 않은 성분이에요. 문제가 없다는 뜻은 아니에요.")
        ui.html(" ".join(f'<span class="rule">{escape(n)}</span>' for n in others))
        if undoable:
            st.caption("'아니에요'·'아니오'로 옮긴 성분은 되돌릴 수 있어요.")
            cols = st.columns(min(len(undoable), 4))
            for i, name in enumerate(undoable):
                cols[i % len(cols)].button(f"되돌리기: {name}", key=f"undo_{i}", on_click=restore, args=(name,))


# ----------------------------------------------------------------------
# 화면
# ----------------------------------------------------------------------
def render():
    breadcrumb("screening")
    ui.stepper("screening")
    if not require_item():
        return

    item = st.session_state.selected_type
    product_name = escape(st.session_state.product_info.get("제품명") or "제품명 미입력")

    # 과거 통계 배너(짙은 초록)와 구분되는 흰 바탕 배너
    ui.html(f"""
    <div class="banner mine">
      <div class="path">내가 입력한 서류 기준 · 품목: {item} · {product_name}</div>
      <div class="title">성분 확인 결과</div>
      <div class="desc">과거 위반사례 통계와는 별개의 정보예요. 제품의 적합 여부를 판정하지 않습니다.</div>
    </div>""")

    ingredients = st.session_state.ingredients
    if ingredients is None or ingredients.empty:
        ui.empty("입력한 성분이 없어요.")
        b1, b2 = st.columns(2)
        b1.button("성분 입력하기", type="primary", on_click=go_to, args=("ingredients",),
                  use_container_width=True)
        b2.button("성분 없이 상담으로", on_click=go_to, args=("testing",), use_container_width=True)
        return

    try:
        with st.spinner("성분명을 확인하고 있어요…"):
            organized = current_organized()
    except FileNotFoundError as error:
        ui.empty(f"안전기준 데이터 파일을 찾지 못해 확인할 수 없어요: {escape(str(error.filename))}")
        st.button("← 성분 입력", on_click=go_to, args=("ingredients",))
        return

    banned, limited = organized["함유금지"], organized["함량제한"]
    need, others = organized["확인필요"], organized["기타"]
    total = len(matching.ingredient_names(ingredients))

    ui.html(f'<div class="note-box">{LIMIT_NOTICE}</div>')
    if organized["ai"]["status"] == "failed":
        ui.html('<div class="note-box warn">일부 성분명은 AI 검토를 하지 못했어요. '
                '등록된 물질 이름으로 확인한 결과만 보여드려요.</div>')
    for text in organized["안내"]:
        ui.html(f'<div class="note-box warn">{escape(text)}</div>')

    ui.section(f"입력한 성분 {total}개 · {item}",
               f"함유금지 물질 {len(banned)} · 함량제한 물질 {len(limited)} · "
               f"확인이 필요한 성분 {len(need)} · 기타 {len(others)}")

    if organized["질문"]:
        draw_questions(organized["질문"])

    # 함유금지 · 함량제한
    with ui.card("listed"):
        if banned or limited:
            ui.html(f'<div class="card-desc">{LISTED_SENTENCE}</div>')
        else:
            ui.empty("안전기준 물질과 연결된 성분이 없어요. 문제가 없다는 뜻은 아니에요.")
        if banned:
            ui.html(f'<div class="grp ban"><div class="g-title">함유금지 물질 {len(banned)}개</div>'
                    '<div class="g-desc">안전기준에서 함유를 금지한 물질과 연결된 성분이에요.</div></div>')
            substance_rows(banned, "함유금지", "ban")
        if limited:
            ui.html(f'<div class="grp limit"><div class="g-title">함량제한 물질 {len(limited)}개</div>'
                    '<div class="g-desc">안전기준에서 함량을 제한한 물질과 연결된 성분이에요.</div></div>')
            substance_rows(limited, "함량제한", "lim")

    # 확인이 필요한 성분
    if need:
        with ui.card("need"):
            ui.html(f'<div class="grp b"><div class="g-title">확인이 필요한 성분 {len(need)}개</div>'
                    '<div class="g-desc">이름만으로는 확인하기 어려운 성분이에요. 시험분석 상담에서 함께 확인해요.</div></div>')
            rows = "".join(f'<tr><td class="name">{escape(c["성분"])}</td><td>{escape(c["이유"])}</td></tr>'
                           for c in need)
            ui.html(f'<table class="res">{rows}</table>')

    draw_others(organized)

    with st.expander("이 결과는 어떻게 만들었나요?"):
        for note in standards.method_notes(item, organized["ai"], st.session_state.scan_sent):
            st.markdown(f"- {note}")

    st.write("")
    b1, b2 = st.columns([1, 2])
    b1.button("← 성분 입력", on_click=go_to, args=("ingredients",), use_container_width=True)
    b2.button("다음: 시험분석 상담", type="primary", on_click=go_to, args=("testing",),
              use_container_width=True)
