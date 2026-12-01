"""
llm.py — 확인이 애매한 성분명을 AI(OpenAI API)로 한 번 더 검토합니다.

역할 (이것만 합니다)
  - 성분명이 '등록된 물질 목록(chemical_master.csv)' 중 어떤 물질인지, 또는 어떤 물질군에 속하는지 고르기
  - 안전기준·함유 여부·적합 여부는 판단하지 않습니다. (안전기준은 standards.py 가 CSV로만 정함)

보내는 것 : 확인이 애매한 '성분명 문자열'만  (+ 고정된 물질 목록 안내문)
보내지 않는 것 : 배합비, 제품명, 회사명, 서류 파일

스캔본 읽기 (read_scan) — 글자가 없는 스캔 PDF일 때만, 사용자가 동의하고 버튼을 눌렀을 때
  보내는 것 : pdf_reader.scan_pieces 가 잘라 낸 그림 조각 (화면에 미리 보여 준 그림 그대로)
  돌려받는 것 : 신청서 4칸(품목·제품명·용도·제형) 또는 성분 표의 성분명·배합비·단위

설정 (.streamlit/secrets.toml — 코드·GitHub에 키를 쓰지 않음)
  OPENAI_API_KEY = "sk-..."
  OPENAI_MODEL   = "gpt-6-luna"     # 바꾸면 모델이 바뀜 (예: "gpt-6.2-sol")
  AI_NAME_CHECK  = true             # false 로 두면 AI 검토를 끔 (관리자용)
  AI_SCAN_READ   = true             # false 로 두면 스캔본 읽기를 끔
  OPENAI_VISION_MODEL = ""          # 스캔본 읽기에 쓸 모델 (비우면 OPENAI_MODEL 과 같음)

실패해도 앱은 멈추지 않습니다. 호출한 쪽(standards.py)이 LLMError 를 받아 기존 결과를 그대로 씁니다.
"""
import json
import os
from pathlib import Path

try:
    import tomllib            # 파이썬 3.11 이상
except ImportError:
    tomllib = None

import streamlit as st

import matching

APP_DIR = Path(__file__).parent
DEFAULT_MODEL = "gpt-6-luna"
MAX_NAMES_PER_CALL = 60      # 한 번에 보내는 성분명 상한 (넘으면 나눠 보냄)
TIMEOUT_SECONDS = 30

RELATIONS = ["same", "typo", "group_member", "not_in_list", "unclear"]

# 응답 형식 (Structured Outputs: 이 형식대로만 답하게 함)
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "relation": {"type": "string", "enum": RELATIONS},
                    "chemical_id": {"type": ["string", "null"]},
                    "recognized_as": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["name", "relation", "chemical_id", "recognized_as", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}

INSTRUCTIONS = """You review ingredient names written in Korean consumer chemical product documents.
Your ONLY job is to identify which substance in the provided list each name refers to.
Do NOT judge legal standards, safety, whether a product contains something, or compliance.

For each input name, choose exactly one relation:
- "same": the name is the same substance as a list entry (Korean name, English name, INCI name,
  abbreviation, synonym, spacing or transliteration difference, CAS-like noise). Give its chemical_id.
- "typo": the name looks like a misspelling of a list entry. Give that chemical_id.
- "group_member": the name is a specific substance that belongs to a GROUP entry in the list
  (entries whose type is 물질군), e.g. copper sulfate -> "구리 및 그 화합물". Give the group's chemical_id.
- "not_in_list": you recognize the substance but it is not in the list (e.g. water, polysorbate 20). chemical_id = null.
- "unclear": you cannot tell. chemical_id = null.

Rules:
- chemical_id MUST be copied exactly from the list. Never invent an ID.
- Be strict: a different compound with a similar name is NOT "same"
  (e.g. dipropylene glycol is not dipropylene glycol methyl ether; propylene glycol is not dipropylene glycol).
- Mixtures such as fragrance/parfum are "unclear".
- recognized_as: the common English name you recognized (or "" if unknown). reason: one short English phrase.
- Return one result per input name, in the same order, with "name" copied exactly.

Substance list (chemical_id | Korean name | English name | abbreviation | type):
"""


