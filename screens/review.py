"""review.py — ③ 성분 입력

성분명세서의 성분명을 입력·확인하는 화면입니다. (기준 대조는 ④ 성분 기준 스크리닝에서)

입력 방법 두 가지 (화면 위쪽에서 고름)
- 직접 입력: 표에 직접 입력하거나 '예시 성분 넣기'로 가상 성분을 채움
- 성분명세서 PDF에서 불러오기: PDF 표에서 성분명·배합비·단위를 읽어 미리 보여 주고,
  '성분 표에 넣기'를 누르면 아래 표에 들어감 (screens/doc_upload.py 공통 부품)
  · 글자가 있는 PDF는 앱 안에서 읽고, 서명란(상호·대표자)은 버림
  · 스캔본은 동의한 경우에만 성분 표 부분을 그림으로 AI에 보내 읽음
  · ①에서 이미 올렸어도 여기서 더 올려 '뒤에 추가'하거나 바꿀 수 있음
- 어느 방법이든 아래 성분 표에서 고치거나 행을 추가할 수 있음
- 배합비는 서류에 적힌 값을 글자 그대로 참고로만 기록합니다. (판단이나 경고에 쓰지 않음)

입력 유지 방법
- 표를 고칠 때마다 임시본(ingredients_draft)에 저장
- 다른 화면에 갔다가 돌아오면 임시본을 저장본(ingredients)으로 옮겨 다시 보여줌
"""
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import llm
import ui
from common import breadcrumb, go_to, require_item
from screens import doc_upload

# 성분표의 열 구성
COL_NAME = "원문 성분명"
COL_AMOUNT = "서류 기재 배합비(참고)"
COL_UNIT = "단위"
INGREDIENT_COLUMNS = [COL_NAME, COL_AMOUNT, COL_UNIT]
UNIT_OPTIONS = ["%", "w/w%", "ppm", "mg/kg", "기타"]

# 입력 방법
MODE_DIRECT = "직접 입력"
MODE_PDF = "성분명세서 PDF에서 불러오기"
MODE_KEY = "ingredient_input_mode"
UPLOAD_KEY = "composition_upload"

# 시험용 예시 (시안의 '포레스트 프레시' 방향제를 본뜬 가상 성분. 실제 접수서류 아님)
DEMO_INGREDIENTS = [
    ["Ethanol", "50", "%"],
    ["정제수", "39", "%"],
    ["Dipropylene glycol", "5", "%"],
    ["Geraniol", "1", "%"],
    ["Limonene", "1.5", "%"],
    ["Linalool", "1.5", "%"],
    ["Polysorbate 20", "0.99", "%"],
    ["Methylisothiazolinone (MIT)", "0.01", "%"],
    ["혼합향료 (Fragrance)", "1", "%"],
]

EDITOR_KEY = "ingredient_editor"

# 표기 변형 시험 세트 (오타·영문·약어·물질군·혼합물이 섞인 가상 성분명. tools/check_matching.py 와 같은 파일)
TEST_SET_PATH = Path(__file__).resolve().parent.parent / "data" / "test_ingredients.csv"


def empty_ingredients():
    """빈 성분표 (행 3개)"""
    return pd.DataFrame([["", "", "%"] for _ in range(3)], columns=INGREDIENT_COLUMNS)


