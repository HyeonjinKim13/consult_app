"""doc_upload.py — 서류 올리기 공통 부품 (① 품목·제품 정보와 ③ 성분 입력이 함께 씀)

하는 일
1) 양식 내려받기 버튼 (확인신청서·성분명세서 한글 양식)
2) PDF 올리기 → 글자가 있는 PDF면 내 쪽에서 바로 읽기 (pdf_reader.py)
3) 스캔본(글자 없는 PDF)이면 '스캔본 패널'
   - 필요한 부분만 잘라 낸 그림을 먼저 보여 줌 (보낼 그림 그대로)
   - 사용자가 동의하고 [AI로 읽기]를 눌러야 그 그림만 AI로 보냄 (llm.read_scan)
   - 범위가 안 맞으면 '보낼 범위 직접 조정'에서 고칠 수 있음
4) 읽은 성분을 ③ 성분 표에 넣기 (비어 있으면 넣고, 이미 있으면 바꾸기/뒤에 추가 선택)

화면에 'GPT'·'OpenAI' 같은 이름은 쓰지 않고 'AI'라고만 씁니다.
읽기 결과와 잘라 낸 그림은 이 사용자의 화면 상태(session_state)에만 잠시 두고, 파일을 지우면 함께 지웁니다.
"""
from pathlib import Path

import pandas as pd
import streamlit as st

import llm
import pdf_reader

FORMS_DIR = Path(__file__).resolve().parent.parent / "assets" / "forms"
FORMS = [
    ("확인신청서 양식", "application_form.hwp", "안전확인대상생활화학제품_확인신청서_양식.hwp"),
    ("성분명세서 양식", "composition_form.hwp", "제품의_성분_및_배합비_양식.hwp"),
]
DOC_NAMES = {"application": "확인신청서", "composition": "성분명세서"}
SCAN_WRONG_DOC = {
    "application": pdf_reader.MESSAGES["comp_at_app"],
    "composition": pdf_reader.MESSAGES["app_at_comp"],
}


# ─────────────────────────── 1) 양식 내려받기 ───────────────────────────

def form_downloads(key):
    """양식 내려받기 버튼 2개 (key: 화면마다 다른 이름)"""
    cols = st.columns(len(FORMS))
    for col, (label, file_name, download_name) in zip(cols, FORMS):
        path = FORMS_DIR / file_name
        if path.exists():
            col.download_button(f"{label} 내려받기 (.hwp)", data=path.read_bytes(), file_name=download_name,
                                mime="application/x-hwp", key=f"{key}_{file_name}", use_container_width=True)


# ─────────────────────────── 2) 올리기 + 읽기 ───────────────────────────

def _forget(key):
    """파일을 지우면 읽은 결과·잘라 낸 그림도 함께 지움"""
    for suffix in ("__text", "__scan", "__pieces"):
        st.session_state.pop(f"{key}{suffix}", None)


def _read_text(uploaded, kind, key):
    """글자가 있는 PDF를 내 쪽에서 읽음 (같은 파일은 한 번만)"""
    saved = st.session_state.get(f"{key}__text")
    if saved and saved["file_id"] == uploaded.file_id:
        return saved["result"]
    data = uploaded.getvalue()
    result = pdf_reader.read_application(data) if kind == "application" else pdf_reader.read_composition(data)
    result["source"] = "text"
    st.session_state[f"{key}__text"] = {"file_id": uploaded.file_id, "result": result}
    return result


def document_box(kind, key, label):
    """PDF 한 개를 받아 읽습니다. 읽기에 성공하면 결과 사전을, 아니면 None 을 돌려줍니다.
    kind: 'application' / 'composition',  key: 업로드 칸 이름,  label: 업로드 칸 제목"""
    uploaded = st.file_uploader(label, type=["pdf"], key=key)
    if uploaded is None:
        _forget(key)
        return None

    result = _read_text(uploaded, kind, key)
    if result["ok"]:
        result["file_id"] = uploaded.file_id
        return result
    if result["reason"] != "no_text":          # 스캔본이 아닌 실패 (암호·다른 서류·표 없음 등)
        st.warning(result["message"])
        return None
    return _scan_panel(uploaded, kind, key)


# ─────────────────────────── 3) 스캔본 패널 ───────────────────────────

def _piece(data, kind, page, manual_range, key):
    """한 쪽의 잘라 낸 그림 (JPEG). 같은 조건이면 다시 만들지 않음"""
    cache = st.session_state.setdefault(f"{key}__pieces", {})
    cache_key = (page, manual_range)
    if cache_key not in cache:
        manual = {page: manual_range} if manual_range else None
        piece = pdf_reader.scan_pieces(data, kind, pages=[page], manual=manual)[0]
        cache[cache_key] = {"page": page, "jpeg": pdf_reader.to_jpeg(piece["image"]),
                            "range": piece["range"], "auto": piece["auto"]}
    return cache[cache_key]