class LLMError(Exception):
    """AI 검토를 할 수 없을 때 (키 없음·연결 실패·응답 형식 오류 등)"""


# ----------------------------------------------------------------------
# 설정 읽기: Streamlit Secrets → .streamlit/secrets.toml → 환경변수 순서
# ----------------------------------------------------------------------
SETTING_KEYS = ["OPENAI_API_KEY", "OPENAI_MODEL", "AI_NAME_CHECK", "AI_SCAN_READ", "OPENAI_VISION_MODEL"]


def _on(value):
    return str(value).lower() not in ("false", "0", "off")


def settings():
    values = {}
    try:
        values = {k: st.secrets[k] for k in SETTING_KEYS if k in st.secrets}
    except Exception:
        path = APP_DIR / ".streamlit" / "secrets.toml"   # 터미널에서 시험 스크립트를 돌릴 때
        if tomllib and path.exists():
            with open(path, "rb") as f:
                values = tomllib.load(f)
    model = values.get("OPENAI_MODEL") or os.environ.get("OPENAI_MODEL", DEFAULT_MODEL)
    return {
        "key": values.get("OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY", ""),
        "model": model,
        "enabled": _on(values.get("AI_NAME_CHECK", True)),
        "scan_enabled": _on(values.get("AI_SCAN_READ", True)),
        "vision_model": values.get("OPENAI_VISION_MODEL") or os.environ.get("OPENAI_VISION_MODEL") or model,
    }


def _package_ready():
    try:
        import openai  # noqa: F401
    except ImportError:
        return False
    return True


def available():
    """AI 검토를 쓸 수 있는지 (키 있음 + 켜짐 + openai 패키지 설치됨)"""
    s = settings()
    return bool(s["key"] and s["enabled"]) and _package_ready()


def scan_available():
    """스캔본 읽기를 쓸 수 있는지 (키 있음 + AI_SCAN_READ 켜짐 + openai 패키지 설치됨)"""
    s = settings()
    return bool(s["key"] and s["scan_enabled"]) and _package_ready()


# ----------------------------------------------------------------------
# 결과 저장소 (같은 성분명은 다시 묻지 않음 — 앱을 켜 둔 동안 유지)
# ----------------------------------------------------------------------
@st.cache_resource
def _store():
    return {"results": {}, "calls": 0, "input_tokens": 0, "cached_tokens": 0, "output_tokens": 0}


def usage_stats():
    """지금까지의 호출 수·토큰 (시험 스크립트에서 비용 확인용)"""
    s = _store()
    return {k: v for k, v in s.items() if k != "results"}


@st.cache_resource
def _substance_list_text():
    master = matching.load_master()
    lines = []
    for cid, row in master.iterrows():
        cells = [cid] + ["" if str(row[c]) == "nan" else str(row[c])
                         for c in ["standard_name", "english_name", "abbreviation", "substance_type"]]
        lines.append(" | ".join(cells))
    return "\n".join(lines)


# ----------------------------------------------------------------------
# 호출
# ----------------------------------------------------------------------
def _record_usage(response):
    """호출 수·토큰을 기록 (시험 스크립트의 비용 계산용)"""
    store = _store()
    store["calls"] += 1
    usage = getattr(response, "usage", None)
    if usage is not None:
        store["input_tokens"] += getattr(usage, "input_tokens", 0) or 0
        store["output_tokens"] += getattr(usage, "output_tokens", 0) or 0
        details = getattr(usage, "input_tokens_details", None)
        store["cached_tokens"] += (getattr(details, "cached_tokens", 0) or 0) if details else 0


