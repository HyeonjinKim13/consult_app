"""
standards.py — 자동 연결된 성분을 품목 기준표(chemical_standards.csv)와 대조합니다.

기준표에 실제로 있는 내용만 씁니다. (열 4개: 품목, 구분, 물질명, 제한유형 / 제한량 숫자 없음)
- 기준표에 이름이 있다는 것은 '확인할 후보'라는 뜻일 뿐, 실제 함유·위반·적합을 뜻하지 않습니다.
- 배합비는 대조에 쓰지 않습니다.

처리 순서
  1) screen()   : 성분마다 상태를 붙임 (내부용)
        listed       안전기준 물질과 직접 연결 (이름이 같은 물질군 포함, 예: 염화벤잘코늄 → 염화벤잘코늄류)
        group_member 물질군에 속하는 성분 (예: 황산구리 → 구리 및 그 화합물)
        question     오타로 보이고, 비슷한 이름이 안전기준 물질 → 화면에서 '맞나요? 예/아니오'
        mixture      혼합물로 적힘 (향료 등)
        ambiguous    여러 물질로 읽힘
        other        그 밖의 성분
  1-1) apply_ai(): 확인이 애매한 이름만 AI(llm.py)로 한 번 더 검토해 상태를 고침 (실패하면 그대로 둠)
  2) organize() : 사용자 답(예/아니오, 아니에요)을 반영해 화면·상담용 세 칸으로 정리
        함유금지 물질 / 함량제한 물질 / 확인이 필요한 성분 (+ 기타, 질문)
     ④ 화면, ⑤ 상담 미리보기, ② 강조가 모두 이 결과 하나를 씁니다.
"""
import re
from pathlib import Path

import pandas as pd
import streamlit as st

import llm
import matching

DATA = Path(__file__).parent / "data"

# 공통기준 적용에 예외가 있을 수 있는 품목 (프로젝트 원칙. 예외 내용은 CSV에 없으므로 안내만 함)
EXCEPTION_ITEMS = ["인주", "수정액 및 수정테이프"]


# ----------------------------------------------------------------------
# 기준표 읽기 (앱을 켤 때 한 번만)
# ----------------------------------------------------------------------
def split_components(std_name):
    """'A 또는 B', 'A, B의 합' 같은 묶음 표기를 개별 물질명으로 나눕니다."""
    text = str(std_name)
    parts = re.split(r"\s+또는\s+", text)
    if "의 합" in text:   # 괄호 밖의 쉼표에서만 나눔 (예: '2,6-...'은 나누지 않음)
        text = text.replace("의 합", "")
        parts, depth, buf = [], 0, ""
        for ch in text:
            depth += (ch == "(") - (ch == ")")
            if ch == "," and depth == 0:
                parts.append(buf)
                buf = ""
            else:
                buf += ch
        parts.append(buf)
    return [p.strip() for p in parts if p.strip()]


def is_law_reference(std_name):
    """'…관련 법령에서 사용을 금지하고 있는 물질'처럼 물질명이 아닌 기준인지"""
    return bool(re.search(r"법령|법에서", str(std_name)))


def group_stem(std_name):
    """물질군 이름의 핵심 단어. 예) '구리 및 그 화합물' → '구리', '파라벤류' → '파라벤'"""
    text = re.sub(r"\([^)]*\)", "", str(std_name))
    text = re.sub(r"\s*및\s*그\s*화합물$", "", text.strip())
    text = re.sub(r"(화합물|류|계)$", "", text.strip())
    return matching.normalize(text)


@st.cache_resource
def load_standards():
    """기준표 + 각 행에 물질 ID·이름 변형·물질군 여부를 미리 붙여 둡니다."""
    std = pd.read_csv(DATA / "chemical_standards.csv", encoding="utf-8-sig")
    ids_col, variants_col, group_col, stem_col = [], [], [], []
    for name in std["chemical_name"]:
        components = split_components(name)
        ids = set(matching.ids_for(name))
        if not ids or len(components) > 1:        # 묶음 표기면 구성 물질별로도 연결
            for comp in components:
                ids |= matching.ids_for(comp)
        variants = set()
        for n in [name, *components]:
            variants |= matching.name_variants(n)
        types = {matching.substance_type(i) for i in ids}
        is_group = "물질군" in types or bool(re.search(r"(화합물|류|계)$", str(name).strip()))
        ids_col.append(frozenset(ids))
        variants_col.append(frozenset(variants))
        group_col.append(is_group)
        stem_col.append(group_stem(name) if is_group else "")
    std["ids"] = ids_col
    std["variants"] = variants_col
    std["is_group"] = group_col
    std["stem"] = stem_col
    std["is_law"] = std["chemical_name"].apply(is_law_reference)
    std["type_key"] = std["product_type"].apply(matching.normalize)
    return std


