"""pdf_reader.py — 신청서·성분명세서 PDF 읽기 (글자가 들어 있는 텍스트 PDF 전용)

이 파일이 하는 일
- 확인신청서  → 품목·제품명·용도·제형 4칸만 가져옵니다.
                 (회사명·대표자·연락처·주소·사업자번호는 가져오지 않습니다)
- 성분명세서  → 표에서 성분명·배합비·단위만 가져옵니다.
                 (아래쪽 서명란의 상호·대표자는 버립니다)

지키는 것
- 파일은 메모리에서 읽고 끝납니다. 디스크에 저장하지 않고, AI로 보내지 않습니다.
- 스캔본(글자가 없는 PDF)은 여기서 읽지 않습니다. → 6-2단계에서 다룹니다.

돌려주는 값 (사전 하나)
- ok      : 읽기에 성공했는지 (True/False)
- reason  : 실패 이유 코드 (no_tool / broken / no_text / wrong_doc / not_found)
- message : 화면에 그대로 보여줄 안내 문구
- fields  : (신청서) {"품목", "제품명", "용도", "제형"}
- rows    : (성분명세서) [{"성분명", "배합비", "단위"}, ...]
- pages   : 읽은 쪽 수
"""
import io
import logging
import re

MAX_PAGES = 20   # 이보다 긴 PDF는 앞쪽 20쪽만 읽음

# PDF 안의 글꼴 정보 경고가 터미널에 잔뜩 찍히지 않게 함 (읽기 결과와는 무관)
logging.getLogger("pdfminer").setLevel(logging.ERROR)

MESSAGES = {
    "no_tool": "PDF 읽기 도구가 설치되지 않았어요. 터미널에서 python -m pip install pdfplumber 를 실행한 뒤 앱을 다시 켜 주세요.",
    "broken": "파일을 열 수 없어요. 암호가 걸려 있거나 손상된 PDF일 수 있어요.",
    "no_text": "글자를 읽을 수 없는 PDF예요(스캔본 등). 지금은 직접 입력해 주세요.",
    "app_at_comp": "이 파일은 확인신청서예요. 신청서는 ① 품목·제품 정보 화면에서 올려 주세요.",
    "comp_at_app": "이 파일은 성분명세서예요. 성분명세서는 ③ 성분 입력 화면에서 올려 주세요.",
    "comp_not_found": "성분명 표를 찾지 못했어요. 성분명세서가 맞는지 확인하거나 직접 입력해 주세요.",
    "app_not_found": "신청서에서 품목·제품명 칸을 찾지 못했어요. 아래에서 직접 골라 주세요.",
}

# 신청서에서 가져오는 칸 (이 4개만)
APPLICATION_FIELDS = ["품목", "제품명", "용도", "제형"]
# 신청서 '신청 제품 정보' 칸 이름들 — 값이 어디까지인지(오른쪽·아래 경계) 정할 때 씀
APPLICATION_LABELS = APPLICATION_FIELDS + ["제조ㆍ수입", "제조·수입", "중량ㆍ용량ㆍ매수ㆍ크기",
                                           "중량·용량·매수·크기", "제조국명", "제조회사명", "신고번호", "유효기간"]
# 칸 안에 미리 인쇄된 안내 글자 (값이 아니므로 지움)
PRINTED_HINTS = ["(수입의 경우)", "(갱신의 경우)"]

# 배합비 머리글에 적힌 단위 → ③ 성분 표의 단위 선택지
UNIT_WORDS = [("w/w", "w/w%"), ("mg/kg", "mg/kg"), ("ppm", "ppm"), ("%", "%")]


def _result(ok, reason="", message="", **extra):
    out = {"ok": ok, "reason": reason, "message": message}
    out.update(extra)
    return out


def _compact(text):
    """공백·줄바꿈을 모두 뺀 글자 (서류 종류를 알아볼 때 씀)"""
    return re.sub(r"\s+", "", text or "")