def _scan_panel(uploaded, kind, key):
    doc = DOC_NAMES[kind]
    st.info("글자를 읽을 수 없는 스캔본이에요. 필요한 부분만 잘라 AI로 읽어 볼 수 있어요.")
    if not llm.scan_available():
        st.warning("지금은 스캔본을 읽을 수 없어요. 한글 양식을 PDF로 저장해 올리거나 직접 입력해 주세요.")
        return None

    data = uploaded.getvalue()
    state = st.session_state.get(f"{key}__scan")
    if not state or state["file_id"] != uploaded.file_id:
        state = {"file_id": uploaded.file_id, "result": None, "error": None}
        st.session_state[f"{key}__scan"] = state
        st.session_state.pop(f"{key}__pieces", None)

    # 이미 읽었으면 결과만 돌려줌
    if state["result"]:
        return state["result"]

    # 보낼 쪽 고르기
    total = pdf_reader.page_count(data)
    if kind == "application":
        pages = [0]
        if total > 1:
            st.caption("신청서는 1쪽(앞쪽)만 읽어요.")
    elif total > 1:
        options = list(range(min(total, 20)))
        pages = st.multiselect("보낼 쪽", options, default=options[:pdf_reader.SCAN_MAX_PAGES],
                               format_func=lambda p: f"{p + 1}쪽", key=f"{key}__pages",
                               max_selections=pdf_reader.SCAN_MAX_PAGES)
        pages = sorted(pages)
        if not pages:
            st.caption("보낼 쪽을 하나 이상 골라 주세요.")
            return None
    else:
        pages = [0]

    what = "품목·제품명·용도·제형 칸" if kind == "application" else "성분 표"
    preview = st.container()                     # 미리보기는 위에, 범위 조정은 아래에 보이게

    # 범위 직접 조정 (접힘). 슬라이더를 움직이면 그 쪽만 다시 자름
    pieces = []
    with st.expander("보낼 범위 직접 조정"):
        st.caption("위·아래 위치(쪽 높이의 %)를 옮기면 미리보기가 바뀌어요. 회사명·연락처·서명이 들어가지 않게 해 주세요.")
        for p in pages:
            auto = _piece(data, kind, p, None, key)
            chosen = st.slider(f"{p + 1}쪽 보낼 범위 (%)", 0.0, 100.0, value=tuple(auto["range"]), step=0.5,
                               key=f"{key}__range_{uploaded.file_id}_{p}")
            manual = None if tuple(chosen) == tuple(auto["range"]) else (float(chosen[0]), float(chosen[1]))
            pieces.append(_piece(data, kind, p, manual, key) if manual else auto)

    with preview:
        st.markdown(f"**AI로 보낼 그림** — {doc}의 {what} 부분만 잘랐어요.")
        for piece in pieces:
            st.image(piece["jpeg"], caption=f"{piece['page'] + 1}쪽 · 보낼 부분", use_container_width=True)
        if not all(piece["auto"] for piece in pieces):
            st.caption("표 선을 찾지 못해 양식 기준 위치로 잘랐어요. 그림이 맞지 않으면 아래에서 범위를 고쳐 주세요.")

    with st.expander("보낸 그림은 어떻게 처리되나요?"):
        st.markdown(
            "- 위 그림만 보내고, 파일 전체나 잘라 낸 바깥 부분은 보내지 않아요.\n"
            f"- AI는 {what}의 글자만 읽어 돌려줘요. 그림 속 회사명·연락처는 돌려받지 않도록 했어요.\n"
            "- 보낸 그림은 AI 학습에 쓰이지 않아요. 다만 AI 제공 회사가 악용 감시를 위해 최대 30일까지 보관할 수 있어요.\n"
            "- 이 앱은 그림과 파일을 저장하지 않아요."
        )
    agreed = st.checkbox("위 그림만 AI로 보내 글자를 읽는 데 동의해요.", key=f"{key}__agree_{uploaded.file_id}")
    if st.button("AI로 읽기", type="primary", disabled=not agreed, key=f"{key}__go"):
        with st.spinner("스캔본을 읽고 있어요… (보통 10~30초)"):
            state["result"], state["error"] = _run_scan(kind, pieces, uploaded.file_id)
        # 읽기에 실패해도 그림은 보냈을 수 있으므로 보낸 기록은 남김 (④ 안내 문구용)
        st.session_state.scan_sent.append({"서류": doc, "쪽": [p["page"] + 1 for p in pieces]})
        if state["result"]:
            st.session_state.pop(f"{key}__pieces", None)   # 읽은 뒤에는 잘라 낸 그림을 지움
            st.rerun()
    if state["error"]:
        st.warning(state["error"])
    return None