def item_rules(item):
    """선택한 품목에 적용되는 기준 행: 공통기준 + 그 품목의 품목별 기준"""
    std = load_standards()
    key = matching.normalize(item)
    return std[(std["product_type"] == "공통") | (std["type_key"] == key)].reset_index(drop=True)


def has_item_rows(item):
    std = load_standards()
    return bool((std["type_key"] == matching.normalize(item)).any())


def item_notices(item):
    """화면 위에 보여줄 품목 안내 (해당 품목일 때만, CSV로 확인되는 사실만)"""
    notices = []
    if not has_item_rows(item):
        notices.append("이 품목은 품목별 안전기준 목록이 없어 공통 안전기준만 확인했어요.")
    if item in EXCEPTION_ITEMS:
        notices.append("이 품목은 공통 안전기준 적용에 예외가 있을 수 있어요. 고시 원문으로 확인해 주세요.")
    return notices


def method_notes(item, ai=None, scans=None):
    """'이 결과는 어떻게 만들었나요?' 안에 넣을 설명
    ai: organize() 결과의 'ai' 값,  scans: 스캔본을 AI로 읽은 기록 [{서류, 쪽}]"""
    notes = [
        "입력한 성분명을 등록된 물질 이름(한글명·영문명·약어·동의어)과 대조해 자동으로 연결했어요.",
        "연결된 물질이 이 품목에 적용되는 안전기준 목록에 있으면 함유금지·함량제한 물질로 보여드려요.",
        "특이한 표기나 혼합물로 적힌 성분은 놓칠 수 있어요. 서류에 적히지 않은 물질이나 불순물은 확인 범위에 포함되지 않아요.",
    ]
    if ai and ai.get("status") == "ok" and ai.get("sent"):
        notes.insert(1, f"확인이 애매한 성분명 {ai['sent']}개는 AI로 한 번 더 검토했어요. "
                        "이때 성분명만 보내고, 배합비·제품명·회사명·서류 파일은 보내지 않았어요.")
    sent = list(dict.fromkeys((scan["서류"], tuple(scan["쪽"])) for scan in scans or []))   # 같은 기록은 한 번만
    for doc, page_list in sent:
        pages = "·".join(str(p) for p in page_list)
        notes.insert(0, f"스캔본 {doc}는 동의하신 {pages}쪽의 필요한 부분만 그림으로 AI에 보내 글자를 읽었어요. "
                        "읽은 내용은 서류와 대조해 확인해 주세요.")
    if item_rules(item)["is_law"].any():
        notes.append("'관련 법령에서 사용을 금지하고 있는 물질'처럼 물질명이 아닌 기준은 이름으로 확인하지 않아요.")
    return notes


# ----------------------------------------------------------------------
# 1) 성분마다 상태 붙이기
# ----------------------------------------------------------------------
def group_label(row_name, stem_text):
    """물질군 소속 메모. 예) '구리 및 그 화합물' → '구리 화합물로 보여요'"""
    if "화합물" in str(row_name) and stem_text:
        return f"{stem_text} 화합물로 보여요"
    return f"'{row_name}'에 속하는 성분으로 보여요"