def _join_lines(parts):
    """칸 안에서 줄이 바뀐 글자를 이어 붙입니다.
    한글 사이나 괄호 앞은 붙여 쓰고(예: '메틸이소티아' + '졸리논'), 영어 단어 사이는 띄웁니다."""
    out = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if not out:
            out = part
            continue
        prev, nxt = out[-1], part[0]
        glue = (re.match(r"[가-힣(\-/]", prev) and re.match(r"[가-힣(\-]", nxt)) or prev in "(-/"
        out += ("" if glue else " ") + part
    return re.sub(r"\s+", " ", out).strip()


def _clean_cell(value):
    if value is None:
        return ""
    return _join_lines(str(value).split("\n"))


def _open(data):
    """PDF를 열어 (pdf 객체, 쪽 목록, 쪽별 글자) 를 돌려줍니다. 실패하면 결과 사전을 돌려줍니다."""
    try:
        import pdfplumber
    except ImportError:
        return _result(False, "no_tool", MESSAGES["no_tool"])
    try:
        pdf = pdfplumber.open(io.BytesIO(data))
        pages = pdf.pages[:MAX_PAGES]
        texts = [page.extract_text() or "" for page in pages]
    except Exception:            # 암호·손상 등 — 어떤 이유든 열 수 없으면 같은 안내
        return _result(False, "broken", MESSAGES["broken"])
    if len(_compact("".join(texts))) < 10:
        pdf.close()
        return _result(False, "no_text", MESSAGES["no_text"], pages=len(pages))
    return pdf, pages, texts


def detect_kind(texts):
    """쪽별 글자를 보고 어떤 서류인지 알아봅니다. → {'application', 'composition'} 중 해당하는 것"""
    kinds = set()
    for text in texts:
        c = _compact(text)
        if "확인신청서" in c:
            kinds.add("application")
        if "성분및배합비" in c or ("성분명" in c and "배합비" in c):
            kinds.add("composition")
    return kinds


# ─────────────────────────────── 성분명세서 ───────────────────────────────

def _header_columns(row):
    """표의 한 행이 머리글이면 {'name': 열번호, 'amount': 열번호, 'unit': 단위} 를 돌려줍니다."""
    cells = [_compact(c).translate(str.maketrans("", "", "①②③④⑤⑥⑦⑧⑨")) for c in row]
    name_col = next((i for i, c in enumerate(cells) if "성분명" in c or c in ("성분", "물질명")), None)
    if name_col is None:
        return None
    amount_col = next((i for i, c in enumerate(cells) if "배합비" in c or "함량" in c), None)
    unit = "%"
    if amount_col is not None:
        head = cells[amount_col].lower()
        unit = next((u for word, u in UNIT_WORDS if word in head), "%")
    return {"name": name_col, "amount": amount_col, "unit": unit, "width": len(row)}


def _is_signature(text):
    """서명란·첨부서류 같은 표 아래쪽 글자인지"""
    c = _compact(text)
    return c.startswith(("상호", "대표자", "첨부서류")) or "서명또는인" in c


def read_composition(data):
    """성분명세서 PDF → 성분명·배합비·단위 목록"""
    opened = _open(data)
    if isinstance(opened, dict):
        return opened
    pdf, pages, texts = opened
    rows, columns = [], None
    try:
        for page in pages:
            for table in page.extract_tables():
                for raw in table:
                    header = _header_columns(raw)
                    if header:                       # 머리글 (쪽마다 반복될 수 있음)
                        columns = header
                        continue
                    if not columns or len(raw) != columns["width"]:
                        continue                     # 머리글을 아직 못 봤거나 다른 표
                    if any(_is_signature(_clean_cell(cell)) for cell in raw):
                        continue                     # 서명란·첨부서류 줄 (칸이 합쳐져 있어 어느 열에든 올 수 있음)
                    name = _clean_cell(raw[columns["name"]])
                    if not name:
                        continue                     # 빈 줄
                    amount = _clean_cell(raw[columns["amount"]]) if columns["amount"] is not None else ""
                    rows.append({"성분명": name, "배합비": amount, "단위": columns["unit"]})
    finally:
        pdf.close()

    if rows:
        return _result(True, rows=rows, pages=len(pages))
    if "application" in detect_kind(texts):
        return _result(False, "wrong_doc", MESSAGES["app_at_comp"], pages=len(pages))
    return _result(False, "not_found", MESSAGES["comp_not_found"], pages=len(pages))


