"""
matching.py — 성분명을 물질 목록(물질 ID)에 자동으로 연결합니다. (API 없이, 동의어 사전만 사용)

사용하는 데이터 (data 폴더)
  - chemical_master.csv  : 물질 목록 (ID, 한글 표준명, 영문명, 약어, 물질유형)
  - chemical_aliases.csv : 동의어 표 (ID ↔ 여러 이름)

처리 순서
  1. 이름 정리: 전각/반각 통일, 소문자, 공백·하이픈·가운뎃점 제거, CAS 번호 제거
  2. 사전 연결: 정리한 이름이 동의어 사전에 있으면 연결 (근거: dict_exact)
  3. 표기 규칙: '디↔다이', '에터↔에테르' 같은 표기 차이를 맞춘 뒤 다시 찾기 (근거: dict_rule)
  4. (연결이 안 된 이름만) 오타 신호: 글자 모양이 아주 비슷한 이름을 찾아 '힌트'로만 돌려줌
     ※ 오타 신호로는 절대 자동 연결하지 않고, 점수도 화면에 보여주지 않습니다.
  5. 혼합물 표시: 향료·fragrance 같은 단어가 있으면 표시

여기서는 '어떤 물질로 읽히는가'만 정합니다. 기준표 대조는 standards.py 가 합니다.
"""
import difflib
import re
import unicodedata
from pathlib import Path

import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"

# 표기 차이 규칙 (왼쪽 → 오른쪽으로 통일해서 비교). 비교용으로만 쓰고 원문은 바꾸지 않음
SPELLING_RULES = [
    ("다이", "디"),
    ("에터", "에테르"),
    ("글라이콜", "글리콜"),
    ("뷰틸", "부틸"),
    ("싸이", "시"),
    ("메테인", "메탄"),
]

# 이름에 이 단어가 있으면 혼합물로 봄
MIXTURE_WORDS = ["향료", "혼합", "fragrance", "parfum", "perfume", "에센셜오일", "essentialoil"]

# 오타 신호를 찾을 때 기준 (내부용. 사용자에게 보여주지 않음)
TYPO_CUTOFF = 0.85      # 글자 모양이 이 정도 이상 비슷할 때만 힌트로 씀
TYPO_MIN_LENGTH = 4     # 너무 짧은 이름은 오타 검사를 하지 않음 (예: '에탄올'과 '메탄올' 혼동 방지)
MAX_TYPO_CHANGES = 2    # 바뀐 글자가 이 개수 이하일 때만 오타로 봄

CAS_PATTERN = re.compile(r"(cas\s*(no\.?|number)?\s*[:.]?\s*)?\b\d{2,7}-\d{2}-\d\b", re.IGNORECASE)


# ----------------------------------------------------------------------
# 이름 정리
# ----------------------------------------------------------------------
def normalize(name):
    """비교용 이름: 전각→반각, 소문자, CAS 번호·공백·하이픈·가운뎃점·따옴표 제거
    예) 'Methylisothiazolinone (CAS 2682-20-4)' → 'methylisothiazolinone()'"""
    text = unicodedata.normalize("NFKC", str(name)).lower()
    text = CAS_PATTERN.sub("", text)
    text = re.sub(r"[\s·‧・'’‘\"“”\-–—_]", "", text)
    return text.replace("()", "")


def apply_rules(text):
    """표기 규칙 적용 (정리된 이름에 사용)"""
    for before, after in SPELLING_RULES:
        text = text.replace(before, after)
    return text


def name_variants(name):
    """한 이름에서 비교에 쓸 여러 형태: 원래 이름 / 괄호 뺀 이름 / 괄호 안의 이름
    예) '메틸이소티아졸리논(MIT)' → {'메틸이소티아졸리논(mit)', '메틸이소티아졸리논', 'mit'}"""
    raw = unicodedata.normalize("NFKC", str(name))
    raw = CAS_PATTERN.sub("", raw)
    variants = {normalize(raw), normalize(re.sub(r"\([^)]*\)", "", raw))}
    for inside in re.findall(r"\(([^)]*)\)", raw):
        if len(normalize(inside)) >= 2:
            variants.add(normalize(inside))
    return {v for v in variants if v}


# ----------------------------------------------------------------------
# 사전(색인) 만들기 — 앱을 켤 때 한 번만 만들고 재사용
# ----------------------------------------------------------------------
@st.cache_resource
def load_master():
    return pd.read_csv(DATA / "chemical_master.csv", encoding="utf-8-sig").set_index("chemical_id")


@st.cache_resource
def load_index():
    """(정확 색인, 표기 규칙 색인): 정리한 이름 → 물질 ID 집합"""
    master = load_master()
    aliases = pd.read_csv(DATA / "chemical_aliases.csv", encoding="utf-8-sig")
    names = list(zip(aliases["chemical_id"], aliases["alias"]))
    for cid, row in master.iterrows():
        for col in ["standard_name", "english_name", "abbreviation"]:
            if pd.notna(row[col]):
                names.append((cid, row[col]))

    exact, ruled = {}, {}
    for cid, name in names:
        if pd.isna(name) or not str(name).strip():
            continue
        for v in name_variants(name):
            exact.setdefault(v, set()).add(cid)
            ruled.setdefault(apply_rules(v), set()).add(cid)
    return exact, ruled


