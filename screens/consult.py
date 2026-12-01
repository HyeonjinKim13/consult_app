"""consult.py — ⑤ 상담

시험분석·적합확인 상담(testing)과 표시기준 컨설팅(label)은 모양이 같아서
한 파일에서 kind 값만 바꿔 함께 그립니다. 위쪽 버튼으로 두 상담을 바꿀 수 있습니다.

화면 배치
- 위 왼쪽: 준비 단계·상담 항목·묻고 싶은 점 + 연락처(회사명·이름·회신 연락처, 모두 선택)
- 위 오른쪽: '상담 요청 보내기'
  · [Outlook으로 상담 메일 만들기] → 메일 파일(.eml)을 내려받아 열면 Outlook 새 메일이 열림 (mail_draft.py)
  · 메일 내용 복사하기 (안 될 때) — 복사 버튼 + Outlook 웹에서 받는 사람·제목만 채운 새 메일 열기
- 아래 전체 너비: '메일에 함께 들어가는 내용' (자동으로 채워지는 내용, 메일 본문과 같은 표 모양)
- 연락처를 비우면 '이 메일 주소로 회신 부탁드립니다'가 들어갑니다.
- 올린 PDF는 메일에 자동으로 첨부하지 않습니다. 앱은 메일을 보내거나 저장하지 않습니다.
"""
from html import escape

import streamlit as st

import analysis
import mail_draft
import standards
import ui
from common import breadcrumb, go_to, require_item, selected_item_text

# 상담 종류별로 다른 부분만 모아 둔 표
CONSULT_TYPES = {
    "testing": {
        "title": "시험분석·적합확인 상담",
        "desc": "제품에 적용되는 시험항목과 적합확인 준비사항을 정리해 보세요.",
        "topics": ["품목·제형별 시험항목", "특정 물질의 분석 가능 여부", "적합확인 준비 서류"],
        "count_col": "violation_V1",           # 함께 보여줄 위반유형
        "count_label": "같은 품목의 안전기준 위반 기록",
    },
    "label": {
        "title": "표시기준 컨설팅",
        "desc": "검토받고 싶은 라벨과 포장 표시사항을 선택해 주세요.",
        "topics": ["제품 라벨 표시사항", "용기·포장 표시사항", "표시 문구 검토"],
        "count_col": "violation_V3",
        "count_label": "같은 품목의 표시기준 위반 기록",
    },
}

STAGES = ["기획·배합 검토 중", "출시 준비 중", "유통 중", "갱신 준비 중"]
CONTACT_FIELDS = [("회사명", "contact_company", ""), ("이름", "contact_name", ""),
                  ("회신 연락처", "contact_reply", "전화번호 또는 이메일")]


def keep(key, default=None):
    """다른 화면에 다녀와도 입력값이 남도록, 지난 값을 위젯에 되돌려 넣음"""
    saved = st.session_state.consult_inputs
    if key not in st.session_state and key in saved:
        st.session_state[key] = saved[key]
    elif key not in st.session_state and default is not None:
        st.session_state[key] = default


def remember(key):
    st.session_state.consult_inputs[key] = st.session_state.get(key)


def ingredient_source_note():
    """성분을 어떻게 입력했는지 한 줄 (스캔본을 AI로 읽었으면 대조 안내)"""
    source = st.session_state.ingredient_source or "직접 입력"
    if source == "성분명세서" and any(s["서류"] == "성분명세서" for s in st.session_state.scan_sent):
        return "성분명세서 스캔본을 AI로 읽은 내용 포함 — 서류와 대조가 필요해요"
    return {"성분명세서": "성분명세서 PDF에서 불러옴", "예시": "시험용 예시(가상 데이터)",
            "시험 세트": "시험용 표기 변형 세트(가상 데이터)"}.get(source, "직접 입력")


def build_sections(kind, cfg, stage, topics, memo, contact):
    """미리보기와 메일 본문이 함께 쓰는 내용 → (구역 목록, 끝 안내 문구 목록)"""
    info = st.session_state.product_info
    product = [("품목", selected_item_text())]
    product += [(k, info[k]) for k in ("제품명", "용도", "제형") if info.get(k)]

    request = [("상담 종류", cfg["title"]), ("준비 단계", stage),
               ("상담 항목", ", ".join(topics) if topics else "—")]
    if memo.strip():
        request.append(("묻고 싶은 점", memo.strip()))

    sections = [("제품 정보", product), ("상담 내용", request), ("연락처", mail_draft.contact_rows(contact))]
    notes = []

    ingredients = st.session_state.ingredients
    n_ing = 0 if ingredients is None else len(ingredients)
    if n_ing:
        try:
            org = standards.organize(ingredients, st.session_state.selected_type,
                                     st.session_state.typo_answers, st.session_state.link_excluded,
                                     use_ai=True)   # ④와 같은 결과 (이미 검토한 이름은 다시 보내지 않음)
        except FileNotFoundError:
            org = None
        result = [("입력한 성분", f"{n_ing}개 ({ingredient_source_note()})")]
        if org:
            banned = [e["물질"] + (" (함량제한 기준도 있음)" if e["함량제한도"] else "") for e in org["함유금지"]]
            result += [("함유금지 물질", ", ".join(banned) or "없음"),
                       ("함량제한 물질", ", ".join(e["물질"] for e in org["함량제한"]) or "없음"),
                       ("확인이 필요한 성분", "\n".join(f"{c['성분']} — {c['이유']}" for c in org["확인필요"]) or "없음"),
                       ("기타 성분", f"{len(org['기타'])}개")]
            notes.append("함유금지·함량제한 물질은 시험분석 대상이에요. 실제 포함 여부와 함량은 시험분석으로 확인할 수 있어요.")
        sections.append(("성분 확인 결과 (입력한 서류 기준)", result))
    else:
        sections.append(("성분 확인 결과", [("입력한 성분", "없음")]))

    records = analysis.filter_item(st.session_state.selected_type)
    n = analysis.count_yes(records, cfg["count_col"])
    notes.append(f"참고 · {cfg['count_label']} {n:,}건 (과거 공개 기록)")
    notes.append(mail_draft.DISCLAIMER)
    return sections, notes


