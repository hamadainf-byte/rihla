"""جلب الفهرس: الإنترنت أولًا، ثم النسخة المحفوظة، ثم الفهرس المدمج."""
import json
import re
import time
import urllib.request

import storage
from config import CATALOG_URL, EXAM_RANGES

_PLACEHOLDER = [{"title": "[عنوان الدرس]"} for _ in range(3)]

DEFAULT_CATALOG = {
    "version": 2,
    "subjects": [
        {"id": "math", "years": {"m4": {"lessons": _PLACEHOLDER, "summaries": [], "exams": []}}},
    ],
    "notifications": [],
}

_YEAR_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")


last_error = ""


LAST = {"source": "default", "error": ""}


def _download(url, timeout):
    # معامل زمني في الرابط يتجاوز ذاكرة GitHub Pages المؤقتة (نحو 10 دقائق)
    sep = "&" if "?" in url else "?"
    req = urllib.request.Request(
        "%s%sv=%d" % (url, sep, int(time.time())),
        headers={"User-Agent": "rihla-app", "Cache-Control": "no-cache"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8-sig")
    if raw.lstrip().startswith("<"):
        raise ValueError("الرابط يعيد صفحة HTML وليس ملف JSON؛ استعمل رابط GitHub Pages")
    data = json.loads(raw)
    if not isinstance(data, dict) or "subjects" not in data:
        raise ValueError("الملف ليس فهرسًا صحيحًا (لا يحتوي subjects)")
    return data


def fetch(timeout=8):
    """يرجع (الفهرس، المصدر) والمصدر: online أو cached أو default."""
    LAST["error"] = ""
    if CATALOG_URL:
        try:
            data = _download(CATALOG_URL, timeout)
            storage.save("catalog.json", {"url": CATALOG_URL, "data": data})
            LAST["source"] = "online"
            return data, "online"
        except Exception as e:
            LAST["error"] = "%s: %s" % (type(e).__name__, e)
            print("[catalog] فشل جلب الفهرس:", LAST["error"])
    # النسخة المحفوظة لا تُستعمل إلا إذا كانت من الرابط الحالي نفسه
    cached = storage.load("catalog.json")
    if isinstance(cached, dict) and cached.get("url") == CATALOG_URL and cached.get("data"):
        LAST["source"] = "cached"
        return cached["data"], "cached"
    LAST["source"] = "default"
    return DEFAULT_CATALOG, "default"


def status_text():
    """سطر تشخيصي يبيّن مصدر الفهرس وسبب أي فشل."""
    if LAST["source"] == "online":
        return "الفهرس: من الإنترنت ✓"
    kind = "محفوظة" if LAST["source"] == "cached" else "مدمجة"
    msg = "الفهرس: نسخة %s (لم يُجلب من الإنترنت)" % kind
    if LAST["error"]:
        msg += " | السبب: " + LAST["error"]
    return msg


def year_content(subject, year):
    """دروس وملخصات وامتحانات مادة ما لصف ما (قوائم فارغة إن لم توجد)."""
    data = (subject.get("years") or {}).get(str(year)) or {}
    return {k: data.get(k) or [] for k in ("lessons", "summaries", "exams")}


def find_subject(catalog, subject_id):
    for s in catalog.get("subjects", []):
        if s.get("id") == subject_id:
            return s
    return {"id": subject_id}


def entry_year(item):
    """سنة العنصر: من الحقل year، أو من العنوان، أو من الرابط."""
    y = item.get("year")
    if isinstance(y, int):
        return y
    for text in (item.get("title"), item.get("url"), item.get("pdf")):
        m = _YEAR_RE.search(text or "")
        if m:
            return int(m.group(1))
    return None


def range_key(year):
    """مفتاح نطاق الامتحانات لسنة ما (r2020 أو r2010 أو before)."""
    for key, _title, lo, hi in EXAM_RANGES:
        if lo <= year <= hi:
            return key
    return "none"


def abs_url(url):
    """الروابط داخل الفهرس نسبية (content/...): نكمّلها من مجلد الفهرس نفسه.
    فلا يتعطل شيء لو غيّرت اسم المستودع، ولا يحدث 404 بسبب عنوان خاطئ."""
    if not url or url.startswith(("http://", "https://")):
        return url
    base = CATALOG_URL.rsplit("/", 1)[0] if CATALOG_URL else ""
    return (base + "/" + url.lstrip("/")) if base else url
