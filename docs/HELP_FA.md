# راهنمای سریع (فارسی)

**Drop-Monitor** — یک پنل کوچک و تاشدهٔ کنار لبهٔ صفحه برای نمایش منابع سیستم در لینوکس
(CPU، RAM، GPU، شبکه و دیسک).

> **وضعیت:** نسخهٔ آلفا، هنوز در حال توسعه است و **هنوز برای انتشار عمومی آماده نیست.**
> مجوز: MIT. به‌صورت پیش‌فرض چیزی روی سیستم شما نصب نمی‌شود — برنامه از داخل خود مخزن
> اجرا می‌شود (فقط برای توسعه).

## سریع‌ترین شروع

**۱. نصب وابستگی‌ها (دبیان/اوبونتو):**

```bash
sudo apt update
sudo apt install python3 python3-gi python3-psutil python3-gi-cairo gir1.2-gtk-3.0 libx11-6
```

توزیع‌های دیگر: [راهنمای نصب (انگلیسی)](./INSTALL.md).

**۲. دریافت مخزن و اجرا:**

```bash
git clone https://github.com/drop-monitor/drop-monitor.git
cd Drop-Monitor
PYTHONPATH=src python3 -m sysmon_panel
```

**۳. بررسی سریع** (اگر همه‌چیز درست باشد `ok` چاپ می‌کند):

```bash
python3 -c "import gi, psutil, cairo; print('ok')"
```

## رفتار (قرارداد hover)

- به‌صورت پیش‌فرض جمع است — فقط یک دستهٔ نازک روی **لبهٔ راست** صفحه دیده می‌شود.
- با hover کردن روی دسته یا خود پنل، پنل باز می‌شود.
- تا وقتی موس روی پنل است، پنل **باز می‌ماند** (تا هر زمانی که بخواهید).
- ۰.۸ ثانیه بعد از خروج موس، پنل جمع می‌شود — چه موس حرکت کند چه نکند.

## دستورات رایج

| کار | دستور |
|---|---|
| اجرا | `PYTHONPATH=src python3 -m sysmon_panel` |
| اجرا با make | `make run` |
| دیباگ | `./scripts/dev.sh` (دیباگ روشن + نمایش لاگ؛ با `--no-tail` بدون نمایش) |
| دیباگ دستی | `SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel` سپس `tail -n 120 /tmp/drop-monitor-debug.log` |
| توقف | `pkill -f "python3 -m sysmon_panel"` یا Ctrl+C در همان ترمینال |
| تست | `python3 -m pytest` (۴۷ تست) |
| بررسی کد | `make lint` (نیاز به `pip install ruff`) |

بعد از نصب editable هم می‌توانید `drop-monitor` را اجرا کنید.

## نکتهٔ Wayland / XWayland

پنل خودش پنجره را روی لبهٔ راست قرار می‌دهد و می‌لغزاند؛ این کار در Wayland بومی
ممکن نیست (سیستم‌پنجرهٔ Wayland جابه‌جایی مطلق پنجره را از سمت کلاینت ممنوع می‌کند).
به همین دلیل پیش‌فرض، اجرای از طریق XWayland است:

```bash
GDK_BACKEND=x11 PYTHONPATH=src python3 -m sysmon_panel
```

اگر روی Wayland مشکل داشتید، این گزینه را امتحان کنید و مطمئن شوید XWayland روی
سیستم نصب است. GTK روی X11/XWayland کاملاً پشتیبانی می‌شود.

## سایر راهنماها

- [نصب](./INSTALL.md)
- [راهنمای استفاده](./USAGE.md)
- [عیب‌یابی](./TROUBLESHOOTING.md)
- [معماری](./ARCHITECTURE.md)
- [Quick help (English)](./HELP.md)