# ─────────────────────────────── 확인신청서 ───────────────────────────────

def _field_value(words, label_word, label_words, page_width):
    """칸 이름(label_word) 바로 아래, 같은 칸 안에 있는 글자를 모읍니다.
    - 오른쪽 경계: 같은 줄에서 오른쪽에 있는 다음 칸 이름
    - 아래쪽 경계: 아래쪽에 있는 다음 칸 이름 (없으면 45pt 아래까지)"""
    x0, top, bottom = label_word["x0"], label_word["top"], label_word["bottom"]
    right = min([w["x0"] for w in label_words
                 if abs(w["top"] - top) < 3 and w["x0"] > x0 + 5] or [page_width])
    below = [w["top"] for w in label_words
             if w["top"] > bottom + 2 and w["x0"] < right - 5 and w["x0"] + 5 > x0 - 40]
    limit = min(below) if below else bottom + 45

    picked = [w for w in words
              if w["top"] > top + 3 and w["top"] < limit - 1
              and w["x0"] >= x0 - 6 and w["x0"] < right - 2]
    # 줄별로 묶어 왼쪽→오른쪽 순으로 잇기
    lines = {}
    for w in sorted(picked, key=lambda w: (round(w["top"]), w["x0"])):
        key = next((k for k in lines if abs(k - w["top"]) < 3), w["top"])
        lines.setdefault(key, []).append(w["text"])
    value = _join_lines(" ".join(ws) for _, ws in sorted(lines.items()))
    for hint in PRINTED_HINTS:
        value = value.replace(hint, "")
    return value.strip()


def read_application(data):
    """확인신청서 PDF → 품목·제품명·용도·제형 (이 4칸만)"""
    opened = _open(data)
    if isinstance(opened, dict):
        return opened
    pdf, pages, texts = opened
    kinds = detect_kind(texts)
    fields = {}
    try:
        page_no = next((i for i, t in enumerate(texts) if "확인신청서" in _compact(t)), None)
        if page_no is not None:
            page = pages[page_no]
            words = page.extract_words()
            label_words = [w for w in words if w["text"] in APPLICATION_LABELS]
            for field in APPLICATION_FIELDS:
                label = next((w for w in label_words if w["text"] == field), None)
                fields[field] = _field_value(words, label, label_words, page.width) if label else ""
    finally:
        pdf.close()

    if fields.get("품목") or fields.get("제품명"):
        return _result(True, fields=fields, pages=len(pages))
    if "composition" in kinds and "application" not in kinds:
        return _result(False, "wrong_doc", MESSAGES["comp_at_app"], pages=len(pages))
    return _result(False, "not_found", MESSAGES["app_not_found"], pages=len(pages))


def match_item(text, categories):
    """신청서에 적힌 품목 글자를 품목 목록에서 찾습니다. → (대분류, 품목) 또는 (None, None)
    categories: {대분류: [품목, ...]}"""
    target = _compact(text)
    if not target:
        return None, None
    pairs = [(group, item) for group, items in categories.items() for item in items]
    for group, item in pairs:                       # 1) 똑같은 이름
        if _compact(item) == target:
            return group, item
    contained = [(group, item) for group, item in pairs if _compact(item) in target]
    if contained:                                   # 2) '방향제(일반용)'처럼 품목 이름이 들어 있는 경우
        return max(contained, key=lambda p: len(p[1]))
    return None, None