def standard_name(cid):
    """물질 ID → 한글 표준명"""
    master = load_master()
    return master.loc[cid, "standard_name"] if cid in master.index else cid


def substance_type(cid):
    master = load_master()
    return master.loc[cid, "substance_type"] if cid in master.index else None


def ids_for(name):
    """이름 → 물질 ID 집합 (정확 색인 → 표기 규칙 색인 순서). 없으면 빈 집합"""
    exact, ruled = load_index()
    found = set()
    for v in name_variants(name):
        found |= exact.get(v, set())
    if found:
        return found
    for v in name_variants(name):
        found |= ruled.get(apply_rules(v), set())
    return found


def looks_like_typo(a, b):
    """두 이름의 차이가 '오타'로 볼 만한지 (내부용)
    한쪽이 다른 쪽에 통째로 들어 있으면(접두어·접미어가 붙은 경우) 다른 물질일 수 있으므로 제외.
    예) 'dipropyleneglycol' 과 'propyleneglycol' → 오타 아님 (di- 가 붙은 다른 물질)
    단, 붙은 부분이 숫자 위치 표시('2-')나 복수형 's'뿐이면 오타·표기 차이로 봄."""
    short, long_ = sorted([a, b], key=len)
    if short in long_:
        extra = long_.replace(short, "", 1)
        return bool(re.fullmatch(r"[0-9,]+|s", extra))
    # 바뀐 글자 수가 2개 이하일 때만 오타로 봄
    # 예) 'methylchloroisothiazolinone' ↔ 'methylisothiazolinone' : 'chloro' 6글자가 끼어 있음 → 다른 물질(CMIT)
    changed = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
        if tag != "equal":
            changed += max(i2 - i1, j2 - j1)
    return changed <= MAX_TYPO_CHANGES


def same_substance(ids):
    """여러 ID가 사실상 같은 물질(목록 안의 중복 항목)인지: 표준명이 같으면 같다고 봄"""
    return len({normalize(standard_name(i)) for i in ids}) <= 1


# ----------------------------------------------------------------------
# 성분명 연결
# ----------------------------------------------------------------------
def link_name(original):
    """성분명 1개를 연결합니다. 돌려주는 값(사전)
      original      : 원문 그대로
      ids           : 연결된 물질 ID 목록 (없으면 빈 목록)
      linked_names  : 연결된 물질의 한글 표준명 목록
      method        : 'dict_exact' / 'dict_rule' / 'none'   (내부 근거, 화면에 노출하지 않음)
      ambiguous     : 서로 다른 물질 여러 개로 읽히는지
      hint_ids      : (연결이 안 됐을 때만) 표기가 비슷한 물질 ID — 자동 연결 아님
      is_mixture    : 혼합물로 적혔는지
    """
    exact, ruled = load_index()
    variants = name_variants(original)

    ids, method = set(), "none"
    for v in variants:
        ids |= exact.get(v, set())
    if ids:
        method = "dict_exact"
    else:
        for v in variants:
            ids |= ruled.get(apply_rules(v), set())
        if ids:
            method = "dict_rule"

    hint_ids = set()
    if not ids:   # 연결이 안 된 이름만 오타 신호 확인 (힌트로만 사용)
        for v in variants:
            if len(v) < TYPO_MIN_LENGTH:
                continue
            for key in difflib.get_close_matches(v, exact.keys(), n=3, cutoff=TYPO_CUTOFF):
                if looks_like_typo(v, key):
                    hint_ids |= exact[key]

    norm = normalize(original)
    ids = sorted(ids)
    return {
        "original": original,
        "ids": ids,
        "linked_names": sorted({standard_name(i) for i in ids}),
        "method": method,
        "ambiguous": len(ids) > 1 and not same_substance(ids),
        "hint_ids": sorted(hint_ids),
        "is_mixture": any(w in norm for w in MIXTURE_WORDS),
    }


def ingredient_names(ingredients):
    """성분표에서 원문 성분명만 꺼냅니다. (빈칸 제외)"""
    if ingredients is None or ingredients.empty or "원문 성분명" not in ingredients.columns:
        return []
    names = ingredients["원문 성분명"].fillna("").astype(str).str.strip()
    return [n for n in names if n and n.lower() != "nan"]


def linked_ids(ingredients, excluded=()):
    """성분표 전체에서 '확실히 연결된' 물질 ID 집합
    (여러 물질로 읽히는 이름, 사용자가 연결을 뺀 이름은 제외) — ② 화면 강조에 사용"""
    result = set()
    for name in ingredient_names(ingredients):
        if name in excluded:
            continue
        link = link_name(name)
        if link["ids"] and not link["ambiguous"]:
            result |= set(link["ids"])
    return result
