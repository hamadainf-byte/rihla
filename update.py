"""تحديث التطبيق: مقارنة الإصدار، اختيار ملف APK المناسب لمعمارية الهاتف، وفحص الإصدار الأحدث.

أندرويد لا يسمح بتثبيت APK بصمت من تطبيق عادي؛ لذلك الضغط على إشعار التحديث يفتح رابط التنزيل
المباشر، وبعد انتهاء التنزيل يضغط المستخدم على الملف ويؤكد «تحديث» من نافذة النظام.
"""
import datetime
import json
import platform
import re
import urllib.parse
import urllib.request

import time

from config import APP_VERSION, UPDATE_APK_URL, UPDATE_INFO_URL, UPDATE_INFO_URL_FALLBACK

last_error = ""


def parse(version):
    """«0.7.10» ← (0, 7, 10). أي نص بلا أرقام يصير (0,)."""
    nums = re.findall(r"\d+", str(version or ""))
    return tuple(int(x) for x in nums[:4]) or (0,)


def is_newer(remote, local=APP_VERSION):
    a, b = parse(remote), parse(local)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def abi(machine=None):
    """معمارية الهاتف الحالية كما تسمّيها ملفات APK."""
    m = (machine or platform.machine() or "").lower()
    if m in ("aarch64", "arm64", "arm64-v8a"):
        return "arm64-v8a"
    if m.startswith("arm"):
        return "armeabi-v7a"
    if m in ("x86_64", "amd64"):
        return "x86_64"
    return "arm64-v8a"


def apk_url(info=None, machine=None):
    """رابط ملف APK المناسب: من version.json إن ذكره لهذه المعمارية، وإلا من القالب في config."""
    a = abi(machine)
    table = (info or {}).get("apk")
    if isinstance(table, dict) and table.get(a):
        return table[a]
    return UPDATE_APK_URL.format(abi=a)


def _get_json(url, timeout):
    if "github.io" in url:  # يتجاوز ذاكرة GitHub Pages المؤقتة (نحو 10 دقائق)
        url += ("&" if "?" in url else "?") + "v=%d" % int(time.time())
    req = urllib.request.Request(url, headers={"User-Agent": "rihla-app", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8-sig"))
    if not isinstance(data, dict) or "version" not in data:
        raise ValueError("version.json لا يحتوي الحقل version")
    return data


def fetch_info(timeout=6):
    """يجرّب المصادر بالترتيب (Pages ثم Releases) ويرجع أول نجاح؛ وإن فشلت كلها يرفع آخر خطأ."""
    err = None
    for url in (UPDATE_INFO_URL, UPDATE_INFO_URL_FALLBACK):
        if not url:
            continue
        try:
            return _get_json(url, timeout)
        except Exception as e:  # noqa: BLE001
            err = e
    raise err or ValueError("لا يوجد مصدر لفحص التحديث")


def check(timeout=6, fetcher=None):
    """يرجع معلومات الإصدار الأحدث إن وُجد (dict فيه version وnotes وapk_url)، وإلا None. لا يرفع أخطاء."""
    global last_error
    last_error = ""
    try:
        info = (fetcher or fetch_info)(timeout)
        if not is_newer(info.get("version")):
            return None
        return {
            "version": str(info["version"]),
            "notes": str(info.get("notes") or ""),
            "apk_url": apk_url(info),
        }
    except Exception as e:  # noqa: BLE001  (لا إنترنت/لا إصدار بعد: نتجاهل بصمت)
        last_error = "%s: %s" % (type(e).__name__, e)
        return None


def notification(info, today=None):
    """إشعار تحديث اصطناعي يظهر أول القائمة في شاشة الإشعارات."""
    return {
        "id": "update-%s" % info["version"],
        "title": "تحديث جديد للتطبيق (%s)" % info["version"],
        "body": info.get("notes") or "اضغط هنا لتنزيل التحديث",
        "date": (today or datetime.date.today()).isoformat(),
        "update": True,
    }


_DRIVE_HOSTS = ("drive.google.com", "docs.google.com", "drive.usercontent.google.com")


def is_update_notice(n):
    """هل هذا إشعار «تحديث التطبيق»؟ فنتجاهل رابطه (غالبًا Drive قديم) ونفتح رابط GitHub المباشر.

    يُعدّ تحديثًا إن: فيه "update": true أو "type": "update"، أو رابطه من Google Drive
    ونصه يذكر «تحديث» و«تطبيق» معًا (فلا يختلط مع «تحديث ملف الرياضيات»).
    """
    if not isinstance(n, dict):
        return False
    if n.get("update") or n.get("type") == "update":
        return True
    host = urllib.parse.urlparse(str(n.get("url") or "")).netloc.lower()
    text = "%s %s" % (n.get("title") or "", n.get("body") or "")
    return host.endswith(_DRIVE_HOSTS) and "تحديث" in text and "تطبيق" in text
