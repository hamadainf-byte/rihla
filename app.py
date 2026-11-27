"""متحكّم التطبيق: الحالة والتنقل بين الشاشات والروابط."""
import datetime
import json
import threading
import time
import urllib.parse

import flet as ft

import catalog
import greeting
import storage
import ui
import update
from config import BG, DEBUG_BACK, KIDS_URL, TEACHER_WHATSAPP, YEARS


def spawn(page, fn):
    """يشغّل دالة في خيط مستقل (متوافق مع Flet 0.2x و1.x)."""
    runner = getattr(page, "run_thread", None)
    if runner is not None:
        try:
            runner(fn)
            return
        except Exception:
            pass
    threading.Thread(target=fn, daemon=True).start()


class App:
    def __init__(self, page):
        self.page = page
        self.catalog = catalog.DEFAULT_CATALOG
        self.source = "default"
        self.error = ""
        stored_year = storage.get("year")
        self.year = stored_year if isinstance(stored_year, str) else ""
        self.last_open = storage.get("last_open")  # آخر يوم فُتح فيه التطبيق قبل هذه الجلسة
        storage.put("last_open", datetime.date.today().isoformat())
        self._back = None  # ما يفعله زر الرجوع في الهاتف للشاشة الحالية (None = الخروج من التطبيق)
        self._n = 0
        # زر الرجوع في أندرويد يصل إلى هنا عبر مكدّس الشاشات (page.views)
        try:
            page.on_view_pop = self._view_pop
        except Exception:
            pass
        # يُضبط عند انتهاء جلب المحتوى (نجح أو فشل): شاشة البداية تنتظره
        self.ready = threading.Event()
        self.update = None          # معلومات الإصدار الأحدث إن وُجد (يملؤه _check_update)
        self.current = None         # اسم الشاشة الحالية إن لزم (مثل "notifications")
        self._last_refresh = time.time()
        self._kids = None            # بطاقة الأطفال الظاهرة الآن (هي وحدها تُحرَّك)
        self._kids_pending = None    # بطاقة بُنيت للشاشة القادمة ولم تُعرض بعد
        self._tick_n = 0
        self._ticker_started = False
        threading.Thread(target=self._load_catalog, daemon=True).start()
        threading.Thread(target=self._check_update, daemon=True).start()

    def _load_catalog(self):
        try:
            self.catalog, self.source = catalog.fetch()
            self.error = catalog.last_error
        finally:
            self.ready.set()

    def _check_update(self):
        self.update = update.check()

    def refresh_catalog(self, force=False, rerender=None):
        """يجلب الفهرس من جديد في الخلفية (ملفات وامتحانات وإشعارات جديدة بلا إعادة تثبيت).
        لا يزيد عن مرة كل 60 ثانية إلا عند force. rerender: دالة تُستدعى إن تغيّر المحتوى فعلًا."""
        if not force and time.time() - self._last_refresh < 60:
            return
        self._last_refresh = time.time()

        def work():
            try:
                new, source = catalog.fetch()
                if source != "online":
                    return
                if json.dumps(new, sort_keys=True) != json.dumps(self.catalog, sort_keys=True):
                    self.catalog, self.source = new, source
                    if rerender:
                        rerender()
            except Exception as ex:  # noqa: BLE001
                print("[catalog] تعذّر التحديث الخلفي:", ex)

        spawn(self.page, work)

    def start_update(self):
        """يفتح رابط تنزيل الـAPK المباشر؛ بعد التنزيل يضغط المستخدم على الملف ويؤكد التثبيت."""
        # لو لم يُكتشف إصدار أحدث (أو تعذّر الفحص) نفتح رابط آخر إصدار منشور لمعمارية هذا الهاتف
        info = self.update or {"apk_url": update.apk_url({})}
        self.open_url(info["apk_url"])
        self._toast("يُنزَّل التحديث الآن. عند انتهائه افتح الملف واضغط «تحديث».")

    # ---------- شريط الأسفل وبطاقة الأطفال المتحركة ----------
    def bottom_bar(self):
        """الشريط السفلي: الرئيسية + بطاقة «أقل من 5 سنوات» المتحركة + اسأل المعلم."""
        card = ui.KidsCard(on_tap=self.kids_tap, updater=lambda: self.page.update())
        self._kids_pending = card
        return ui.bottom_bar(self.go_year, self.ask_teacher, middle=card.control)

    def kids_tap(self, card):
        spawn(self.page, card.pop)  # قفزة اللمس في خيط حتى لا تجمّد الواجهة
        if KIDS_URL:
            self.open_url(KIDS_URL)
        else:
            self.go_kids()

    def go_kids(self, e=None):
        from screens import kids

        kids.show(self)

    def _tick_once(self):
        card = self._kids
        if card is None:
            return
        self._tick_n += 1
        try:
            card.tick(self._tick_n)
        except Exception as ex:  # noqa: BLE001  (الحركة تجميلية: لا تُسقط التطبيق)
            print("[kids] تعذّرت الحركة:", type(ex).__name__, ex)

    def _tick_loop(self):
        while True:
            time.sleep(1.2)
            self._tick_once()

    def _start_ticker(self):
        if not self._ticker_started:
            self._ticker_started = True
            spawn(self.page, self._tick_loop)

    def _fill_root(self, screen):
        try:
            self.page.clean()
        except AttributeError:
            self.page.controls.clear()
        self.page.add(screen)

    def _toast(self, text):
        """رسالة صغيرة للتشخيص (تعمل مع Flet 1.x والقديم)."""
        try:
            self.page.show_dialog(ft.SnackBar(ft.Text(text)))
        except Exception:
            try:
                self.page.snack_bar = ft.SnackBar(ft.Text(text))
                self.page.snack_bar.open = True
                self.page.update()
            except Exception:
                pass

    def _make_view(self, screen):
        self._n += 1
        route = "/v%d" % self._n
        try:
            return ft.View(route=route, controls=[screen], padding=0, bgcolor=BG)
        except TypeError:
            try:
                return ft.View(route=route, controls=[screen], padding=0)
            except TypeError:
                return ft.View(route=route, controls=[screen])

    def show(self, screen, back=None):
        """يعرض شاشة. back: دالة بلا معاملات يستدعيها زر الرجوع في الهاتف.
        بدون back تكون الشاشة جذرًا فيخرج منها زر الرجوع من التطبيق كالمعتاد."""
        self._back = back
        self.current = None
        # البطاقة التي بُنيت مع هذه الشاشة تصير هي المتحركة (أو None إن لم يكن فيها شريط أطفال)
        self._kids, self._kids_pending = self._kids_pending, None
        self._start_ticker()
        views = getattr(self.page, "views", None)
        try:
            if views is None or len(views) < 1:
                raise RuntimeError("page.views غير متاح في هذا الإصدار")
            del views[1:]  # نُبقي العرض الجذر دائمًا
            if back is None:
                self._fill_root(screen)
            else:
                # عرض ثانٍ فوق الجذر: ليلتقط نظام أندرويد زر الرجوع ويرسله إلى on_view_pop
                views.append(self._make_view(screen))
            self.page.update()
            return
        except Exception as ex:
            err = "%s: %s" % (type(ex).__name__, ex)
            print("[nav] تعذّر استعمال مكدّس الشاشات:", err)
            try:
                if views is not None:
                    del views[1:]
            except Exception:
                pass
            self._fill_root(screen)  # السلوك القديم: يعمل التطبيق لكن زر الرجوع يخرج منه
            self.page.update()
            if DEBUG_BACK and back is not None:
                self._toast("زر الرجوع غير مفعّل: " + err)

    def _view_pop(self, e=None):
        """زر الرجوع في الهاتف: نفس فعل سهم الرجوع في الشاشة الحالية."""
        back = self._back
        if back is not None:
            back()

    def _url_launcher(self):
        """UrlLauncher خدمة (Service) في Flet 1.x: تُنشأ مرة واحدة وتُسجَّل في page.services."""
        factory = getattr(ft, "UrlLauncher", None)
        if factory is None:
            return None
        svc = getattr(self, "_launcher", None)
        if svc is None:
            svc = factory()
            try:
                self.page.services.append(svc)
                self.page.update()
            except Exception as ex:  # noqa: BLE001
                print("[open_url] تعذّر تسجيل UrlLauncher:", type(ex).__name__, ex)
            self._launcher = svc
        return svc

    def open_url(self, url):
        if not url:
            return
        svc = self._url_launcher()
        if svc is None:  # Flet 0.2x
            self.page.launch_url(url)
            return

        async def _launch():
            try:
                await svc.launch_url(url)
            except Exception as ex:  # noqa: BLE001
                print("[open_url] فشل فتح الرابط:", type(ex).__name__, ex)
                self._toast("تعذّر فتح الرابط. تأكد من وجود متصفح على الهاتف.")

        self.page.run_task(_launch)

    def ask_teacher(self, e=None):
        if not TEACHER_WHATSAPP:
            return
        year_name = YEARS.get(self.year, "") if isinstance(self.year, str) else ""
        msg = "السلام عليكم أستاذ، أحتاج مساعدة (%s)" % year_name
        self.open_url("https://wa.me/%s?text=%s" % (TEACHER_WHATSAPP, urllib.parse.quote(msg)))

    # ---------- الإشعارات ----------
    def notifications(self):
        """إشعارات الصف الحالي (أو العامة)، الأحدث أولًا."""
        out = []
        for n in self.catalog.get("notifications") or []:
            y = n.get("year")
            if not y or y == self.year:
                out.append(n)
        out = sorted(out, key=lambda n: n.get("date", ""), reverse=True)
        if self.update:  # إشعار التحديث دائمًا أول القائمة
            out.insert(0, update.notification(self.update))
        return out

    def _seen(self):
        return set(storage.get("seen_notifications", []) or [])

    def is_unread(self, n):
        return n.get("id") not in self._seen()

    def unread_count(self):
        seen = self._seen()
        return sum(1 for n in self.notifications() if n.get("id") not in seen)

    def mark_seen(self, nid):
        if nid:
            seen = self._seen()
            seen.add(nid)
            storage.put("seen_notifications", sorted(seen))

    def go_notifications(self, e=None):
        from screens import notifications

        notifications.show(self)
        # فتح الإشعارات فرصة لجلب جديد المحتوى؛ إن تغيّر والمستخدم ما زال هنا نعيد رسم الشاشة
        self.refresh_catalog(rerender=lambda: notifications.show(self) if self.current == "notifications" else None)

    def open_notification(self, n):
        """يفتح الإشعار: رابط خارجي أو القسم المطلوب داخل التطبيق."""
        self.mark_seen(n.get("id"))
        target = n.get("target")
        if update.is_update_notice(n):
            self.start_update()   # دائمًا رابط GitHub المباشر، ولو كان في الإشعار رابط Drive
            self.go_notifications()
        elif n.get("url"):
            self.open_url(n["url"])
            self.go_notifications()
        elif target:
            from screens import subject_page

            subject_page.open_target(self, target)
        else:
            self.go_notifications()

    def set_year(self, year):
        self.year = year
        storage.put("year", year)

    # ---------- غلاف الدفتر: اسم التلميذ ولون غلافه (يُحفظان على الهاتف فقط) ----------
    @property
    def name(self):
        return (storage.get("name") or "").strip()

    @property
    def cover_color(self):
        return storage.get("cover_color")

    def save_identity(self, name, color, first_run=False):
        storage.put("name", (name or "").strip())
        storage.put("cover_color", color)
        storage.put("cover_done", True)
        storage.put("greet", {})  # تحية اليوم تُعاد بالاسم الجديد
        if first_run and self.year not in YEARS:
            storage.put("first_page_pending", True)  # تلميذ جديد فعلًا: «هذه أول صفحة في دفترك»

    def greeting_today(self):
        """(العنوان، السطر الثاني). ثابتة خلال اليوم الواحد حتى لا تبدو آلية."""
        name = self.name
        now = datetime.datetime.now()
        today = now.date().isoformat()
        if storage.get("first_page_pending"):
            # أول صفحة: تبقى هي تحية هذا اليوم كله (حتى عند الرجوع من مادة)، وغدًا تبدأ التحيات العادية
            storage.put("first_page_pending", False)
            head, sub = greeting.first(name)
            storage.put("greet", {"day": today, "name": name, "head": head, "sub": sub})
            return head, sub
        cache = storage.get("greet") or {}
        if cache.get("day") == today and cache.get("name") == name:
            return cache["head"], cache["sub"]
        exam = greeting.exam_active(self.catalog, now.date())
        head, sub = greeting.pick(name, now, self.last_open, exam)
        storage.put("greet", {"day": today, "name": name, "head": head, "sub": sub})
        return head, sub

    # التنقل: الشاشات تُستورد عند الحاجة لتفادي الاستيراد الدائري
    def start(self, e=None):
        if not storage.get("cover_done"):
            self.go_cover()  # أول تشغيل: يكتب التلميذ اسمه على الغلاف
        elif self.year in YEARS:
            self.go_subjects()
        else:
            self.go_year()

    def go_cover(self, e=None, edit=False):
        from screens import cover

        cover.show(self, edit)

    def go_intro(self, e=None):
        from screens import intro

        intro.show(self)

    def go_year(self, e=None, stage=None):
        from screens import year

        year.show(self, stage)

    def go_subjects(self, e=None):
        from screens import subjects

        subjects.show(self)
        self.refresh_catalog()

    def go_subject(self, subject_id):
        from screens import subject_page

        subject_page.show(self, subject_id)
