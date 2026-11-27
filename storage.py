"""حفظ الإعدادات والفهرس في ملفات JSON داخل مجلد بيانات التطبيق."""
import json
import os


def _dir():
    base = os.getenv("FLET_APP_STORAGE_DATA") or os.path.join(
        os.path.expanduser("~"), ".rihla_taallum"
    )
    os.makedirs(base, exist_ok=True)
    return base


def load(name, default=None):
    try:
        with open(os.path.join(_dir(), name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(name, data):
    try:
        with open(os.path.join(_dir(), name), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


def get(key, default=None):
    return (load("settings.json", {}) or {}).get(key, default)


def put(key, value):
    data = load("settings.json", {}) or {}
    data[key] = value
    save("settings.json", data)