def amount_text(value):
    """배합비를 글자로 바꿉니다. '3~5', '잔량' 같은 값도 그대로 두기 위해 숫자 칸이 아닌 글자 칸을 씁니다."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    if isinstance(value, (int, float, np.number)):
        return np.format_float_positional(float(value), trim="-")   # 0.0015 → '0.0015' (1.5e-03 아님)
    return str(value).strip()


def tidy(table):
    """예전 형식의 표가 남아 있어도 지금 열 구성으로 맞춥니다."""
    if table is None:
        return None
    table = table.rename(columns={"기재 배합비": COL_AMOUNT})
    for col in INGREDIENT_COLUMNS:
        if col not in table.columns:
            table[col] = ""
    table = table[INGREDIENT_COLUMNS].copy()
    table[COL_AMOUNT] = table[COL_AMOUNT].map(amount_text).astype(object)
    return table


def filled_rows(table):
    """원문 성분명이 비어 있는 행은 빼고 돌려줍니다."""
    names = table[COL_NAME].fillna("").astype(str).str.strip()
    return table[names != ""].reset_index(drop=True)


def set_table(table, source, reset_answers=True):
    """성분 표를 통째로 바꿉니다. (예시·시험 세트·PDF 불러오기·비우기가 함께 씀)"""
    st.session_state.ingredients = table
    st.session_state.ingredients_draft = table
    st.session_state.ingredient_source = source
    if reset_answers:                              # 성분이 바뀌면 ④에서 고른 답도 처음부터
        st.session_state.link_excluded = []
        st.session_state.typo_answers = {}
    st.session_state.pop(EDITOR_KEY, None)         # 표 편집 기록을 지워야 새 값이 보임


def fill_demo():
    """예시 성분 넣기 버튼: 가상 방향제 값으로 채움"""
    set_table(pd.DataFrame(DEMO_INGREDIENTS, columns=INGREDIENT_COLUMNS), "예시")


def fill_test_set():
    """표기 변형 시험 세트 넣기 버튼: 방향제용 시험 성분명만 채움 (배합비 없음)"""
    tests = pd.read_csv(TEST_SET_PATH, encoding="utf-8-sig")
    names = tests.loc[tests["품목"] == "방향제", "원문 성분명"].drop_duplicates()
    table = pd.DataFrame({COL_NAME: names, COL_AMOUNT: "", COL_UNIT: "%"}).reset_index(drop=True)
    set_table(table, "시험 세트")


def clear_table():
    """표 비우기 버튼"""
    set_table(None, None)
    st.session_state.composition_loaded = None
    st.session_state.unclear_names = []


def current_rows():
    """지금 표에 들어 있는 성분 행 (편집 중인 임시본 기준)"""
    table = st.session_state.ingredients_draft
    if table is None:
        table = st.session_state.ingredients
    table = tidy(table)
    return filled_rows(table) if table is not None else None


def load_from_pdf(rows, file_id, how, origin="③"):
    """'성분 표에 넣기' 버튼: PDF에서 읽은 성분을 표에 넣음
    how = 'replace'(바꾸기) / 'append'(뒤에 추가),  origin = 올린 화면 ('①' / '③')"""
    new = pd.DataFrame([[r["성분명"], r["배합비"], r["단위"] if r["단위"] in UNIT_OPTIONS else "기타"]
                        for r in rows], columns=INGREDIENT_COLUMNS)
    unclear = [r["성분명"] for r in rows if r.get("흐림")]       # 스캔본에서 흐릿했던 줄
    if how == "append":
        before = current_rows()
        new = pd.concat([before, new], ignore_index=True) if before is not None else new
        set_table(new, "성분명세서", reset_answers=False)
        st.session_state.unclear_names = st.session_state.unclear_names + unclear
    else:
        set_table(new, "성분명세서")
        st.session_state.unclear_names = unclear
    st.session_state.composition_loaded = file_id
    st.session_state.composition_origin = origin


def save_and_go(page):
    """임시본을 저장본으로 확정하고 이동 (빈 행 제외)"""
    draft = st.session_state.ingredients_draft
    if draft is not None:
        rows = filled_rows(tidy(draft))
        st.session_state.ingredients = rows if len(rows) else None
        if len(rows) and not st.session_state.ingredient_source:
            st.session_state.ingredient_source = "직접 입력"
    st.session_state.pop(EDITOR_KEY, None)
    go_to(page)


def draw_pdf_upload():
    """성분명세서 PDF에서 불러오기 카드 (①에서 이미 올렸어도 여기서 더 올리거나 바꿀 수 있음)"""
    with ui.card("composition"):
        ui.card_header("성분명세서 PDF 올리기",
                       "성분명세서 표에서 성분명과 배합비를 읽어 미리 보여 드려요. 확인한 뒤 성분 표에 넣으세요. "
                       "성분명세서가 여러 파일이면 하나씩 올려 '표 뒤에 추가하기'로 이어 붙일 수 있어요.")
        doc_upload.form_downloads("forms_ingredients")
        result = doc_upload.document_box("composition", UPLOAD_KEY, "성분명세서 PDF")
        st.caption("글자가 있는 PDF는 이 앱 안에서 읽고, 파일을 저장하거나 AI로 보내지 않아요. "
                   "스캔본은 동의하신 경우에만 성분 표 부분을 그림으로 AI에 보내 읽어요.")
        if result is None:
            return
        doc_upload.composition_preview(result)
        doc_upload.composition_place(result, origin="③")


def draw_table(mode):
    """성분 표 (두 입력 방법이 함께 씀)"""
    with ui.card("ingredients"):
        if mode == MODE_DIRECT:
            st.caption("행을 추가·삭제할 수 있어요. 원문 성분명만 있어도 다음 단계로 갈 수 있어요.")
            t1, t2, t3, _ = st.columns([1, 1, 1, 1])
            t1.button("예시 성분 넣기", on_click=fill_demo, use_container_width=True,
                      help="시안의 방향제 시연값(가상 데이터)으로 채웁니다.")
            t2.button("표기 변형 시험 세트", on_click=fill_test_set, use_container_width=True,
                      help="오타·영문·약어·물질군·혼합물이 섞인 가상 성분명으로 채웁니다.")
            t3.button("표 비우기", on_click=clear_table, use_container_width=True)
        else:
            ui.card_header("성분 표", "불러온 성분이 여기에 들어가요. 고치거나 행을 추가·삭제할 수 있어요.")

        start_table = tidy(st.session_state.ingredients)
        if start_table is None:
            start_table = empty_ingredients()
        edited = st.data_editor(
            start_table,
            num_rows="dynamic",          # 행 추가·삭제 허용
            use_container_width=True,
            key=EDITOR_KEY,
            column_config={
                COL_NAME: st.column_config.TextColumn(width="large"),
                COL_AMOUNT: st.column_config.TextColumn(help="서류에 적힌 그대로 (예: 0.5, 3~5, 잔량)"),
                COL_UNIT: st.column_config.SelectboxColumn(options=UNIT_OPTIONS),
            },
        )
        # 고칠 때마다 임시본에 저장 → 사이드바로 다른 화면에 가도 입력이 남음
        st.session_state.ingredients_draft = edited

        source = st.session_state.ingredient_source
        if source in ("예시", "시험 세트"):
            st.caption(f"지금 표는 시험용 {source}(가상 데이터)예요.")
        elif source == "성분명세서":
            where = "①에서 올린 " if st.session_state.composition_origin == "①" else ""
            st.caption(f"지금 표는 {where}성분명세서 PDF에서 불러온 내용이에요. 서류와 다르게 읽힌 곳이 있으면 고쳐 주세요.")
            unclear = [n for n in st.session_state.unclear_names if n in set(filled_rows(edited)[COL_NAME])]
            if unclear:
                st.warning("스캔본에서 흐릿해 확인이 필요한 성분: " + ", ".join(unclear))


def render():
    breadcrumb("ingredients")
    ui.stepper("ingredients")
    if not require_item():
        return

    st.header("우리 제품의 성분을 입력해 주세요")
    st.write(f"품목: **{st.session_state.selected_type}** · 성분명세서 PDF를 올리거나, 적힌 성분명을 그대로 입력하면 돼요.")

    # 다른 화면에서 막 들어왔으면 임시본을 저장본으로 옮기고 표를 새로 그림 (입력 유지)
    if st.session_state.just_entered and st.session_state.ingredients_draft is not None:
        st.session_state.ingredients = st.session_state.ingredients_draft
        st.session_state.pop(EDITOR_KEY, None)

    mode = st.radio("입력 방법", [MODE_DIRECT, MODE_PDF], horizontal=True, key=MODE_KEY)
    if mode == MODE_PDF:
        draw_pdf_upload()
    draw_table(mode)

    st.write("")
    b1, b2 = st.columns([1, 2])
    b1.button("← 과거 위반사례", on_click=save_and_go, args=("report",), use_container_width=True)
    b2.button("다음: 성분 기준 스크리닝", type="primary", on_click=save_and_go, args=("screening",),
              use_container_width=True)
    if llm.available():   # AI 검토를 쓸 때만 안내 (어떤 AI인지는 밝히지 않음)
        st.caption("확인이 애매한 성분명은 AI로 한 번 더 검토해요. 이때 표에서 성분명만 추출해 보내고, "
                   "배합비·제품명·회사명·서류 파일은 보내지 않아요. "
                   "(스캔본을 AI로 읽을 때만, 동의하신 부분을 그림으로 보내요.)")