def _call(names, s):
    """성분명 목록 1묶음을 보내고 검사 전 결과 목록을 돌려줍니다."""
    from openai import OpenAI   # 설치돼 있을 때만 불러옴

    client = OpenAI(api_key=s["key"], timeout=TIMEOUT_SECONDS, max_retries=1)   # 실패 시 1회 재시도
    try:
        response = client.responses.create(
            model=s["model"],
            instructions=INSTRUCTIONS + _substance_list_text(),   # 매번 같은 앞부분 → 캐시 요금 적용
            input=json.dumps({"names": names}, ensure_ascii=False),
            text={"format": {"type": "json_schema", "name": "ingredient_name_check",
                             "schema": RESPONSE_SCHEMA, "strict": True}},
        )
    except Exception as error:     # 인증 실패·시간 초과·요청 한도 등
        raise LLMError(f"{type(error).__name__}: {error}") from error

    _record_usage(response)

    try:
        data = json.loads(response.output_text)
        return data["results"]
    except Exception as error:     # 거절·잘림·형식 오류
        raise LLMError(f"응답 형식 오류: {error}") from error


def validate(item):
    """AI 답 1개를 검사합니다. 통과하면 정리된 사전, 아니면 None
    - 물질 ID가 목록에 없으면 버림
    - group_member 인데 고른 물질이 '물질군' 유형이 아니면 버림"""
    relation = item.get("relation")
    cid = item.get("chemical_id")
    if relation not in RELATIONS:
        return None
    if relation in ("same", "typo", "group_member"):
        master = matching.load_master()
        if not cid or cid not in master.index:
            return None
        if relation == "group_member" and master.loc[cid, "substance_type"] != "물질군":
            return None
    else:
        cid = None
    return {"relation": relation, "chemical_id": cid,
            "recognized_as": item.get("recognized_as", ""), "reason": item.get("reason", "")}


def check_names(names):
    """성분명 목록 → {성분명: 검사를 통과한 결과 또는 None}
    이미 검토한 이름은 저장된 결과를 쓰고, 새 이름만 보냅니다. 실패하면 LLMError."""
    s = settings()
    if not available():
        raise LLMError("AI 검토 꺼짐 (키 없음·설정 꺼짐·패키지 없음)")
    store = _store()["results"]
    key = lambda n: (s["model"], matching.normalize(n))   # noqa: E731
    new = list(dict.fromkeys(n for n in names if key(n) not in store))

    for start in range(0, len(new), MAX_NAMES_PER_CALL):
        batch = new[start:start + MAX_NAMES_PER_CALL]
        answers = {a.get("name"): a for a in _call(batch, s)}
        for name in batch:
            store[key(name)] = validate(answers[name]) if name in answers else None
    return {n: store.get(key(n)) for n in names}


# ----------------------------------------------------------------------
# 스캔본 읽기 (이미지 → 신청서 4칸 / 성분 표)
# ----------------------------------------------------------------------
SCAN_DETAIL = "high"         # 작은 글씨를 읽어야 해서 높은 화질로 보냄
SCAN_TIMEOUT_SECONDS = 90

DOC_TYPES = ["application", "composition", "other"]

APPLICATION_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {"type": "string", "enum": DOC_TYPES},
        "item": {"type": "string"},
        "product_name": {"type": "string"},
        "use": {"type": "string"},
        "form": {"type": "string"},
        "unclear_fields": {"type": "array", "items": {"type": "string",
                                                      "enum": ["item", "product_name", "use", "form"]}},
    },
    "required": ["document_type", "item", "product_name", "use", "form", "unclear_fields"],
    "additionalProperties": False,
}

COMPOSITION_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {"type": "string", "enum": DOC_TYPES},
        "unit": {"type": "string"},
        "rows": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "amount": {"type": "string"},
                    "unclear": {"type": "boolean"},
                },
                "required": ["name", "amount", "unclear"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["document_type", "unit", "rows"],
    "additionalProperties": False,
}

