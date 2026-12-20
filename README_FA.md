<div align="center">

# Drop-Monitor

**یک مانیتور سیستم مینیمال با داک شدن روی لبه‌ی صفحه، برای دسکتاپ لینوکس**

Drop-Monitor بی‌سروصدا روی لبه‌ی راست صفحه‌ی شما به‌صورت یک هندل باریک می‌نشیند.
رویش هاور کنید، یک پنل تیره‌ی تمیز بیرون می‌آید با آمار زنده‌ی سیستم — و لحظه‌ای
که از آن فاصله بگیرید، دوباره به راه خودش برمی‌گردد.

`CPU` • `RAM` • `GPU` • `Network` • `Disk`

<br/>

![Platform](https://img.shields.io/badge/platform-Linux-1f6feb)
![UI](https://img.shields.io/badge/UI-GTK3-57d3c8)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![License](https://img.shields.io/badge/license-MIT-ffc56d)
![Status](https://img.shields.io/badge/status-alpha-8aa7ff)

[نصب](#-نصب) ·
[استفاده](#-استفاده) ·
[پیکربندی](#%EF%B8%8F-پیکربندی) ·
[English README](./README.md)

</div>

---

## فهرست

- [چیست؟](#-چیست)
- [نکات برجسته](#-نکات-برجسته)
- [رفتار رابط کاربری](#-رفتار-رابط-کاربری)
- [متغیرها](#-متغیرها)
- [پیش‌نیازها](#-پیش‌نیازها)
- [نصب](#-نصب)
- [استفاده](#-استفاده)
- [پیکربندی](#%EF%B8%8F-پیکربندی)
- [عیب‌یابی](#%EF%B8%8F-عیب‌یابی)
- [ساختار پروژه](#-ساختار-پروژه)
- [توسعه](#-توسعه)
- [نقشه راه](#-نقشه-راه)
- [مشارکت](#-مشارکت)
- [لایسنس](#-لایسنس)

## ✨ چیست؟

بیشتر مانیتورهای سیستم یا بخشی دائمی از صفحه را اشغال می‌کنند، یا یک پنجره‌ی
داشبورد بزرگ‌اند که باید بازشان کنید. Drop-Monitor راه سوم را می‌روید: **یک
پاپ‌آپ که روی لبه‌ی صفحه زندگی می‌کند.**

- **پیش‌فرض جمع** — فقط یک هندل باریک روی لبه‌ی راست دیده می‌شود.
- **باز شدن با هاور** — موس را روی هندل ببرید، پنل بیرون می‌آید.
- **تا وقتی نگاه می‌کنید باز می‌ماند** — تا وقتی موس روی پنل است، باز است.
  نه تایمری، نه پرشی.
- **با رفتن شما می‌رود** — ۰.۸ ثانیه بعد از خروج موس، برمی‌گردد.

عمداً کوچک است: یک پنجره، پنج گیج، بدون فایل پیکربندی، بدون دیمون، بدون آیکون سینی.

## 🎯 نکات برجسته

- **پاپ‌آپ داک‌شده روی لبه** — چسبیده به لبه‌ی راست مانیتور فعال.
- **انیمیشن لغزش نرم** در هر دو جهت.
- **ظاهر تیره و مینیمالِ فیکس** — پس‌زمینه مشکی، یک رنگ لهجه‌ای برای هر متغیر،
  گیج‌های دایره‌ای، ساعت در بالا.
- **متغیرهای زنده** از یک تایمر واحد: CPU، RAM، GPU، شبکه، دیسک.
- **هاور قابل‌اعتماد** — تصمیم باز/بسته شدن از مختصات pointer مربوط به X11
  گرفته می‌شود که هر ۸۰ میلی‌ثانیه نمونه‌برداری می‌شود؛ پس رویدادهای فریز‌شده یا
  مصنوعی GTK نمی‌توانند پنل را باز نگه دارند یا زود ببندندش.
- **استک سبک** — Python + GTK3 + Cairo + `psutil`. بدون Qt، بدون Electron،
  بدون سرویس پس‌زمینه.
- **هسته‌ی قابل‌تست** — سیاست hover منطق خالص است و ۲۶ تست واحد دارد که بدون
  نمایشگر اجرا می‌شوند.
- **نصب‌کننده‌ی چند-توزیعی** — دبیان، فدورا، آرچ، openSUSE و Alpine با یک
  اسکریپت، به‌علاوه دستورالعمل‌های پکیجینگ.

## 📸 رفتار رابط کاربری

| حالت | چه می‌بینید |
|---|---|
| جمع (پیش‌فرض) | یک هندل عمودی باریک روی لبه‌ی راست |
| هاور روی هندل/پنل | پنل به سمت چپ بیرون می‌آید |
| موس روی پنل | بدون محدودیت زمان باز می‌ماند |
| موس از پنل خارج | بعد از **۰.۸ ثانیه** جمع می‌شود |

جزئیات:

- پنل چسبیده به لبه‌ی راست؛ گوشه‌های چپ گرد هستند.
- فرمت ساعت `HH:MM:SS` (بدون نوار عنوان، بدون دکمه بستن).
- گیج‌ها زیر ساعت زیر هم چیده شده‌اند.
- **ظاهر baseline قفل است** و در دوره‌ی توسعه تغییر نمی‌کند — رنگ، فاصله و
  چیدمان فعلاً از طرف کاربر قابل تنظیم نیست.

> ظاهر فعلی عمداً به‌عنوان baseline ثابت نگه داشته می‌شود تا پروژه از مرحله
> توسعه عبور کند.

## 📊 متغیرها

| گیج | نشان می‌دهد | منبع |
|---|---|---|
| **CPU** | درصد مصرف + تعداد هسته‌های منطقی | `psutil.cpu_percent()` / `cpu_count()` |
| **RAM** | درصد مصرف + `used/total` | `psutil.virtual_memory()` |
| **GPU** | درصد مصرف + `used/total` حافظه، یا `N/A` | `nvidia-smi`، سپس sysfs مربوط به AMD |
| **Network** | سرعت `↓` دانلود و `↑` آپلود (گیج تقسیم‌شده) | تفاوت `psutil.net_io_counters()` |
| **Disk** | سرعت `R`/`W` + سطح فعالیت | تفاوت `psutil.disk_io_counters()` |

نکات:

- **GPU**: کارت NVIDIA از طریق `nvidia-smi` خوانده می‌شود؛ AMD به
  `/sys/class/drm/card*/device/gpu_busy_percent` برمی‌گردد (به‌همراه VRAM اگر
  در دسترس باشد). اگر هیچ‌کدام کار نکنند، گیج `N/A` نشان می‌دهد و پنل به کار
  خودش ادامه می‌دهد.
- گیج‌های **Network** و **Disk** از **مقیاس تطبیقی** استفاده می‌کنند: اوج
  مقیاس فوراً به حداکثر جدید می‌رسد و آرام پایین می‌آید، پس نوار هم خوانا می‌ماند
  هم سیستم بیکار باشد هم اشباع.

## 🧩 پیش‌نیازها

### سیستم

- جلسه‌ی دسکتاپ لینوکس (KDE، GNOME، Xfce، …)
- پایتون **۳.۱۰+**
- GTK3 + PyGObject
- `psutil` + `pycairo`
- `libX11` (برای پرس‌وجوی قابل‌اعتماد pointer و جای‌گذاری روی لبه)
- *اختیاری* — `nvidia-smi` برای آمار GPU مربوط به NVIDIA

### به‌صورت تجربی هم روی اینها اجرا می‌شود

- **macOS** از طریق GTK مربوط به Homebrew — [`docs/INSTALL.md`](./docs/INSTALL.md)
- **Windows** از طریق MSYS2 GTK — [`docs/INSTALL.md`](./docs/INSTALL.md)

هر دو تجربی‌اند؛ پلتفرم پشتیبانی‌شده لینوکس است.

## 📦 نصب

### گزینه A — اجرا از سورس (پیشنهادی، بدون نصب)

**۱. نصب وابستگی‌های سیستم**

دبیان / اوبونتو / Linux Mint:
```bash
sudo apt update
sudo apt install python3 python3-gi python3-psutil python3-gi-cairo \
                 gir1.2-gtk-3.0 libx11-6 git
```

فدورا:
```bash
sudo dnf install -y python3 python3-gobject python3-psutil \
                    python3-gobject-gdk gtk3 libX11 git
```

آرچ لینوکس / Manjaro:
```bash
sudo pacman -S --needed python python-gobject python-psutil gtk3 libx11 git
```

openSUSE:
```bash
sudo zypper install python3 python3-gobject python3-gobject-Gdk \
                     python3-psutil typelib-1_0-Gtk-3_0 libX11 git
```

Alpine:
```bash
sudo apk add python3 py3-gobject py3-psutil gtk+3.0 libx11 git
```

**۲. کلون و اجرا**

```bash
git clone https://github.com/Es-Kiani/Drop-Monitor.git
cd Drop-Monitor
PYTHONPATH=src python3 -m sysmon_panel
```

یا از اسکریپت کمکی: `./scripts/run.sh`

### گزینه B — نصب‌کننده‌ی یک‌خطی

```bash
./scripts/install.sh              # وابستگی‌ها + لانچر دسکتاپ
./scripts/install.sh --help       # همه‌ی فلگ‌ها
```

نصب‌کننده توزیع شما را تشخیص می‌دهد، وابستگی‌ها را نصب می‌کند و یک لانچر داخل
`$XDG_DATA_HOME/applications/` می‌گذارد. با `--autostart` هنگام ورود به سیستم
اجرا می‌شود، با `--pip` نصب سطح کاربر انجام می‌شود و با `--uninstall` همه‌چیز
پاک می‌شود. به‌صورت پیش‌فرض هیچ دایرکتوری سیستمی را دست نمی‌زند.

### گزینه C — نصب قابل‌ویرایش (برای توسعه)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
drop-monitor
```

> **نکته:** پیوندهای PyGObject/GTK را بهتر است از پکیج‌های خود توزیع بگیرید،
> نه pip. اگر `pip install -e .` روی وابستگی‌های build مربوط به PyGObject شکست
> خورد، از گزینه A استفاده کنید.

### پکیجینگ توزیع‌ها

دستورالعمل‌های آماده در [`contrib/packaging/`](./contrib/packaging/README.md)
هستند (`PKGBUILD` مربوط به آرچ، اسکریپت RPM، به‌علاوه نکات دبیان/Alpine/Flatpak/Nix).

## 🚀 استفاده

### شروع

```bash
PYTHONPATH=src python3 -m sysmon_panel   # از سورس
./scripts/run.sh                         # اسکریپت کمکی
drop-monitor                             # بعد از نصب editable/pip
make run                                 # میان‌بر Makefile
```

### توقف

در ترمینالی که برنامه در آن اجراست `Ctrl+C` بزنید، یا:

```bash
pkill -f "python3 -m sysmon_panel"
```

### ری‌استارت سریع

```bash
pkill -f "python3 -m sysmon_panel" 2>/dev/null
PYTHONPATH=src python3 -m sysmon_panel
```

### اجرای دیباگ (همراه با دنبال‌کردن لاگ)

```bash
./scripts/dev.sh          # دیباگ روشن + tail لاگ
./scripts/dev.sh --no-tail
make dev
```

### رفتار روی دسکتاپ

1. موس را به **لبه‌ی راست صفحه** (ناحیه‌ی هندل) ببرید → پنل باز می‌شود.
2. موس را روی پنل نگه دارید → هرقدر هم که بماند، باز می‌ماند.
3. موس را از پنل خارج کنید → بعد از **۰.۸ ثانیه** جمع می‌شود.

## ⚙️ پیکربندی

Drop-Monitor هنوز **فایل پیکربندی ندارد** — همه‌چیز با متغیرهای محیطی تنظیم
می‌شود. مقدارهای نادرست بی‌صدا به پیش‌فرض برمی‌گردند، پس یک غلط تایپی هرگز
نمی‌تواند مانع اجرای پنل شود.

| متغیر | پیش‌فرض | توضیح |
|---|---:|---|
| `SYSMON_GDK_BACKEND` | `x11` | بک‌اند GTK. فقط وقتی اعمال می‌شود که `GDK_BACKEND` از قبل تنظیم نشده باشد؛ در سیستم‌عامل‌های غیر از لینوکس چیزی اجباری نمی‌شود. |
| `SYSMON_DEBUG` | خاموش | `1`/`true`/`yes`/`on` لاگ دیباگ را فعال می‌کند. |
| `SYSMON_DEBUG_LOG` | `$TMPDIR/drop-monitor-debug.log` | مسیر لاگ دیباگ (مسیر portable مربوط به سیستم). |
| `SYSMON_STATS_INTERVAL_MS` | `850` | بازه‌ی نمونه‌برداری متغیرها. |
| `SYSMON_POINTER_POLL_MS` | `80` | بازه‌ی نمونه‌برداری hover. |
| `SYSMON_PEEK_PX` | `14` | عرض دیده‌شده‌ی هندل در حالت جمع. |
| `SYSMON_EDGE_MARGIN_PX` | `0` | فاصله بین پنل و لبه‌ی صفحه. |
| `SYSMON_HIDE_GRACE_S` | `0.8` | تأخیر بعد از خروج موس تا بسته شدن. |
| `SYSMON_REVEAL_COOLDOWN_S` | `۰.۳` | حداقل فاصله بین جمع شدن و باز شدن بعدی. |

مثال:

```bash
SYSMON_DEBUG=1 SYSMON_HIDE_GRACE_S=1.2 PYTHONPATH=src python3 -m sysmon_panel
```

مرجع کامل: [`docs/CONFIG.md`](./docs/CONFIG.md).

## 🛠️ عیب‌یابی

### پنل اجرا نمی‌شود / نمایشگر ندارد

داخل جلسه‌ی گرافیکی اجرا کنید، بعد سمت پایتون را بررسی کنید:

```bash
python3 -c "import gi, psutil, cairo; print('ok')"
```

### مشکل جای‌گذاری در Wayland

Wayland بومی اجازه‌ی جای‌گذاری مطلق پنجره از سمت کلاینت را نمی‌دهد، به همین
دلیل Drop-Monitor پیش‌فرض از بک‌اند X11 استفاده می‌کند (روی Wayland یعنی
XWayland):

```bash
GDK_BACKEND=x11 PYTHONPATH=src python3 -m sysmon_panel
```

### GPU نشان می‌دهد `N/A`

- NVIDIA: مطمئن شوید `nvidia-smi` نصب است و کار می‌کند.
- AMD: آمار GPU از sysfs روی همه‌ی سیستم‌ها در دسترس نیست.
- سیستم‌های GPU ترکیبی ممکن است به مدیریت اضافه نیاز داشته باشند (در دست توسعه).

### پنل بسته نمی‌شود (یا باز نمی‌شود)

یک لاگ دیباگ بگیرید و همراه با جزئیات توزیع/جلسه ارسال کنید:

```bash
./scripts/dev.sh
# در ترمینال دیگر
tail -n 120 /tmp/drop-monitor-debug.log
```

لاگ سالم روی هر نمونه‌برداری `src=x11 trusted=True` نشان می‌دهد و تقریباً ۰.۸
ثانیه بعد از فاصله گرفتن موس، یک خط `hide now` دارد.

راهنمای کامل: [`docs/TROUBLESHOOTING.md`](./docs/TROUBLESHOOTING.md).

## 🧱 ساختار پروژه

```text
Drop-Monitor/
├── LICENSE
├── README.md
├── README_FA.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── Makefile
├── pyproject.toml
├── scripts/
│   ├── install.sh          # نصب‌کننده‌ی چند-توزیعی
│   ├── run.sh              # اجرا از سورس
│   └── dev.sh              # اجرا با لاگ دیباگ + دنبال‌کردن آن
├── contrib/
│   ├── desktop/            # لانچر برنامه (.desktop)
│   ├── autostart/          # ورود خودکار هنگام login (.desktop)
│   └── packaging/          # PKGBUILD، اسکریپت RPM، نکات پکیجینگ
├── docs/
│   ├── ARCHITECTURE.md     # چگونه کد کنار هم چیده شده
│   ├── CONFIG.md           # مرجع متغیرهای محیطی
│   ├── HELP.md / HELP_FA.md
│   ├── INSTALL.md
│   ├── TROUBLESHOOTING.md
│   └── USAGE.md
├── src/sysmon_panel/
│   ├── __main__.py         # python -m sysmon_panel
│   ├── app.py              # بوت‌استرپ: انتخاب بک‌اند، CSS، حلقه اصلی
│   ├── config.py           # Config ثابت + Config.from_env()
│   ├── platform_compat.py  # تشخیص سیستم‌عامل، بک‌اند، مسیرهای portable
│   ├── logging_utils.py    # لاگر فایل اختیاری
│   ├── sensors.py          # نمونه‌برداری CPU/RAM/GPU/NET/DISK
│   ├── theme.py            # توکن‌های رنگ (ظاهر baseline قفل)
│   └── ui/
│       ├── panel.py        # پنجره GTK، جای‌گذاری، انیمیشن لغزش
│       ├── hover.py        # HoverController (سیاست خالص hover)
│       ├── pointer.py      # PointerQuery (X11 + fallback مربوط به GDK)
│       ├── gauges.py       # CircleGauge و NetGauge
│       └── cairo_utils.py  # کمک‌کننده‌های رسم
└── tests/
    ├── test_config.py      # پیش‌فرض‌ها + پارس محیط
    ├── test_hover.py       # قرارداد hover، بدون نمایشگر
    └── test_platform.py    # قالب‌بندی + کمک‌کننده‌های سیستم‌عامل
```

## 🧪 توسعه

```bash
make help          # فهرست همه‌ی اهداف
make run           # شروع پنل
make dev           # شروع با لاگ دیباگ + دنبال‌کردن آن
make test          # اجرای تست‌ها (۲۶ مورد، بدون نیاز به نمایشگر)
make lint          # ruff          (pip install ruff)
make typecheck     # pyright       (pip install pyright)
make dist          # ساخت sdist + wheel
make clean         # پاک‌سازی آرتیفکت‌های build
```

قراردادهای پروژه:

- **ظاهر baseline قفل است.** بدون تصمیم صریح، رنگ/فاصله/چیدمان را عوض نکنید.
- **منطق hover خالص بماند.** `ui/hover.py` نباید GTK یا GLib را import کند —
  همین باعث می‌شود قابل تست باشد.
- **نمونه‌برداری مبنا است.** رویدادهای pointer مربوط به GTK فقط یک نمونه‌برداری
  را *سریع‌تر* می‌کنند؛ هرگز به‌تنهایی تصمیم نمی‌گیرند.
- **شکست نرم.** سنسورها، لاگر و پرس‌وجوی pointer باید جایگزین بدهند (`N/A`،
  skip، fallback) تا raise کنند.

## 🗺️ نقشه راه

- [ ] فایل پیکربندی (رنگ، حاشیه، نرخ نوسازی، متغیرها) + رابط تنظیمات
- [ ] فلگ نصب ورود خودکار (`--autostart` از قبل وجود دارد)
- [ ] پکیجینگ برای توزیع‌های اصلی (دستورالعمل Arch/RPM هست؛ دبیان، Flatpak، Nix)
- [ ] راهبرد Wayland بومی (پلاسموید KDE / مسیر layer-shell)
- [ ] سنسورهای بیشتر: دما، باتری، CPU هسته‌به‌هسته، پروسه‌های سنگین
- [ ] انتخاب مانیتور / انتخاب موقعیت (راست/چپ/بالا/پایین)
- [ ] صیقلی‌سازی Windows و macOS فراتر از «اجرا می‌شود»

## 🤝 مشارکت

مشارکت‌ها خوش‌آمدند — گزارش باگ، تست روی دسکتاپ‌ها و کامپوزیتورهای دیگر،
پکیجینگ و مستندات. روش کار در [`CONTRIBUTING.md`](./CONTRIBUTING.md) آمده.

موقع باز کردن issue لطفاً اینها را ذکر کنید:

- توزیع + محیط دسکتاپ (KDE / GNOME / Xfce / …)
- نوع جلسه (X11 / Wayland) و اینکه آیا XWayland در کار است
- مدل و سازنده‌ی GPU
- نسخه‌ی پایتون و GTK
- در صورت مشکل مربوط به hover یا رندر، یک لاگ دیباگ از `SYSMON_DEBUG=1`

## 📄 لایسنس

این پروژه تحت **لایسنس MIT** است.
جزئیات در [LICENSE](./LICENSE).
