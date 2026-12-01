"""
analysis.py — 위반 데이터(violations.csv)를 읽고 숫자를 세는 함수 모음

화면을 그리는 코드는 없습니다. 계산만 합니다.
화면 파일(screens/*.py)이 여기 함수를 불러서 결과를 그래프로 보여줍니다.

데이터: data/violations.csv
  - 원본 analysis_final.csv 에서 분석에 필요한 열만 남긴 파일입니다.
  - 제품명·제조사명(연락처 포함) 열은 공개 저장소에 올리지 않도록 뺐습니다.
"""
from pathlib import Path

import pandas as pd
import streamlit as st

# 이 파일(analysis.py)이 있는 폴더 기준으로 data 폴더를 찾음 → 어디서 실행해도 동작
DATA_PATH = Path(__file__).parent / "data" / "violations.csv"

# 위반유형 열 이름 → 화면에 보일 이름
VIOLATION_TYPES = {
    "violation_V1": "안전기준 위반",
    "violation_V2": "확인·신고 등 미이행",
    "violation_V3": "표시기준 위반",
    "violation_V4": "제조·판매 등 금지 위반",
}

# 행정조치 열 이름 → 화면에 보일 이름 ('공란'은 조치 정보가 비어 있는 기록)
ACTION_TYPES = {
    "조치유형_회수명령": "회수명령",
    "조치유형_판매금지": "판매금지",
    "조치유형_제조금지": "제조금지",
    "조치유형_수입금지": "수입금지",
    "조치유형_개선명령": "개선명령",
    "조치유형_기타": "기타",
}
ACTION_BLANK = "조치유형_공란"

# 위반유형별 '세부 사유' 열 (데이터에 세부 분류가 있는 유형만)
# ※ 표시기준 위반(V3)·제조·판매 등 금지 위반(V4)은 원본 데이터에 세부 분류 열이 없습니다.
DETAIL_COLUMNS = {
    "violation_V1": "violation_V1_detail",
    "violation_V2": "violation_V2_detail",
}

# 품목 선택 목록에서 뺄 대분류·중분류 (시안 기준). 필요하면 여기만 고치세요.
EXCLUDED_GROUPS = ["살생물제", "타법 이관"]
EXCLUDED_TYPES = ["세부 품목 미확정"]

SEP = r"\s*\|\s*"   # 'A | B' 처럼 여러 값이 들어 있는 칸의 구분자


@st.cache_data   # CSV를 한 번만 읽고 기억 → 화면을 바꿀 때마다 다시 읽지 않아 빠름
def load_data():
    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
    # 'A | B' 형태의 칸을 목록으로 바꿔 둠 (예: '방향제 | 탈취제' → ['방향제', '탈취제'])
    df["type_list"] = df["product_type"].fillna("").str.split(SEP)
    df["chem_list"] = df["chemical_names"].fillna("").str.split(SEP).apply(
        lambda names: [n for n in names if n]
    )
    return df


def get_item_categories():
    """{대분류: [중분류, ...]} 사전을 만듭니다.
    대분류는 기록이 많은 순, 중분류도 기록이 많은 순으로 정렬합니다.
    대분류·중분류 짝은 한 가지 품목만 적힌 기록에서 가져옵니다."""
    df = load_data()
    single = df[~df["product_group"].str.contains("|", regex=False)
                & ~df["product_type"].str.contains("|", regex=False)]
    single = single[~single["product_group"].isin(EXCLUDED_GROUPS)
                    & ~single["product_type"].isin(EXCLUDED_TYPES)]

    group_order = single["product_group"].value_counts().index
    categories = {}
    for group in group_order:
        types = single.loc[single["product_group"] == group, "product_type"]
        categories[group] = list(types.value_counts().index)
    return categories


def filter_item(item_type):
    """선택한 중분류가 들어 있는 기록만 골라냅니다.
    '방향제 | 탈취제' 같은 복수 품목 기록은 방향제와 탈취제 양쪽에 포함됩니다."""
    df = load_data()
    return df[df["type_list"].apply(lambda types: item_type in types)]


def count_item(item_type):
    """품목의 위반 기록 수"""
    return len(filter_item(item_type))


def count_yes(records, column):
    """O/X 열에서 'O' 인 기록 수"""
    return int((records[column] == "O").sum())


def violation_type_counts(records):
    """위반유형별 기록 수 표 (한 기록에 여러 유형이 있을 수 있음)"""
    rows = [{"구분": name, "건수": count_yes(records, col)}
            for col, name in VIOLATION_TYPES.items()]
    return pd.DataFrame(rows).sort_values("건수", ascending=False)


def action_counts(records):
    """행정조치별 기록 수 표 (조치 정보가 공란인 기록은 제외)"""
    rows = [{"구분": name, "건수": count_yes(records, col)}
            for col, name in ACTION_TYPES.items()]
    table = pd.DataFrame(rows)
    table = table[table["건수"] > 0]
    return table.sort_values("건수", ascending=False)


