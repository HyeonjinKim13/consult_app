"""mail_draft.py — ⑤ 상담 내용을 Outlook 메일로 만들기

하는 일
- 상담 요청 메일의 제목·본문(표 형태 HTML + 글자)을 만듭니다.
- 메일 파일(.eml)을 만듭니다. 첫 줄에 'X-Unsent: 1'을 넣어 Outlook이 '보낼 수 있는 새 메일'로 엽니다.
- Outlook 웹(Microsoft 365)에서 받는 사람·제목만 채운 새 메일을 여는 주소를 만듭니다. (보조 수단)

지키는 것
- 받는 사람 주소는 코드에 쓰지 않고 Streamlit Secrets 의 CONSULT_EMAIL 에서 가져옵니다.
- 메일은 사용자의 Outlook에서 사용자가 직접 보냅니다. 앱은 메일을 보내거나 저장하지 않습니다.
- 올린 PDF는 첨부하지 않습니다. (필요하면 사용자가 메일에 직접 첨부)
- 본문에는 적합/부적합 같은 판정 표현을 쓰지 않습니다.
"""
import os
from email.message import EmailMessage
from email.policy import SMTP
from html import escape
from pathlib import Path
from urllib.parse import quote

try:
    import tomllib            # 파이썬 3.11 이상
except ImportError:
    tomllib = None

import streamlit as st

APP_DIR = Path(__file__).parent
NO_REPLY_INFO = "이 메일 주소로 회신 부탁드립니다"
DISCLAIMER = "이 내용은 생활화학제품 사전상담 도구가 정리한 참고 정보이며, 적합 여부 판정이 아닙니다."
WEB_COMPOSE = "https://outlook.office.com/mail/deeplink/compose"


def consult_email():
    """받는 사람 주소 (Secrets → .streamlit/secrets.toml → 환경변수 순서). 없으면 빈 글자"""
    try:
        if "CONSULT_EMAIL" in st.secrets:
            return str(st.secrets["CONSULT_EMAIL"]).strip()
    except Exception:
        path = APP_DIR / ".streamlit" / "secrets.toml"
        if tomllib and path.exists():
            with open(path, "rb") as f:
                value = tomllib.load(f).get("CONSULT_EMAIL", "")
            if value:
                return str(value).strip()
    return os.environ.get("CONSULT_EMAIL", "").strip()


def contact_rows(contact):
    """연락처 줄들. contact = {"회사명", "이름", "회신 연락처"} (모두 선택 입력)"""
    company, name, reply = (contact.get(k, "").strip() for k in ("회사명", "이름", "회신 연락처"))
    rows = []
    if company:
        rows.append(("회사명", company))
    if name:
        rows.append(("이름", name))
    rows.append(("회신 연락처", reply or NO_REPLY_INFO))
    return rows


def subject(item, product_name, consult_title):
    parts = [item] + ([product_name] if product_name else []) + [consult_title]
    return "[사전상담 요청] " + " · ".join(parts)


def html_body(sections, notes):
    """표 형태 본문. sections = [(구역 제목 또는 None, [(항목, 내용), ...]), ...]"""
    cell = "border:1px solid #cfd8d4;padding:5px 9px;vertical-align:top"
    head = cell + ";background:#EAF1EE;text-align:left;white-space:nowrap;font-weight:bold;width:130px"
    parts = ["<div style=\"font-family:'맑은 고딕','Malgun Gothic',sans-serif;font-size:10pt;color:#10241F\">",
             "<p>안녕하세요. 생활화학제품 사전상담 도구에서 정리한 상담 요청을 보내 드립니다.</p>"]
    for title, rows in sections:
        if title:
            parts.append(f"<p style='margin:14px 0 4px;font-weight:bold;color:#0E7464'>{escape(title)}</p>")
        parts.append("<table style='border-collapse:collapse;width:620px'>")   # 표 너비를 맞춰 보기 좋게
        for label, value in rows:
            value_html = escape(str(value)).replace("\n", "<br>")
            parts.append(f"<tr><th style=\"{head}\">{escape(label)}</th><td style=\"{cell}\">{value_html}</td></tr>")
        parts.append("</table>")
    for note in notes:
        parts.append(f"<p style='color:#5b6b66;font-size:9pt;margin:6px 0'>※ {escape(note)}</p>")
    parts.append("<p>검토 부탁드립니다. 감사합니다.</p></div>")
    return "".join(parts)


def text_body(sections, notes):
    """글자 본문 (Outlook 웹·복사용)"""
    lines = ["안녕하세요. 생활화학제품 사전상담 도구에서 정리한 상담 요청을 보내 드립니다."]
    for title, rows in sections:
        if title:
            lines += ["", f"[{title}]"]
        for label, value in rows:              # 여러 줄 값은 둘째 줄부터 들여쓰기
            lines.append(f"- {label}: " + str(value).replace("\n", "\n    "))
    lines.append("")
    lines += [f"※ {note}" for note in notes]
    lines += ["", "검토 부탁드립니다. 감사합니다."]
    return "\n".join(lines)


def eml_bytes(to, subject_text, html, text):
    """Outlook이 '보낼 수 있는 새 메일'로 여는 메일 파일 (.eml)"""
    message = EmailMessage(policy=SMTP)
    message["X-Unsent"] = "1"                   # 첫 줄에 있어야 새 메일(초안)로 열림
    if to:
        message["To"] = to
    message["Subject"] = subject_text
    message.set_content(text, charset="utf-8")
    message.add_alternative(html, subtype="html", charset="utf-8")
    return bytes(message)


def web_url(to, subject_text):
    """Outlook 웹(Microsoft 365)에서 받는 사람·제목만 채운 새 메일을 여는 주소
    본문까지 넣으면 주소가 너무 길어져 로그인 단계에서 'AADSTS90015: 주소가 너무 김' 오류가 나므로
    본문은 넣지 않고, 화면의 복사 버튼으로 붙여 넣게 합니다."""
    params = [("to", to), ("subject", subject_text)]
    return WEB_COMPOSE + "?" + "&".join(f"{k}={quote(v, safe='')}" for k, v in params if v)


def file_name(item):
    safe = "".join(ch for ch in item if ch not in '\\/:*?"<>|').strip() or "제품"
    return f"사전상담요청_{safe}.eml"
