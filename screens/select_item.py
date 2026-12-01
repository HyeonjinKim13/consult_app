"""select_item.py — ① 품목·제품 정보

품목(대분류 → 중분류)을 고르고 제품명·용도·제형을 적는 상담 첫 단계입니다.

- 서류 올리기 (선택): 확인신청서와 성분명세서 PDF를 한 번에 올릴 수 있어요. (screens/doc_upload.py)
  · 확인신청서 → 품목·제품명·용도·제형 4칸을 읽어 '이 내용으로 채우기'로 아래 칸을 채움
  · 성분명세서 → 성분을 읽어 ③ 성분 표에 넣음 (② 위반사례 차트에서 '내 성분'이 바로 강조됨)
  · 스캔본은 동의한 경우에만 필요한 부분을 그림으로 AI에 보내 읽음
- 서류가 없으면 지금처럼 직접 고르고 적으면 됩니다. 제품명·용도·제형은 선택 입력입니다.
- ③ 성분 입력에서도 성분명세서를 더 올리거나 바꿀 수 있습니다.
"""
import streamlit as st

import analysis
import ui
from common import breadcrumb, go_to
from screens import doc_upload


def save_and_next(group, item, name, use, form):
    """선택한 품목과 제품 정보를 저장하고 ② 과거 위반사례로 이동"""
    st.session_state.selected_group = group
    st.session_state.selected_type = item
    st.session_state.product_info = {"제품명": name, "용도": use, "제형": form}
    go_to("report")


def fill_from_application(fields, group, item, file_id):
    """'이 내용으로 채우기' 버튼: 신청서에서 읽은 값으로 품목·제품 정보를 채움"""
    if item:                                   # 품목 목록에서 찾은 경우에만 품목을 바꿈
        st.session_state.selected_group = group
        st.session_state.selected_type = item
    st.session_state.product_info = {k: fields.get(k, "") for k in ("제품명", "용도", "제형")}
    st.session_state.application_filled = file_id
    st.session_state.loaded_docs["확인신청서"] = f"품목 {item or fields.get('품목') or '(빈칸)'}"


def draw_application(categories):
    """확인신청서 칸"""
    result = doc_upload.document_box("application", "application_upload", "확인신청서 PDF (선택)")
    if result is None:
        return
    group, item = doc_upload.application_preview(result, categories)
    fields = result["fields"]
    if not item:
        st.warning(f"신청서의 품목 '{fields.get('품목') or '(빈칸)'}'을(를) 품목 목록에서 찾지 못했어요. "
                   "품목은 아래에서 직접 골라 주세요.")
    elif st.session_state.selected_type and st.session_state.selected_type != item:
        st.info(f"지금 고른 품목({st.session_state.selected_type})과 달라요. 채우면 신청서의 품목({item})으로 바뀌어요.")

    if st.session_state.application_filled == result["file_id"]:
        st.success("신청서 내용으로 채웠어요. 아래에서 확인하고 고칠 수 있어요.")
    else:
        st.button("이 내용으로 채우기", type="primary", on_click=fill_from_application,
                  args=(fields, group, item, result["file_id"]))


def draw_composition():
    """성분명세서 칸 — 읽은 성분은 ③ 성분 표로 감"""
    result = doc_upload.document_box("composition", "composition_upload_1", "성분명세서 PDF (선택)")
    if result is None:
        return
    doc_upload.composition_preview(result)
    doc_upload.composition_place(result, origin="①")
    st.session_state.loaded_docs["성분명세서"] = f"성분 {len(result['rows'])}개"


def draw_documents(categories):
    """서류 올리기 (선택) 카드"""
    with ui.card("documents"):
        ui.card_header("서류 올리기 (선택)",
                       "확인신청서와 성분명세서 PDF를 올리면 품목과 성분을 자동으로 채워요. 없으면 건너뛰고 직접 고르면 돼요.")
        doc_upload.form_downloads("forms_product")
        st.caption("양식을 작성한 뒤 한글에서 'PDF로 저장'하거나, 종이에 작성해 스캔한 PDF로 올려 주세요.")

        left, right = st.columns(2, gap="medium")
        with left:
            draw_application(categories)
        with right:
            draw_composition()

        st.caption("신청서에서는 품목·제품명·용도·제형만, 성분명세서에서는 성분명·배합비만 가져와요. "
                   "회사명·대표자·연락처는 가져오지 않아요. 글자가 있는 PDF는 이 앱 안에서 읽고, "
                   "스캔본은 동의하신 경우에만 필요한 부분을 그림으로 AI에 보내 읽어요.")
        # 다른 화면에 다녀오면 업로드 칸은 비지만, 불러온 내용은 남아 있음을 알려 줌
        if st.session_state.loaded_docs and st.session_state.get("application_upload") is None \
                and st.session_state.get("composition_upload_1") is None:
            done = " · ".join(f"{doc}({summary})" for doc, summary in st.session_state.loaded_docs.items())
            st.caption(f"앞서 불러온 서류: {done}. 다시 올리지 않아도 돼요.")


def render():
    breadcrumb("product")
    ui.stepper("product")
    st.header("품목과 제품 정보를 확인해 주세요")
    st.write("서류를 올려 자동으로 채우거나, 제품의 용도에 맞는 대분류와 중분류를 직접 고르세요.")

    categories = analysis.get_item_categories()   # 위반 데이터에서 만든 품목 목록
    main, side = st.columns([2, 1], gap="medium")

    with main:
        draw_documents(categories)

        info = st.session_state.product_info
        with ui.card("product"):
            groups = list(categories.keys())
            # 이전에 고른 값(또는 신청서에서 채운 값)이 있으면 그 값을 기본으로 보여줌
            prev_group = st.session_state.selected_group
            c1, c2 = st.columns(2)
            group = c1.selectbox("대분류", groups,
                                 index=groups.index(prev_group) if prev_group in groups else 0)
            items = categories[group]
            prev_item = st.session_state.selected_type
            item = c2.selectbox("중분류 (품목)", items,
                                index=items.index(prev_item) if prev_item in items else 0)

            c3, c4, c5 = st.columns(3)
            name = c3.text_input("제품명 (선택)", value=info.get("제품명", ""))
            use = c4.text_input("용도 (선택)", value=info.get("용도", ""))
            form = c5.text_input("제형 (선택)", value=info.get("제형", ""),
                                 placeholder="예: 비분사형(액체형)")

        b1, b2 = st.columns(2)
        b1.button("처음으로", on_click=go_to, args=("home",))
        b2.button("다음: 과거 위반사례 보기", type="primary", use_container_width=True,
                  on_click=save_and_next, args=(group, item, name, use, form))

    with side:
        with ui.card("product_side"):
            ui.html(f'<div class="crumb">선택한 품목</div>'
                    f'<div class="card-title">{group}  ›  {item}</div>')
            n = analysis.count_item(item)
            ui.html(f'<div class="stat" style="border:none;padding:8px 0 0">'
                    f'<div class="label">과거 위반 기록</div>'
                    f'<div class="value">{n:,}<small>건</small></div>'
                    f'<div class="note">여러 품목에 걸친 기록 포함</div></div>')
