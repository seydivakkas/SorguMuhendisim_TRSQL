# ADR-0019 — Yerel Deterministik PDF Analitik Rapor Üreticisi

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-01
- **İlgili paketler:** `V2/F9.08`, ADR-0002, ADR-0008

## Bağlam

Kurumsal analitik çıktıları PDF raporu olarak dışa aktarırken:
1. Ağ çağrısı veya çevrimiçi font/servis indirme yasaktır (ADR-0002).
2. PDF içindeki hiçbir sayısal değer modelden üretilemez; deterministik olarak `ExecutionResult` / `KPICard` üzerinden okunmalıdır (ADR-0008).
3. İstenen font eksikse veya veri kısıtlıysa gizli geri dönüş (silent fallback) güvenlik ve doğruluk riski oluşturur.

## Karar

- `backend/result_engine/report_export.py` içinde Python standart kütüphanesi ile saf yerel, çevrimdışı PDF 1.4 üreticisi (`render_analytical_pdf_report`) kullanılır; harici ağ/font indirme yapılmaz.
- Font doğrulaması açık izin listesiyle yapılır; tanımsız/eksik font talep edildiğinde sessiz fallback yerine `ConfigError` yükselir.
- Yetkisiz veya kısıtlı veri bayrağı bulunan içeriklerde `AuthorizationError` ile fail-closed reddedilir.