def _run_scan(kind, pieces, file_id):
    """AI로 읽고, 결과를 텍스트 PDF 결과와 같은 모양으로 바꿉니다. → (결과, 안내 문구)"""
    try:
        answer = llm.read_scan([piece["jpeg"] for piece in pieces], kind)
    except llm.LLMError:
        return None, "AI로 읽지 못했어요. 잠시 뒤 다시 해 보거나 직접 입력해 주세요."
    if answer["document_type"] not in (kind, "other"):
        return None, SCAN_WRONG_DOC[kind]
    base = {"ok": True, "reason": "", "message": "", "source": "scan", "file_id": file_id,
            "pages": len(pieces)}
    if kind == "application":
        fields = answer["fields"]
        if not (fields.get("품목") or fields.get("제품명")):
            return None, pdf_reader.MESSAGES["app_not_found"]
        return {**base, "fields": fields, "unclear": answer["unclear"]}, None
    if not answer["rows"]:
        return None, "그림에서 성분 표를 읽지 못했어요. 범위를 고쳐 다시 해 보거나 직접 입력해 주세요."
    return {**base, "rows": answer["rows"]}, None


# ─────────────────────────── 4) 결과 보여 주기 ───────────────────────────

def application_preview(result, categories):
    """신청서에서 읽은 4칸 표 + 품목 찾기 결과 → (대분류, 품목)"""
    fields = result["fields"]
    unclear = set(result.get("unclear", []))
    shown = pd.DataFrame({
        "항목": list(fields.keys()),
        "신청서에서 읽은 내용": [v or "(빈칸)" for v in fields.values()],
        "확인": ["흐릿해서 확인 필요" if k in unclear else "" for k in fields],
    })
    if not unclear:
        shown = shown.drop(columns=["확인"])
    st.dataframe(shown, hide_index=True, use_container_width=True)
    if result.get("source") == "scan":
        st.caption("스캔본에서 AI로 읽은 내용이에요. 서류와 다른 곳이 있으면 아래 칸에서 고쳐 주세요.")
    return pdf_reader.match_item(fields.get("품목", ""), categories)


def composition_preview(result):
    """성분명세서에서 읽은 성분 표 미리보기"""
    rows = result["rows"]
    pages = f" ({result['pages']}쪽)" if result.get("pages", 1) > 1 else ""
    st.write(f"**성분 {len(rows)}개**를 읽었어요{pages}.")
    unclear = [r["성분명"] for r in rows if r.get("흐림")]
    table = pd.DataFrame([[r["성분명"], r["배합비"], r["단위"]] for r in rows], columns=["성분명", "배합비", "단위"])
    if unclear:
        table["확인"] = ["흐릿해서 확인 필요" if r.get("흐림") else "" for r in rows]
    st.dataframe(table, hide_index=True, use_container_width=True, height=min(38 + 35 * len(rows), 330))
    if result.get("source") == "scan":
        st.caption("스캔본에서 AI로 읽은 내용이에요. 틀릴 수 있으니 서류와 꼭 대조해 주세요.")


def composition_place(result, origin):
    """읽은 성분을 ③ 성분 표에 넣는 버튼들. origin: 어느 화면에서 올렸는지 ('①' / '③')"""
    from screens import review      # review 가 이 파일을 불러오므로, 여기서는 쓸 때 불러옴

    file_id = result["file_id"]
    if st.session_state.composition_loaded == file_id:
        where = "③ 성분 입력 화면의 " if origin == "①" else "아래 "
        st.success(f"성분 표에 넣었어요. {where}표에서 서류와 다르게 읽힌 곳이 없는지 확인해 주세요.")
        return
    before = review.current_rows()
    if before is None or len(before) == 0:
        if origin == "①":                              # ①에서는 표가 비어 있으면 바로 넣음
            review.load_from_pdf(result["rows"], file_id, "replace", origin)
            st.success("성분 표에 넣었어요. ③ 성분 입력 화면에서 확인하고 고칠 수 있어요.")
        else:
            st.button("성분 표에 넣기", type="primary", on_click=review.load_from_pdf,
                      args=(result["rows"], file_id, "replace", origin), key=f"place_{origin}")
        return
    st.caption(f"성분 표에 이미 성분 {len(before)}개가 있어요.")
    c1, c2, _ = st.columns([1, 1, 1])
    c1.button("표를 이 내용으로 바꾸기", type="primary", on_click=review.load_from_pdf,
              args=(result["rows"], file_id, "replace", origin), use_container_width=True, key=f"replace_{origin}")
    c2.button("표 뒤에 추가하기", on_click=review.load_from_pdf,
              args=(result["rows"], file_id, "append", origin), use_container_width=True, key=f"append_{origin}")