# ─────────────────────────────── 스캔본 (이미지 PDF) ───────────────────────────────
# 스캔본은 글자가 없어서 AI(이미지 읽기)로 읽습니다. 보내기 전에 여기서
#   1) 페이지를 그림으로 바꾸고  2) 기울기를 바로잡고  3) 필요한 부분만 잘라 냅니다.
# 자르는 기준은 우리가 나눠 주는 한글 양식의 표 선 위치입니다.
#   - 확인신청서: '신청 제품 정보' 표의 아래에서 2~5번째 줄 → 제조·수입/품목, 제품명/용도, 제형/중량 세 줄만
#                 (신청인·수탁자·연락처, 제조국·제조회사, 신고번호, 서명은 빠짐)
#   - 성분명세서: 표 제목부터 마지막 성분 줄까지 → 서명란(상호·대표자)·첨부서류·작성방법은 빠짐
# 표 선을 못 찾으면 양식 기준 비율로 자르고, 화면에서 범위를 직접 고칠 수 있게 합니다.

SCAN_DPI = 200           # 그림으로 바꿀 해상도 (작은 글씨도 읽히도록)
SCAN_MAX_SIDE = 2000     # 보낼 그림의 긴 변 최대 픽셀
SCAN_MAX_PAGES = 5       # 한 번에 보낼 수 있는 쪽 수
DARK = 200               # 이 값보다 어두운 점을 '선·글자'로 봄 (0=검정, 255=흰색)

# 표 선을 못 찾았을 때 쓰는 기본 범위 (쪽 높이 대비 %, 한글 양식 기준)
FALLBACK_RANGE = {"application": (52.0, 68.0), "composition": (8.0, 50.0)}


def page_count(data):
    import pypdfium2 as pdfium
    return len(pdfium.PdfDocument(data))


def render_page(data, index, dpi=SCAN_DPI):
    """PDF 한 쪽 → 회색조 그림 (PIL Image)"""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(data)
    return doc[index].render(scale=dpi / 72).to_pil().convert("L")