def violation_action_table(records):
    """위반유형(행) × 행정조치(열) 교차표: 두 가지가 함께 기록된 건수"""
    table = {}
    for v_col, v_name in VIOLATION_TYPES.items():
        sub = records[records[v_col] == "O"]
        table[v_name] = {a_name: count_yes(sub, a_col) for a_col, a_name in ACTION_TYPES.items()}
    return pd.DataFrame(table).T   # .T = 행과 열 바꾸기


def chemical_counts(records):
    """위반사유에 등장한 물질별 기록 수
    - 물질명이 확인된 기록만 대상
    - 한 기록에 물질이 여러 개면 각각 1건씩 셈(중복 집계)"""
    with_chem = records[records["chem_list"].apply(len) > 0]
    counts = with_chem["chem_list"].explode().value_counts()
    table = counts.rename_axis("물질명").reset_index(name="건수")
    return table, len(with_chem)


def records_with_chemical(records, chemical):
    """특정 물질이 위반사유에 언급된 기록만 골라냅니다."""
    return records[records["chem_list"].apply(lambda names: chemical in names)]


def normalize(name):
    """이름 비교용: 앞뒤·중간 공백을 없앱니다. (예: '메틸 이소티아졸리논' → '메틸이소티아졸리논')"""
    return "".join(str(name).split())


def submitted_names(ingredients):
    """확인 화면에서 저장한 성분표에서 '대조에 사용할 이름'을 꺼냅니다.
    비어 있으면 '원문 성분명'을 대신 씁니다."""
    if ingredients is None or ingredients.empty:
        return []
    names = []
    for _, row in ingredients.iterrows():
        name = str(row.get("대조에 사용할 이름") or "").strip()
        if not name or name == "nan":
            name = str(row.get("원문 성분명") or "").strip()
        if name and name != "nan":
            names.append(name)
    return names


def find_overlaps(chemical_table, names):
    """위반 물질 목록 중 제출 성분과 이름이 같은 물질을 찾습니다.
    ※ 2단계에서는 '이름이 똑같은 경우'만 찾습니다. (공백만 무시)
       영문명·약어·동의어 연결은 이후 단계에서 추가합니다."""
    submitted = {normalize(n) for n in names}
    return [chem for chem in chemical_table["물질명"] if normalize(chem) in submitted]


def violation_detail(records, vtype_col):
    """'위반유형별 세부내용' 화면에 필요한 숫자를 한 번에 만듭니다.
    모든 숫자는 '선택한 위반유형이 기재된 기록'(= base) 하나를 기준으로 계산합니다.
    → 메뉴를 바꾸면 건수·행정조치·세부 사유가 모두 같은 선택값으로 바뀝니다.

    돌려주는 값 (사전)
      name        : 위반유형 이름
      base        : 이 유형이 기재된 기록 수 (분모)
      total       : 품목 전체 기록 수
      actions     : 행정조치별 건수 표 (분모 = base)
      blank       : 조치 정보가 공란인 기록 수 (분모 = base)
      details     : 세부 사유별 건수 표. 세부 분류 열이 없는 유형이면 None
    """
    sub = records[records[vtype_col] == "O"]
    detail_col = DETAIL_COLUMNS.get(vtype_col)
    details = None
    if detail_col is not None:
        counts = sub[detail_col].fillna("세부사유 미상").value_counts()
        details = counts.rename_axis("구분").reset_index(name="건수")
    return {
        "name": VIOLATION_TYPES[vtype_col],
        "base": len(sub),
        "total": len(records),
        "actions": action_counts(sub),
        "blank": count_yes(sub, ACTION_BLANK),
        "details": details,
    }


def item_counts(records, top=None):
    """품목(중분류)별 기록 수 표 ('구분'·'건수'). 많은 순.
    '방향제 | 탈취제' 같은 복수 품목 기록은 각 품목에 한 번씩 셉니다."""
    items = records["type_list"].explode()
    items = items[items.fillna("").str.strip() != ""]
    table = items.value_counts().rename_axis("구분").reset_index(name="건수")
    return table.head(top) if top else table


def overlaps_by_id(chemical_table, user_ids):
    """위반 물질 목록 중 '내 성분과 연결된 물질'을 찾습니다. (4단계부터: 이름이 아니라 물질 ID로 비교)
    chemical_table : chemical_counts() 의 표 ('물질명' 열)
    user_ids       : 성분표에서 자동 연결된 물질 ID 집합 (matching.linked_ids)
    → 위반 물질명 목록 (그래프 순서대로)"""
    import matching   # 필요할 때만 불러옴
    if not user_ids:
        return []
    return [name for name in chemical_table["물질명"] if matching.ids_for(name) & set(user_ids)]
