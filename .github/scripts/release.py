#!/usr/bin/env python3
"""إصدار نسخة جديدة من التطبيق بأمر واحد (من جذر مشروع rihla، وليس rihla-data).

    python .github/scripts/release.py 0.7.4 "ما الجديد في هذه النسخة"           # يجهّز ويفحص فقط
    python .github/scripts/release.py 0.7.4 "ما الجديد في هذه النسخة" --push    # ويرفع أيضًا (يبدأ البناء)

ما يفعله: يرفع الرقم في config.py وpyproject.toml معًا، ويكتب release_notes.txt، ويشغّل الفحصين
(preflight وsmoke_test)، وإن فشل أي فحص يعيد كل الملفات كما كانت. ثم (مع --push) commit وpush.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / ".github" / "scripts"
VER = re.compile(r"^\d+\.\d+\.\d+$")


def parse(v):
    return tuple(int(x) for x in v.split("."))


def current_version():
    m = re.search(r'^APP_VERSION\s*=\s*"([^"]*)"', (ROOT / "config.py").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "0.0.0"


def run(cmd):
    return subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")


def fail(msg):
    print("❌", msg)
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("version", help="الرقم الجديد مثل 0.7.5")
    ap.add_argument("notes", help="ما الجديد (يظهر للمستخدم في إشعار التحديث)")
    ap.add_argument("--push", action="store_true", help="commit ثم push (يبدأ البناء السحابي)")
    ap.add_argument("--any-remote", action="store_true", help="لا تتحقق أن المستودع rihla-app")
    a = ap.parse_args(argv)

    if not VER.match(a.version):
        return fail("الرقم يجب أن يكون بصيغة 1.2.3 (المُدخَل: %r)" % a.version)
    old = current_version()
    if parse(a.version) <= parse(old):
        return fail("الرقم الجديد %s ليس أكبر من الحالي %s: بهذا لن يظهر تحديث لأحد." % (a.version, old))
    notes = a.notes.strip()
    if not notes:
        return fail("اكتب ما الجديد (المعامل الثاني).")

    if a.push:
        r = run(["git", "remote", "get-url", "origin"])
        remote = r.stdout.strip()
        if r.returncode != 0:
            return fail("هذا المجلد غير مرتبط بمستودع GitHub (لا origin).")
        if "rihla-app" not in remote and not a.any_remote:
            return fail("المستودع المرتبط هو %s وليس rihla-app. صحّحه أو استعمل --any-remote." % remote)

    files = {n: (ROOT / n).read_text(encoding="utf-8") for n in ("config.py", "pyproject.toml", "release_notes.txt")
             if (ROOT / n).is_file()}

    def restore():
        for n, txt in files.items():
            (ROOT / n).write_text(txt, encoding="utf-8")

    print("إصدار %s ← %s" % (old, a.version))
    cfg = re.sub(r'^(APP_VERSION\s*=\s*")[^"]*(")', r"\g<1>%s\g<2>" % a.version, files["config.py"], count=1, flags=re.M)
    pyp = re.sub(r'^(version\s*=\s*")[^"]*(")', r"\g<1>%s\g<2>" % a.version, files["pyproject.toml"], count=1, flags=re.M)
    (ROOT / "config.py").write_text(cfg, encoding="utf-8")
    (ROOT / "pyproject.toml").write_text(pyp, encoding="utf-8")
    (ROOT / "release_notes.txt").write_text(notes + "\n", encoding="utf-8")

    for name in ("preflight.py", "smoke_test.py"):
        print("  تشغيل %s …" % name)
        r = run([sys.executable, str(SCRIPTS / name)])
        if r.returncode != 0:
            restore()
            print((r.stdout or "")[-1500:])
            return fail("فشل %s فأُعيدت الملفات كما كانت. أصلح الخطأ أعلاه ثم أعد." % name)
    print("  ✅ الفحصان نجحا؛ الإصدار الجديد %s في config.py وpyproject.toml وrelease_notes.txt" % a.version)

    if not a.push:
        print("\nالخطوة التالية (ارفع وابدأ البناء):")
        print('  git add .\n  git commit -m "v%s"\n  git push' % a.version)
        return 0
    for cmd in (["git", "add", "-A"], ["git", "commit", "-q", "-m", "v%s" % a.version], ["git", "push", "-u", "origin", "HEAD"]):
        r = run(cmd)
        if r.returncode != 0:
            return fail("%s فشل:\n   %s" % (" ".join(cmd[:2]), (r.stderr or r.stdout).strip()[:400]))
    print("✅ رُفع v%s. تابع البناء في: GitHub ← rihla-app ← Actions" % a.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