def _deskew(img):
    """스캔할 때 생긴 기울기(±3도)를 찾아 바로잡습니다. 가로선이 가장 또렷해지는 각도를 고름."""
    import numpy as np
    from PIL import Image
    small = img.resize((max(1, img.width // 3), max(1, img.height // 3)))
    best_angle, best_score = 0.0, -1.0
    for angle in np.arange(-3.0, 3.01, 0.1):
        dark = np.asarray(small.rotate(angle, resample=Image.BILINEAR, fillcolor=255)) < DARK
        profile = dark.sum(axis=1).astype(float)
        score = float((np.diff(profile) ** 2).sum())
        if score > best_score:
            best_angle, best_score = float(angle), score
    if abs(best_angle) < 0.05:
        return img
    return img.rotate(best_angle, resample=Image.BICUBIC, fillcolor=255)


def _longest_runs(mask):
    """각 행에서 가장 길게 이어진 True 길이"""
    import numpy as np
    padded = np.pad(mask, ((0, 0), (1, 1))).astype(np.int8)
    change = np.diff(padded, axis=1)
    starts, ends = np.argwhere(change == 1), np.argwhere(change == -1)
    result = np.zeros(mask.shape[0])
    if len(starts):
        np.maximum.at(result, starts[:, 0], ends[:, 1] - starts[:, 1])
    return result


def _group(positions, gap):
    """가까이 붙은 위치들을 한 묶음(선 하나)으로"""
    groups = []
    for p in positions:
        if groups and p - groups[-1][-1] <= gap:
            groups[-1].append(p)
        else:
            groups.append([int(p)])
    return groups


def _horizontal_lines(dark):
    """긴 가로선(쪽 너비의 40% 이상 끊김 없이 이어진 선)의 y 위치 목록"""
    import numpy as np
    h, w = dark.shape
    rows = np.where(_longest_runs(dark) >= 0.4 * w)[0]
    lines = [int(np.mean(g)) for g in _group(rows, 3)]
    merged = []                                   # 겹선(두 줄 선)은 하나로
    for y in lines:
        if merged and y - merged[-1] < 0.008 * h:
            continue
        merged.append(y)
    return merged


def _vertical_lines(dark):
    """긴 세로선(쪽 높이의 6% 이상)의 x 위치 목록"""
    import numpy as np
    h, _ = dark.shape
    cols = np.where(_longest_runs(dark.T) >= 0.06 * h)[0]
    return [int(np.mean(g)) for g in _group(cols, 3)]


def _application_box(dark):
    """확인신청서: 표 아래쪽에서 거꾸로 세어 '제조·수입 ~ 제형' 세 줄을 찾습니다. 못 찾으면 None"""
    h, w = dark.shape
    lines = [y for y in _horizontal_lines(dark) if y < 0.88 * h]   # 쪽 맨 아래 꼬리말 선은 뺌
    if len(lines) < 6:
        return None
    top, bottom = lines[-6], lines[-3]           # 표 맨 아래선 기준: -6 ~ -3 사이 세 줄
    gaps = [lines[i + 1] - lines[i] for i in range(len(lines) - 6, len(lines) - 3)]
    if not all(0.025 * h <= g <= 0.08 * h for g in gaps):
        return None                              # 줄 간격이 양식과 다르면 믿지 않음
    return (top - 6, bottom - 2)                 # 아래 칸(제조국명) 글자가 들어오지 않게 선 바로 위까지


def _composition_box(dark):
    """성분명세서: 세로 칸막이가 2개 이상 지나가는 구간(머리글~성분 줄)을 찾습니다. 못 찾으면 None
    서명란·첨부서류 줄은 칸막이가 0~1개라 자연히 빠집니다."""
    import numpy as np
    h, w = dark.shape
    xs = _vertical_lines(dark)
    if len(xs) < 4:
        return None
    inner = xs[1:-1]                             # 표 바깥 테두리(맨 왼쪽·오른쪽)는 뺌
    counts = np.zeros(h, dtype=int)
    for x in inner:
        counts += dark[:, max(0, x - 3):x + 4].any(axis=1)
    rows = np.where(counts >= 2)[0]
    if not len(rows):
        return None
    block = max(_group(rows, 8), key=len)        # 가장 긴 연속 구간 = 성분 표 본문
    start, end = block[0], block[-1]
    if end - start < 0.05 * h:
        return None
    return (max(0, int(start - 0.09 * h)), end + 4)   # 위쪽은 표 제목까지 포함


def scan_pieces(data, kind, pages=None, manual=None):
    """스캔본에서 AI로 보낼 그림 조각을 만듭니다.
    kind   : 'application'(신청서) / 'composition'(성분명세서)
    pages  : 보낼 쪽 번호 목록 (0부터). 없으면 신청서는 1쪽, 성분명세서는 앞쪽 5쪽
    manual : {쪽 번호: (위 %, 아래 %)} — 화면에서 범위를 직접 고친 경우
    → [{"page": 쪽, "image": 잘라 낸 그림, "range": (위 %, 아래 %), "auto": 표 선으로 찾았는지}]"""
    import numpy as np
    total = page_count(data)
    if pages is None:
        pages = [0] if kind == "application" else list(range(min(total, SCAN_MAX_PAGES)))
    pages = [p for p in pages if 0 <= p < total][:SCAN_MAX_PAGES]
    pieces = []
    for p in pages:
        img = _deskew(render_page(data, p))
        h = img.height
        if manual and p in manual:
            top_pct, bottom_pct = manual[p]
            auto = False
        else:
            dark = np.asarray(img) < DARK
            box = _application_box(dark) if kind == "application" else _composition_box(dark)
            auto = box is not None
            if box is None:
                top_pct, bottom_pct = FALLBACK_RANGE[kind]
            else:
                top_pct, bottom_pct = box[0] / h * 100, box[1] / h * 100
        top, bottom = int(h * top_pct / 100), int(h * bottom_pct / 100)
        piece = img.crop((0, max(0, top), img.width, min(h, bottom)))
        pieces.append({"page": p, "image": piece, "range": (round(float(top_pct), 1), round(float(bottom_pct), 1)),
                       "auto": auto})
    return pieces


def to_jpeg(img):
    """보낼 그림을 JPEG 바이트로 (긴 변 SCAN_MAX_SIDE 이하로 줄임)"""
    img = img.copy()
    img.thumbnail((SCAN_MAX_SIDE, SCAN_MAX_SIDE))
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()
