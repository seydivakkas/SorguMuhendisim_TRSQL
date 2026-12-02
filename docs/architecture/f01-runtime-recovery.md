# F01 Runtime Recovery — gerçek kabul kapısı

Durum: HOLD. Önceki PR CI başarısı gerçek model kabulü değildir.
Q033, KPI bypass dışında Qwen/Qwen3.5-2B çağrısı gerektiren ilk senaryodur.
Kabul için ayrı PostgreSQL 16 test veritabanı, trsql_demo fixture, sınırlı sorgu rolü,
gerçek kayıtlı connection_id ve geçerli yerel kimlik doğrulama kullanılır.
Model revision ve güvenilir GGUF SHA-256 doğrulanır; başka model veya SQLite kullanılmaz.

## G1 — ilk dikey dilim
1. API /ready/details ve kayıtlı PostgreSQL bağlantısını kontrol et.
2. Modeli gerçek GPU'da yükle; model kimliği, hash, yükleme ve token üretimini kaydet.
3. UI'dan Q033 gönder, /v2/plans yanıtını ve exact SQL onayını kaydet.
4. /v2/plans/{id}/approve ve /execute üzerinden aynı planı yürüt.
5. Beklenen sonuç: Müşteri 04 21000.00; Müşteri 01 17500.00; Müşteri 03 17100.00.
6. UI tablo, SVG çubuk grafik, Türkçe rapor ve SQL'i karşılaştır. Model çağrısının
   audit kanıtı ve sorgu rolünün salt-okunurluğu olmadan PASS verme.
7. Q033 gerçek PASS olmadan 100 senaryo yürütme ve legacy silme kapısını açma.

## F01 açık sorunlar
- /ready/details aktif model profili olarak adapter adını döndürüyor; ağırlık kimliği ve gerçek yükleme doğrulanmıyor.
- V2 plan_store onarılabilir hata bütçesi dolunca rejected dönüyor; rejection ile retry-exhaustion ayrılmalı.
- OutcomeStatus/ChartSpec sözleşmeleri NO_DATA, MODEL_UNAVAILABLE, DB_TIMEOUT ve KPI kartı hedeflerini henüz tam temsil etmiyor.
- NUMERIC JSON decimal metinlerini grafik y ekseninde işle; ham tablo değerlerini değiştirme.
- Referans SQL oracle'ları PostgreSQL'de çalıştırılmadan gerçek 100-query EX raporu yayımlama.

## Silme kapısı
Önce model lock, tek plan hattı, PostgreSQL importer ve G1/G2 gerçek kabul;
sonra SQLite, eski model profilleri, legacy uçlar ve yönetim ekranlarını bağımlılık
envanteri ve güvenlik regresyonuyla kaldır. Main değiştirilmez.
