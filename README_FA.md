# رادار رز سفید (FastAPI + React + SQLite)

این بسته بازطراحی کامل پروژه **رادار رز سفید** با معماری مدرن است:
- **Backend:** Python + FastAPI + Uvicorn
- **Database:** SQLite (`Rose.sqlite3`) با ساختار کاملاً سازگار با نسخه اصلی
- **Frontend:** React (Vite) + رابط کاربری و گرافیک ۱۰۰٪ همسان با نسخه اصلی (`static/Rose_Performance.html`)

## اجرای محلی (توسعه)
```powershell
.\start_rose.ps1
# سپس: http://127.0.0.1:8226
```
> حساب‌های اولیه (۱۵ کاربر) پس از اولین اجرا به‌صورت خودکار در فایل `accounts.txt` ساخته می‌شوند.

## استقرار روی ویندوز سرور ۲۰۲۵ (بدون داکر) روی پورت 8226
روی سرور `130.185.73.157` با یک PowerShell ادمین:
```powershell
powershell -ExecutionPolicy Bypass -File .\deploy_server_8226.ps1
```
این اسکریپت به‌صورت خودکار:
1. سورس را از GitHub دانلود می‌کند (یا با پارامتر `-SourceDir` از یک کپی محلی)
2. در صورت نبودِ Python، نسخه 3.12 را بی‌صدا نصب می‌کند
3. محیط مجازی و پیش‌نیازها را می‌سازد
4. پورت TCP 8226 را در فایروال باز می‌کند
5. برنامه را به‌صورت **Scheduled Task ویندوز** (حساب SYSTEM، اجرای خودکار پس از ری‌استارت سرور) با حلقه Watchdog ثبت می‌کند که در صورت کرش، uvicorn را دوباره اجرا می‌کند
6. سرویس را اجرا و `/api/health` را تست می‌کند

پس از استقرار:
- ورود: `http://130.185.73.157:8226`
- اپ اصلی: `http://130.185.73.157:8226/app`
- سلامت سرویس: `http://130.185.73.157:8226/api/health`
- لاگ: `D:\Projects\Rose_Performance\rose_service.log`

## مسیرهای API
- `POST /api/login` — ورود و ایجاد نشست
- `POST /api/logout` — خروج
- `GET /api/me` — اطلاعات کاربر جاری
- `GET /api/state` — دریافت وضعیت کامل و نسخه فعلی
- `POST /api/save` — ذخیره تغییرات با کنترل نسخه (Optimistic Locking)
- `GET /api/activity` — تاریخچه آخرین تغییرات
- `GET /app` — اجرای رابط اصلی رادار رز سفید

## نکته امنیتی (CSP)
در `static/Rose_Performance.html` سیاست امنیتی `connect-src` باید `'self'` باشد تا اپ اصلی بتواند با `fetch('/state')` و `fetch('/save')` به همین دامنه متصل شود. مقدار قدیمی `'none'` باعث خطای بارگذاری وضعیت می‌شد و اصلاح شده است:
```
connect-src 'self'
```
