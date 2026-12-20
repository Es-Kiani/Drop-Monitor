# راهنمای سریع Drop-Monitor (فارسی)

این پروژه یک پنل مانیتور سیستم سبک برای لینوکس است که روی **لبه راست صفحه** می‌نشیند.

## حالت عملکرد

- پیش‌فرض جمع است (فقط یک هندل باریک دیده می‌شود)
- وقتی موس می‌رود روی هندل/پنل، پنل باز می‌شود
- تا وقتی موس روی پنل است، باز می‌ماند
- وقتی موس از پنل خارج شود، بعد از **0.8 ثانیه** جمع می‌شود

## اجرای برنامه (بدون نصب)

داخل ریشه پروژه:

```bash
PYTHONPATH=src python3 -m sysmon_panel
```

## توقف برنامه

```bash
pkill -f "python3 -m sysmon_panel"
```

## پیش‌نیازها (نمونه دبیان/اوبونتو)

```bash
sudo apt install python3 python3-gi python3-psutil gir1.2-gtk-3.0
```

## نکته Wayland

برای جای‌گذاری/انیمیشن دقیق، برنامه به‌صورت پیش‌فرض با backend مربوط به X11/XWayland اجرا می‌شود (`GDK_BACKEND=x11`).

## دیباگ مشکل Hover

```bash
pkill -f "python3 -m sysmon_panel" 2>/dev/null
rm -f /tmp/sysmon-panel-debug.log
SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel
```

سپس:

```bash
tail -n 120 /tmp/sysmon-panel-debug.log
```

## وضعیت توسعه

این پروژه در حال توسعه است (alpha). ظاهر فعلی به‌عنوان baseline ثابت نگه داشته می‌شود و قابلیت‌ها/پکیجینگ تدریجی کامل می‌شوند.