SCAN_COMMON = """You read cropped scans of Korean consumer chemical product forms.
Copy text EXACTLY as written: do not translate, do not fix spelling, do not convert units, do not guess.
If a cell is blank, return an empty string. Never output personal or company information
(people's names, phone numbers, e-mail, addresses, company names, signatures) even if visible.
document_type: "application" if the image shows fields of 안전확인대상생활화학제품 확인신청서
(제조ㆍ수입, 품목, 제품명, 용도, 제형), "composition" if it shows the table 안전기준 적합 확인용 제품의 성분 및 배합비
(구분, 성분명, 고유번호, 배합비, 용도), otherwise "other".
"""

APPLICATION_INSTRUCTIONS = SCAN_COMMON + """Task: read only four fields of the application form:
item = value under 품목, product_name = value under 제품명, use = value under 용도, form = value under 제형.
Ignore printed hints such as "(수입의 경우)" and "(갱신의 경우)". List a field in unclear_fields if any character is uncertain.
"""

COMPOSITION_INSTRUCTIONS = SCAN_COMMON + """Task: read the ingredient table, one output row per filled table row, top to bottom,
continuing across all images in order (they are consecutive pages).
name = the ② 성분명 cell exactly (keep Korean/English and parentheses as written; join wrapped lines).
amount = the ③ 배합비 cell exactly as written (e.g. "0.5", "3~5", "잔량"); "" if blank.
unit = the unit printed in the 배합비 header, e.g. "%" (use "%" if not visible).
Skip the header row, empty rows, signature rows and attachment rows.
Set unclear=true when any character of the name or amount is uncertain.
"""


def read_scan(jpeg_images, kind):
    """잘라 낸 그림 조각(JPEG 바이트 목록)을 AI로 읽습니다.
    kind = 'application' → {"document_type", "fields": {품목·제품명·용도·제형}, "unclear": [칸 이름]}
    kind = 'composition' → {"document_type", "rows": [{성분명, 배합비, 단위, 흐림}]}
    실패하면 LLMError."""
    import base64

    s = settings()
    if not scan_available():
        raise LLMError("스캔본 읽기 꺼짐 (키 없음·설정 꺼짐·패키지 없음)")
    from openai import OpenAI

    schema, instructions = ((APPLICATION_SCHEMA, APPLICATION_INSTRUCTIONS) if kind == "application"
                            else (COMPOSITION_SCHEMA, COMPOSITION_INSTRUCTIONS))
    content = [{"type": "input_text", "text": f"{len(jpeg_images)} image(s) follow."}]
    for data in jpeg_images:
        url = "data:image/jpeg;base64," + base64.b64encode(data).decode()
        content.append({"type": "input_image", "image_url": url, "detail": SCAN_DETAIL})

    client = OpenAI(api_key=s["key"], timeout=SCAN_TIMEOUT_SECONDS, max_retries=1)
    try:
        response = client.responses.create(
            model=s["vision_model"],
            instructions=instructions,
            input=[{"role": "user", "content": content}],
            text={"format": {"type": "json_schema", "name": f"scan_{kind}",
                             "schema": schema, "strict": True}},
        )
    except Exception as error:
        raise LLMError(f"{type(error).__name__}: {error}") from error
    _record_usage(response)

    try:
        data = json.loads(response.output_text)
    except Exception as error:
        raise LLMError(f"응답 형식 오류: {error}") from error
    if not isinstance(data, dict):
        raise LLMError("응답 형식 오류: 빈 응답")

    if kind == "application":
        names = {"item": "품목", "product_name": "제품명", "use": "용도", "form": "제형"}
        return {"document_type": data.get("document_type", "other"),
                "fields": {kor: str(data.get(eng, "")).strip() for eng, kor in names.items()},
                "unclear": [names[f] for f in data.get("unclear_fields", []) if f in names]}
    unit = str(data.get("unit", "")).strip() or "%"
    rows = [{"성분명": str(r.get("name", "")).strip(), "배합비": str(r.get("amount", "")).strip(),
             "단위": unit, "흐림": bool(r.get("unclear"))}
            for r in data.get("rows", []) if str(r.get("name", "")).strip()]
    return {"document_type": data.get("document_type", "other"), "rows": rows}