def screen_one(link, rules):
    """연결 결과 1개 → 상태와 연결된 기준 행"""
    out = {"original": link["original"], "status": "other", "key": None, "memo": "",
           "rows": rules.iloc[0:0], "ids": set(link["ids"]), "hint_id": None, "hint_name": "",
           "linked_names": link["linked_names"]}
    usable = rules[~rules["is_law"]]
    variants = matching.name_variants(link["original"])
    ids = set(link["ids"])

    if link["ambiguous"]:
        return {**out, "status": "ambiguous"}

    # 직접 연결: 물질 ID가 겹치거나, (ID 없는 기준 행이면) 이름이 같음
    hit = usable[usable.apply(
        lambda r: bool(ids & r["ids"]) or (not r["ids"] and bool(variants & r["variants"])), axis=1)]
    if len(hit):
        key = link["linked_names"][0] if link["linked_names"] else hit.iloc[0]["chemical_name"]
        return {**out, "status": "listed", "key": key, "rows": hit}

    # 물질군: 핵심 단어가 이름과 '같으면' 직접 연결, 이름 '안에 있으면' 소속
    targets = variants | {matching.normalize(n) for n in link["linked_names"]}
    groups = usable[usable["is_group"] & (usable["stem"] != "")]
    same = groups[groups["stem"].apply(lambda stem: stem in targets)]
    if len(same):
        return {**out, "status": "listed", "key": same.iloc[0]["chemical_name"], "rows": same,
                "ids": ids | set().union(*same["ids"])}
    member = groups[groups["stem"].apply(lambda stem: len(stem) >= 2 and any(stem in t for t in targets))]
    if len(member):
        row = member.iloc[0]
        stem_text = re.sub(r"\s*및\s*그\s*화합물$", "", re.sub(r"\([^)]*\)", "", row["chemical_name"])).strip()
        return {**out, "status": "group_member", "key": row["chemical_name"], "rows": member,
                "memo": group_label(row["chemical_name"], stem_text), "ids": ids | set().union(*member["ids"])}

    if link["is_mixture"]:
        return {**out, "status": "mixture"}

    if not ids:
        # 오타 신호: 비슷한 이름의 물질이 이 품목 안전기준 목록에 있을 때만 '맞나요?'로 물어봄
        for h in link["hint_ids"]:
            if usable["ids"].apply(lambda s: h in s).any():
                return {**out, "status": "question", "hint_id": h, "hint_name": matching.standard_name(h)}
    return out


def screen(ingredients, item):
    """성분표 전체 → 성분마다 상태 (입력 순서 유지)"""
    rules = item_rules(item)
    return [screen_one(matching.link_name(name), rules) for name in matching.ingredient_names(ingredients)]


# ----------------------------------------------------------------------
# 1-1) AI 검토 반영 (확인이 애매한 이름만)
# ----------------------------------------------------------------------
def needs_ai(r):
    """AI로 보낼 이름인지: 연결 실패 / 오타 질문 / 물질군 추정 / 여러 물질
    (이미 확실히 연결된 이름과 혼합물은 보내지 않음)"""
    return (r["status"] == "other" and not r["ids"]) or r["status"] in ("question", "group_member", "ambiguous")


def ai_result(r, answer, rules):
    """AI 답 1개를 성분 상태에 반영합니다. 답이 없거나 '판단 불가'면 기존 상태 그대로."""
    if not answer or answer["relation"] == "unclear":
        return r
    usable = rules[~rules["is_law"]]
    cid = answer["chemical_id"]
    other = {**r, "status": "other", "key": None, "rows": rules.iloc[0:0], "ids": set(), "memo": ""}

    if answer["relation"] == "not_in_list":
        return other
    # 기존 오타 힌트와 AI가 고른 물질이 다르면 자동 연결하지 않고 질문으로 남김
    if r["status"] == "question" and cid != r["hint_id"]:
        return r

    if answer["relation"] == "same":            # 같은 물질 → 묻지 않고 연결 ('아니에요'로 뺄 수 있음)
        link = {"original": r["original"], "ids": [cid], "linked_names": [matching.standard_name(cid)],
                "method": "ai", "ambiguous": False, "hint_ids": [], "is_mixture": False}
        return screen_one(link, rules)
    if answer["relation"] == "typo":            # 오타 → 안전기준 물질일 때만 '맞나요?'
        if usable["ids"].apply(lambda ids: cid in ids).any():
            return {**r, "status": "question", "hint_id": cid, "hint_name": matching.standard_name(cid),
                    "key": None, "rows": rules.iloc[0:0]}
        return other
    if answer["relation"] == "group_member":    # 물질군 소속 → 그 물질군 줄에 '○○ 화합물로 보여요'
        member = usable[usable["is_group"] & usable["ids"].apply(lambda ids: cid in ids)]
        if len(member):
            row = member.iloc[0]
            stem_text = re.sub(r"\s*및\s*그\s*화합물$", "", re.sub(r"\([^)]*\)", "", row["chemical_name"])).strip()
            return {**r, "status": "group_member", "key": row["chemical_name"], "rows": member,
                    "memo": group_label(row["chemical_name"], stem_text), "ids": set(r["ids"]) | {cid}}
        return other
    return r


