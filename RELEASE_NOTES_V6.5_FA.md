# SENTINEL v6.5.0 — Professional Operations

این بسته برای بارگذاری در GitHub و استقرار روی Railway آماده شده است.

## تغییرات اصلی

- دو تصویر تأییدشده BUY و SELL به‌صورت PNG و با ابعاد اصلی `1229×1536` قالب پیش‌فرض هستند.
- نماد، Entry، Stop Loss، سه Target و Risk بدون تغییر اندازه تصویر، سایه یا Glow داخل باکس‌های اصلی درج می‌شوند.
- Outcome Engine نتیجه را به Full Win، Partial Win، Breakeven، Loss، No Entry، Cancelled و Expired تفکیک می‌کند.
- Signal Live Card وضعیت و برآیند لحظه‌ای هر سیگنال را در یک پیام ثابت بروزرسانی می‌کند.
- پنج داشبورد ریسک: خلاصه بودجه، بازارها، نمادها، نقشه مواجهه، هم‌بستگی و Stress.
- Personal Risk Assistant برای بودجه ریسک و اندازه موقعیت هر کاربر.
- Analyst Cockpit برای Win Rate، Net R، Expectancy، Profit Factor، Drawdown و زمان بررسی.
- Mission Control برای نمایش کارهای نیازمند اقدام در یک صفحه ساده.
- Signal Revision و Outcome Event به‌صورت Append-only و زنجیره Hash نگهداری می‌شوند.
- Retention Engine با Campaign Instance، Quiet Hours، Frequency Cap و سنجش Conversion.
- Mini App دارای عملیات واقعی برای ریسک شخصی، واچ‌لیست، ژورنال و تیکت است.
- Staging Mode مسیر انتشار را به کانال‌های آزمایشی جدا می‌کند.
- Disaster Mode انتشار را متوقف و سامانه را فقط‌خواندنی می‌کند.
- Provider Health Center تأخیر، خطا و سلامت منابع قیمت را ثبت می‌کند.
- Payment Reconciliation مبلغ، تعداد تأیید شبکه و TXID تکراری را بررسی می‌کند.
- Capability Matrix فقط قابلیت‌های متصل را عملیاتی اعلام می‌کند.
- وابستگی‌های Pillow و cryptography به نسخه‌های رفع‌شده امنیتی ارتقا یافتند.

## متغیرهای جدید اختیاری

```env
STAGING_PUBLIC_CHANNEL_ID=-100...
STAGING_PRIVATE_CHANNEL_ID=-100...
```

## تست انتشار

- Python Compile
- Ruff
- Bandit
- Build Check
- تست مهاجرت Schema 23
- تست قالب BUY/SELL در ابعاد اصلی
- تست Outcome، Revision Chain، Risk Boards، Incident/Disaster و Payment Reconciliation
- بررسی سلامت ZIP و Runtime Recovery Bundle

قابلیت Smart Notification Router بنا بر تصمیم مالک پروژه در این نسخه اضافه نشده است.