def draw_auto_contents(sections, notes):
    """메일에 함께 들어가는 내용 (아래 전체 너비). 메일 본문과 같은 표 모양"""
    ui.card_header("메일에 함께 들어가는 내용",
                   "앞 단계에서 입력한 정보로 자동으로 채워져요. 위 버튼으로 만든 메일에 이 내용이 그대로 들어가요.")
    by_title = dict(sections)
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        ui.kv_table("제품 정보", by_title["제품 정보"])
        ui.kv_table("연락처", by_title["연락처"])
    with c2:
        ui.kv_table("상담 내용", by_title["상담 내용"])
    for title, rows in sections:
        if title.startswith("성분 확인 결과"):
            ui.kv_table(title, rows)
    for note in notes:
        ui.html(f'<div class="kv-note">※ {escape(note)}</div>')


def draw_send(kind, cfg, sections, notes):
    """상담 요청 보내기 카드 (위 오른쪽)"""
    to = mail_draft.consult_email()
    info = st.session_state.product_info
    subject = mail_draft.subject(st.session_state.selected_type, info.get("제품명", ""), cfg["title"])
    html = mail_draft.html_body(sections, notes)
    text = mail_draft.text_body(sections, notes)

    ui.card_header("상담 요청 보내기", "아래 내용으로 Outlook 새 메일을 만들어 드려요. 확인하고 보내기만 누르면 돼요.")
    st.write(f"받는 사람: **{to}**" if to else "받는 사람: (설정되지 않음 — 메일에서 직접 입력해 주세요)")
    st.write(f"제목: {subject}")

    st.download_button("Outlook으로 상담 메일 만들기", data=mail_draft.eml_bytes(to, subject, html, text),
                       file_name=mail_draft.file_name(st.session_state.selected_type),
                       mime="message/rfc822", type="primary", use_container_width=True, key=f"{kind}_eml")
    st.caption("내려받은 파일을 열면 Outlook 새 메일이 열려요. 필요한 서류(신청서·성분명세서 등)는 "
               "메일에 직접 첨부한 뒤 [보내기]를 눌러 주세요.")
    with st.expander("메일 내용 복사하기 (위 방법이 안 될 때)"):
        st.caption("받는 사람")
        st.code(to or "(설정되지 않음)", language=None)
        st.caption("제목")
        st.code(subject, language=None)
        st.caption("본문")
        st.code(text, language=None)
        st.link_button("Outlook 웹에서 빈 새 메일 열기 (받는 사람·제목만)", mail_draft.web_url(to, subject),
                       use_container_width=True)
        st.caption("웹 메일에는 본문이 채워지지 않아요. 위 본문을 복사해 붙여 넣어 주세요.")
    st.caption("이 앱은 메일을 대신 보내거나 저장하지 않아요. 메일은 사용하시는 Outlook에서 직접 보내요.")


def render(kind):
    cfg = CONSULT_TYPES[kind]
    breadcrumb(kind)
    ui.stepper(kind)
    if not require_item():
        return

    # 두 상담 사이 전환 버튼 (지금 보는 상담은 강조)
    s1, s2, _ = st.columns([1, 1, 2])
    s1.button("시험분석·적합확인 상담", on_click=go_to, args=("testing",), use_container_width=True,
              type="primary" if kind == "testing" else "secondary")
    s2.button("표시기준 컨설팅", on_click=go_to, args=("label",), use_container_width=True,
              type="primary" if kind == "label" else "secondary")

    st.header(cfg["title"])
    st.write(cfg["desc"])

    left, right = st.columns([3, 2], gap="medium")

    with left:
        with ui.card(f"consult_form_{kind}"):
            for key, default in [(f"{kind}_stage", STAGES[0]), (f"{kind}_topics", []), (f"{kind}_memo", "")]:
                keep(key, default)
            stage = st.radio("제품 준비 단계", STAGES, horizontal=True, key=f"{kind}_stage",
                             on_change=remember, args=(f"{kind}_stage",))
            topics = st.multiselect("상담 항목", cfg["topics"], key=f"{kind}_topics",
                                    placeholder="상담 항목을 골라 주세요",
                                    on_change=remember, args=(f"{kind}_topics",))
            memo = st.text_area("담당자에게 묻고 싶은 점 (선택)", key=f"{kind}_memo",
                                on_change=remember, args=(f"{kind}_memo",))

        with ui.card(f"consult_contact_{kind}"):
            ui.card_header("연락처 (선택)", "비워 두시면 보내신 이메일 주소로 답변드려요.")
            contact = {}
            cols = st.columns(3)
            for col, (label, key, placeholder) in zip(cols, CONTACT_FIELDS):
                keep(key, "")       # 두 상담(시험분석·표시기준)이 같은 연락처를 씀
                contact[label] = col.text_input(label, key=key, placeholder=placeholder,
                                                on_change=remember, args=(key,))

    sections, notes = build_sections(kind, cfg, stage, topics, memo, contact)
    with right:
        with ui.card(f"consult_send_{kind}"):
            draw_send(kind, cfg, sections, notes)

    with ui.card(f"consult_auto_{kind}"):
        draw_auto_contents(sections, notes)

    st.write("")
    st.button("← 성분 기준 스크리닝", on_click=go_to, args=("screening",))