def apply_ai(results, rules):
    """확인이 애매한 이름만 AI로 검토해 results 를 고칩니다. → AI 사용 정보
    status: 'off'(꺼짐/키 없음) · 'unused'(보낼 이름 없음) · 'ok' · 'failed'(실패 → 기존 결과 유지)"""
    if not llm.available():
        return {"status": "off", "sent": 0}
    names = list(dict.fromkeys(r["original"] for r in results if needs_ai(r)))
    if not names:
        return {"status": "unused", "sent": 0}
    try:
        answers = llm.check_names(names)
    except llm.LLMError as error:
        return {"status": "failed", "sent": 0, "error": str(error)}
    for i, r in enumerate(results):
        if needs_ai(r):
            results[i] = ai_result(r, answers.get(r["original"]), rules)
    return {"status": "ok", "sent": len(names)}


# ----------------------------------------------------------------------
# 2) 세 칸으로 정리 (④ 화면 · ⑤ 상담 · ② 강조가 함께 씀)
# ----------------------------------------------------------------------
def organize(ingredients, item, answers=None, excluded=(), use_ai=False):
    """answers : {'원문 성분명': 'yes' | 'no'}  ('맞나요?' 질문의 답)
    excluded : '아니에요'를 누른 원문 성분명 목록
    use_ai   : True 면 확인이 애매한 이름을 AI로 한 번 더 검토 (설정·키가 없으면 자동으로 건너뜀)
    → {'함유금지': [...], '함량제한': [...], '확인필요': [...], '질문': [...], '기타': [...], '안내': [...]}"""
    answers = answers or {}
    rules = item_rules(item)
    substances = {}          # 물질명 → {'물질', '입력', '메모', 'types', 'ids'}
    need_check, questions, others = [], [], []

    def add(key, original, rows, memo="", ids=()):
        entry = substances.setdefault(key, {"물질": key, "입력": [], "메모": [], "types": set(), "ids": set()})
        if original not in entry["입력"]:
            entry["입력"].append(original)
        if memo and memo not in entry["메모"]:
            entry["메모"].append(memo)
        entry["types"] |= set(rows["restriction_type"])
        entry["ids"] |= set(ids)
        for row_ids in rows["ids"]:
            entry["ids"] |= set(row_ids)

    results = screen(ingredients, item)
    ai = apply_ai(results, rules) if use_ai else {"status": "off", "sent": 0}

    for r in results:
        name, status = r["original"], r["status"]
        if name in excluded:
            others.append(name)
        elif status in ("listed", "group_member"):
            add(r["key"], name, r["rows"], r["memo"], r["ids"])
        elif status == "question":
            answer = answers.get(name)
            if answer == "yes":   # 예 → 그 물질로 연결
                hint_rows = rules[(~rules["is_law"]) & rules["ids"].apply(lambda s: r["hint_id"] in s)]
                add(r["hint_name"], name, hint_rows, ids={r["hint_id"]})
            elif answer == "no":  # 아니오 → 기타
                others.append(name)
            else:                 # 답하지 않음 → 확인이 필요한 성분으로 상담에 넘김
                questions.append({"성분": name, "후보": r["hint_name"]})
                need_check.append({"성분": name, "이유": f"'{r['hint_name']}'인지 아직 확인하지 않았어요."})
        elif status == "mixture":
            need_check.append({"성분": name, "이유": "혼합물로 적혀 있어 구성 성분을 확인해야 해요."})
        elif status == "ambiguous":
            need_check.append({"성분": name,
                               "이유": "여러 물질로 읽힐 수 있어요: " + " / ".join(r["linked_names"]) + "."})
        else:
            others.append(name)

    banned, limited = [], []
    for entry in substances.values():
        item_ = {"물질": entry["물질"], "입력": entry["입력"], "메모": " · ".join(entry["메모"]),
                 "함량제한도": "함량제한" in entry["types"], "ids": entry["ids"]}
        (banned if "함유금지" in entry["types"] else limited).append(item_)

    return {
        "함유금지": banned,
        "함량제한": limited,
        "확인필요": list({c["성분"]: c for c in need_check}.values()),   # 같은 이름은 한 번만
        "질문": list({q["성분"]: q for q in questions}.values()),
        "기타": list(dict.fromkeys(others)),
        "안내": item_notices(item),
        "ai": ai,
    }


def highlight_ids(organized):
    """② 과거 위반사례 화면에서 '내 성분'으로 강조할 물질 ID (함유금지·함량제한 칸의 물질)"""
    ids = set()
    for entry in organized["함유금지"] + organized["함량제한"]:
        ids |= set(entry["ids"])
    return ids
