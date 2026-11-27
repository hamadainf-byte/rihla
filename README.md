# رحلة التعلّم (IQRA)

تطبيق Flet 1.x لأجهزة أندرويد.

## هيكل المشروع (لا تغيّره)
```
rihla/
├── main.py  app.py  catalog.py  config.py  greeting.py  storage.py  ui.py  update.py
├── pyproject.toml  requirements.txt  .gitignore
├── release_notes.txt   ← نص يظهر في إشعار التحديث
├── screens/        ← 8 ملفات: __init__ cover intro notifications subject_page subjects viewer year
├── assets/         ← الصور والصوت والخطوط (icon.png وsplash.png يحتاجهما flet build)
│   └── fonts/
└── .github/
    ├── workflows/build-apk.yml     ← البناء السحابي
    └── scripts/preflight.py, smoke_test.py   ← الفحوص (لا تدخل الـAPK)
```
> أخطر خطأ سابق: رفع الملفات إلى GitHub بالسحب والإفلات **سطّح** مجلد `screens`،
> فبُني تطبيق يتعطل عند التشغيل (شاشة سوداء). ارفع بـ `git push` وليس بالسحب.

## الفحوص (من جذر المشروع، بلا إنترنت)
```
python .github/scripts/preflight.py            # الهيكل والأصول والاستيراد والإعدادات
python .github/scripts/smoke_test.py           # يشغّل كل الشاشات ويضغط كل الأزرار
python .github/scripts/preflight.py --release  # قبل النشر: يرفض أعلام التجربة
```
ثم جرّب على Flet الحقيقي: `flet run main.py`

## قبل نشر التطبيق لغيرك
- `config.py`: `DEBUG_BACK = False` و`SHOW_SOURCE = False`
- `screens/intro.py`: `ALWAYS_FULL = False`

## الإعدادات (config.py)
- `CATALOG_URL`: رابط catalog.json على GitHub Pages (مستودع rihla-data).
- `TEACHER_WHATSAPP`: بصيغة دولية، أرقام فقط بلا + (مثل 213774411429).
- `FACEBOOK_URL`: رابط صفحتك.

## البناء
السحابي (الأساسي): كل `git push` إلى main يبني الـAPK، ويظهر في Actions ← Artifacts.
محليًا: `flet build apk --product "IQRA" --org "com.zineb" --project "rihla-taallum" --split-per-abi -v`

## الصوت
`flet-audio` مذكورة في requirements.txt وpyproject.toml. إن لم يظهر الصوت في الـAPK
جرّب إضافة `--include-packages flet_audio` إلى أمر البناء.

## إصدار تحديث جديد (أمر واحد)
من مجلد **rihla** (وليس rihla-data):
```
python .github/scripts/release.py 0.7.4 "ما الجديد في هذه النسخة" --push
```
يرفع الرقم في config.py وpyproject.toml معًا، ويكتب release_notes.txt، ويشغّل الفحصين (ويتراجع عن كل شيء إن فشلا)،
ثم commit وpush، فيبدأ البناء. بعد نجاحه يُنشر الإصدار آليًا (يلزم السر RELEASE_TOKEN) ويظهر للمستخدمين إشعار «تحديث جديد».
بدون `--push` يجهّز ويفحص فقط ويطبع أوامر git.

## ما الذي يحتاج بناء APK؟
| ما فعلته | يحتاج APK جديد؟ |
|---|---|
| إضافة امتحان/درس/ملخص/فيديو (مستودع **rihla-data**) | **لا** |
| تغيير كود التطبيق أو شكله (مستودع **rihla-app**) | **نعم** |
البناء يعمل فقط عند `git push` في مجلد **rihla** (التطبيق)، وليس عند الدفع في **rihla-data**.

## الإشعاران
- **«تحديث التطبيق»**: يظهر فقط حين يُنشر إصدار رقمه أكبر من المثبَّت (يُنشر آليًا مع كل بناء).
- **«تمت إضافة…»**: يُنشأ في rihla-data بالأمر `python add_content.py announce` بعد وضع الملفات.

## المحتوى (ملفات وامتحانات جديدة)
لا يحتاج تحديث APK: أضف الملفات إلى مستودع rihla-data وحدّث catalog.json،
فتظهر في التطبيق عند فتحه، أو عند فتح الإشعارات/المواد (حد أدنى 60 ثانية بين كل تحديثين).

## عارض الملفات
ملفات PDF تُفتح داخل التطبيق (screens/viewer.py) بإضافة flet-printing، وفي أعلاها زرّ طباعة وزرّ تنزيل.
الفيديو (يوتيوب) يبقى يُفتح خارجيًا. إن فشل بناء الـAPK بسبب flet-printing فاحذفها من
requirements.txt وpyproject.toml: يعمل التطبيق ويُفتح الملف خارجيًا بدل العرض الداخلي.

## بطاقة «أقل من 5 سنوات» (الشريط السفلي)
- الصورة: `assets/kids.png` (نحو 44 KB، بإطارها الأزرق وزواياها شفافة). لتغييرها استبدل الملف بصورة جديدة بالاسم نفسه.
- الحركة (طفو وتنفّس وميلان ونجوم تلمع وقفزة عند اللمس) في `ui.py` ← `KidsCard`، بنبضة واحدة كل 1.2 ثانية من `app.py` ← `_tick_loop`.
- ما يفتحه الضغط عليها: `KIDS_URL` في `config.py` (فارغ الآن: تقفز البطاقة فقط).
