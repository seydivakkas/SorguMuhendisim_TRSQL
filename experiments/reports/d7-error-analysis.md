# T-16 — D6 Hata Analizi ve D7 Koşullu İnce Ayar Kararı (`D7 = uygulanmadı`)

## 1. Karar Özeti

> **Karar:** **D7 = "uygulanmadı"** (`ADR-0009` ve `docs/kalan-isler-plani.md` §T-16 kabul ölçütü uyarınca).

D6 sonrası en güçlü koşumlardan seçilen **70 başarısız örnek** (`enterprise` `d6-t08-v1-a3-hati-9b`: 35 [23 normal + 12 iş kuralı], `turspider` `d6-t05-v1-a3-hati-9b`: 13 [tüm başarısızlar], `birdturk` `d6-t08-v2-a3-hati-9b`: 22) elle incelenip etiketlenmiştir.

**Kararın İki Gerekçesi:**
1. **Sistematik Türkçe / Lehçe Hata Sınıfı Yok (`türkçe_lehçe` = 0/70, %0.0):** Başarısızlıkların **%45.7**'si (`32/70`) SQL *projeksiyon/sütun seçimi ve sıralama* farklarından (ör. altın SQL'in ek PK/şehir veya `ORDER BY` beklemesi ya da `yuzde_*` vs `sayi_*` sütun tercihi), **%21.4**'ü (`15/70`) *SQL mantığı / iş kuralı / L6 `GROUP BY` semantik kuralından*, **%7.1**'i (`5/70`) yalnızca çevrilmemiş İngilizce hücre değerli `BIRDTurk` değer kodlamalarından (`'F'` vs `'P'`, `'Continuation School'`), **%5.7**'si (`4/70`) `turspider`'da tek bir DB'deki (`konser_şarkıcı`) şema bağlama eksikliğinden, geri kalanı ise `toplama` (`%7.1`), `join` (`%5.7`), `zaman` (`%4.3`) ve 512 token `<think>` kesilmesinden (`%2.9`) kaynaklanmaktadır.
2. **Lisanslı ve Sızıntısız Eğitim Kümesi Kısıtı (`ADR-0009`):** `datasets/external/enterprise/enterprise_dataset.jsonl` içindeki **160/160** örneğin tamamı `eval` ayrımındadır (ayrı eğitim ayrımı yoktur); `BIRDTurk` ise `cc-by-nc-sa-4.0` lisanslı olduğu için eğitime kesinlikle giremez. Sentetik veri üretilip QLoRA koşturulsa dahi baskın hatalar dil/lehçe değil *şema projeksiyonu/sütun seçimi, L6 semantik kuralı ve KPI/iş kuralı uyumu* olduğu için ağırlık ince ayarı yerine D8 mimari katmanlarıyla (özellikle **L4 SemanticLayer KPI şablonları**, `use_kpi_templates=True` ve **L6 PK-bağımlı `GROUP BY` semantiği**) hedeflenmelidir.

---

## 2. Etiketlenen 70 Başarısız Örneğin Hata Dağılımı

| Etiket Kodu | Açıklama | Toplam (n=70) | Oran | `enterprise` (n=35) | `turspider` (n=13) | `birdturk` (n=22) |
|---|---|---|---|---|---|---|
| `şema_projeksiyon` | Şema / Projeksiyon Sütun Seçimi | 32 | 45.7% | 21 | 2 | 9 |
| `mantık` | SQL Mantığı / İş Kuralı / L6 Semantik | 15 | 21.4% | 7 | 4 | 4 |
| `değer` | Değer Eşleşmesi (İng. Hücre Değerleri / Kodlama) | 5 | 7.1% | 0 | 0 | 5 |
| `join` | JOIN Yolu / Türü (LEFT vs INNER) | 4 | 5.7% | 3 | 1 | 0 |
| `toplama` | Toplama / Pivot / Sayım | 5 | 7.1% | 2 | 2 | 1 |
| `linking` | Şema Bağlama (L3 Eksik Tablo) | 4 | 5.7% | 0 | 4 | 0 |
| `zaman` | Zaman İfadesi / Tarih Sınırı | 3 | 4.3% | 2 | 0 | 1 |
| `cot_kesilmesi` | CoT `<think>` Token Kesilmesi (512 tok) | 2 | 2.9% | 0 | 0 | 2 |
| `türkçe_lehçe` | Türkçe Anlama / SQL Lehçe Hatası | 0 | 0.0% | 0 | 0 | 0 |

### D8 (`T-17`) İçin Çıkarılan Somut Mimari İyileştirme Fırsatları
- **L6 Semantik (`backend/sql_validator/semantic.py`):** `ENT-038`, `turspider-dev-0025` ve `turspider-dev-0026` sorguları geçerli SQLite SQL'i (`SELECT s.isim, s.kapasite ... GROUP BY s.stadyum_no`) üretmesine rağmen PK fonksiyonel bağımlılığı tanınmadığı için `retry_budget_exhausted` ile düşmüştür.
- **L3 Şema Bağlama (`turspider`):** `konser_şarkıcı` DB'sinde (`0034`, `0035`, `0038`, `0039`) `konser` köprü tablosunun kaçırılması `HybridSchemaLinker` tarafından 4 hataya yol açmıştır.
- **L4 Semantik Katman (`use_kpi_templates=True`, D8):** Kurumsal iş kuralı hataları (`durum <> 'iptal'`, `durum = 'basarili'`, `LEFT JOIN + COALESCE`) D8'de aktifleşen deterministik KPI şablonları ve kural vurgularıyla doğrudan hedeflenir.
- **L5 `<think>` Bütçesi:** `birdturk-16` ve `birdturk-25`'te görülen 512 token kesilmesi `THINKING` modunda `max_tokens` artışı veya `t=0.8` eşiği ile önlenmektedir.

---

## 3. Elle Etiketlenmiş 70 Başarısız Örnek Listesi

| # | Küme | Örnek ID | Durum | Etiket | Soru | Hata Nedeni |
|---|---|---|---|---|---|---|
| 1 | `enterprise` | `ENT-001` | answered | `şema_projeksiyon` | Trabzon'daki aktif bayilerin adları ve ilçeleri nelerdir? | Altın SQL ORDER BY bayi_adi istiyor; tahmin ORDER BY olmadan aynı satırları üretti |
| 2 | `enterprise` | `ENT-002` | answered | `şema_projeksiyon` | İstanbul ilindeki bayileri kodlarıyla birlikte listele. | Tahmin yalnızca bayi_kodu döndürdü; altın SQL bayi_adi ve ilce sütunlarını da bekliyor |
| 3 | `enterprise` | `ENT-008` | answered | `şema_projeksiyon` | Müşteri segmentlerinin adlarını ve indirim oranlarını göster. | Tahmin aynı 2 sütunu ORDER BY olmadan döndürdü; altın SQL ORDER BY indirim_orani DESC |
| 4 | `enterprise` | `ENT-010` | answered | `şema_projeksiyon` | Birim fiyatı 5000 TL üzerindeki aktif ürünleri listele. | Tahmin urun_kodu sütununu dışarıda bıraktı |
| 5 | `enterprise` | `ENT-012` | answered | `şema_projeksiyon` | Ana kategorilerin (üst kategorisi olmayan) listesini ver. | Tahmin yalnızca kategori_adi seçti; altın SQL kategori_id, kategori_adi, kdv_orani + ORDER BY |
| 6 | `enterprise` | `ENT-013` | answered | `şema_projeksiyon` | Şu anda aktif olan kampanyaların adlarını ve indirim yüzdelerini getir. | Tahmin aynı 2 sütunu ORDER BY indirim_yuzdesi DESC olmadan döndürdü |
| 7 | `enterprise` | `ENT-021` | answered | `şema_projeksiyon` | Kritik öncelikli destek taleplerinin konularını ve durumlarını listele. | Tahmin talep_id ve ORDER BY acilis_tarihi DESC sütun/sıralamasını dışladı |
| 8 | `enterprise` | `ENT-023` | answered | `şema_projeksiyon` | Tedarikçilerin adlarını, şehirlerini ve vade gün sayılarını getir. | Tahmin ORDER BY vade_gun DESC, tedarikci_adi sıralamasını eklemedi |
| 9 | `enterprise` | `ENT-027` | answered | `şema_projeksiyon` | Depo kapasitesi 25000 üzerinde olan depoları listele. | Tahmin sehir sütununu ve ORDER BY kapasite DESC sıralamasını dışladı |
| 10 | `enterprise` | `ENT-033` | answered | `şema_projeksiyon` | Kategorilere göre ürün sayısı ve ortalama birim fiyatı getir. | Doğru JOIN ve AVG/COUNT ancak ORDER BY urun_sayisi DESC (altın: ort_fiyat DESC) |
| 11 | `enterprise` | `ENT-034` | answered | `mantık` | 2026 yılında tamamlanan siparişlerde şehir bazında toplam brüt ciroyu sırala. | Tahmin SUM(brut_tutar), altın SQL brüt ciro için SUM(toplam_tutar) bekliyor (iş terimi tanımı) |
| 12 | `enterprise` | `ENT-035` | answered | `şema_projeksiyon` | En yüksek toplam sipariş tutarına sahip ilk 5 müşteriyi getir. | Tahmin m.sehir sütununu dışarıda bıraktı (JOIN/filtre/LIMIT 5 doğru) |
| 13 | `enterprise` | `ENT-038` | retry_budget_exhausted | `mantık` | Departmanlara göre çalışan sayısı kaçtır? | GROUP BY d.departman_id yanında d.departman_adi grupsuz kaldı -> L6 semantik denetimi 3 denemede reddetti |
| 14 | `enterprise` | `ENT-041` | answered | `toplama` | Depolara göre gerçekleşen giriş ve çıkış stok hareket adetlerini göster. | Pivot (SUM CASE) yerine satır bazlı GROUP BY hareket_turu bekleniyordu |
| 15 | `enterprise` | `ENT-042` | answered | `şema_projeksiyon` | 2026 yılı Ekim ayında satış hedefini aşan bayiler hangileridir? | Doğru filtre/JOIN; tahmin hedef_tutar ve gerceklesen_tutar sütunlarını seçmedi |
| 16 | `enterprise` | `ENT-044` | answered | `mantık` | Tedarikçilere göre toplam satın alma tutarı ve sipariş sayısını getir. | Satın alma siparişlerinde WHERE durum <> 'iptal' iş kuralı filtresi unutuldu |
| 17 | `enterprise` | `ENT-045` | answered | `şema_projeksiyon` | Fatura durumlarına göre fatura adedi ve genel toplam tutarları nelerdir? | Sütunlar ve toplama doğru; ORDER BY durum vs toplam_tutar DESC farkı |
| 18 | `enterprise` | `ENT-046` | answered | `mantık` | Ödeme yöntemlerine göre tahsil edilen toplam ödeme tutarı nedir? | Ödemelerde WHERE durum = 'basarili' filtresi ve COUNT(*) unutuldu |
| 19 | `enterprise` | `ENT-047` | answered | `zaman` | Aylara göre 2026 yılı toplam sipariş sayısını ve brüt sipariş tutarını göster. | Soruda 2026 tüm yılı beklenirken altın SQL < '2026-12-01' ve SUM(toplam_tutar) kullanıyor; tahmin brut_tutar ve < '2027-01-01' |
| 20 | `enterprise` | `ENT-048` | answered | `mantık` | 2026 yılı üçüncü çeyreğinde (Temmuz-Eylül) en çok ciro yapan ilk 5 bayi hangisidir? | Soru 'ciro' isterken tahmin iade_tutari düşerek net_ciro hesapladı |
| 21 | `enterprise` | `ENT-049` | answered | `şema_projeksiyon` | En fazla destek talebi açılan ilk 5 müşteriyi talep sayısıyla listele. | JOIN, GROUP BY, LIMIT 5 doğru; tahmin m.sehir sütununu seçmedi |
| 22 | `enterprise` | `ENT-050` | answered | `şema_projeksiyon` | Sevkiyat durumlarına göre sipariş dağıtım sayılarını getir. | Sevkiyatlar tablosu yerine siparisler.durum üzerinden gruplama yaptı |
| 23 | `enterprise` | `ENT-053` | answered | `şema_projeksiyon` | PLATINUM veya GOLD sadakat kademesindeki müşterilerin adları, şehirleri ve puanları nelerdir? | Tahmin cl.tier_code ve ORDER BY cl.pts_bal DESC eklemedi |
| 24 | `enterprise` | `ENT-102` | answered | `mantık` | Faturalar tablosuna göre KDV hariç toplam fatura tutarını aylara göre göster. | İş kuralı filtresi (durum <> 'iptal' AND fatura_tarihi >= '2026-01-01') eksik |
| 25 | `enterprise` | `ENT-104` | answered | `şema_projeksiyon` | Bayilerin iade düşülmüş net satış tutarlarını ve iade yüzdelerini getir. | Net satış doğru; altın SQL ek olarak brut_satis ve iade_tutari istiyor, tahmin iade_yuzdesi hesapladı |
| 26 | `enterprise` | `ENT-105` | answered | `join` | Onaylı iadeler düşüldükten sonra net satışı en yüksek ilk 5 müşteri kimdir? | Onaylı iadelerde LEFT JOIN + COALESCE yerine INNER JOIN kullanıldığı için iadesiz müşteriler düştü |
| 27 | `enterprise` | `ENT-106` | answered | `şema_projeksiyon` | Fatura defteri (inv_ledger) üzerinden müşterilere göre iade düşümü sonrası net bakiye (net_bal) nedir? | Doğru net_bal toplamı; altın SQL fatura_tutari/iade_adedi ve LIMIT 10 bekliyor, tahmin LIMIT 1000 |
| 28 | `enterprise` | `ENT-108` | answered | `mantık` | Kampanyalı siparişler ile kampanyasız siparişlerin iade düşümü sonrası net satış tutarlarını kıyasla. | GROUP BY s.kampanya_id (kampanya bazında bölündü) + HAVING > 0; ikili grup (CASE) ve COUNT(*) bekleniyordu |
| 29 | `enterprise` | `ENT-109` | answered | `şema_projeksiyon` | Vadesi geçmiş toplam borç tutarı en yüksek 10 müşteri kimdir? | Vadesi geçmiş borç formülü doğru; tahmin m.sehir sütununu seçmedi |
| 30 | `enterprise` | `ENT-110` | answered | `join` | Şehirlere göre vadesi geçmiş toplam cari borç dağılımını getir. | Müşteri şehri (m.sehir) yerine bayi şehri (b.sehir) üzerinden JOIN ve gruplama yaptı |
| 31 | `enterprise` | `ENT-112` | answered | `şema_projeksiyon` | Müşteri segmentlerine göre vadesi geçmiş toplam borç ve ortalama gecikme tutarı nedir? | Segment borç toplamı ve ortalaması doğru; COUNT(f.fatura_id) sütunu eksik |
| 32 | `enterprise` | `ENT-116` | answered | `join` | Şehirlere göre son 90 günde alışveriş yapan aktif müşteri sayılarını listele. | musteriler.sehir yerine bayiler JOIN üzerinden b.sehir gruplaması yaptı |
| 33 | `enterprise` | `ENT-117` | answered | `şema_projeksiyon` | Son 90 günde aktif olan müşterilerden sadakat puanı (pts_bal) en yüksek 5 müşteri kimdir? | Sıralama ve filtre doğru; cl.tier_code ve m.son_alisveris_tarihi seçilmedi |
| 34 | `enterprise` | `ENT-118` | answered | `zaman` | Aktif müşterilerin son 90 günde verdikleri geçerli siparişlerin toplam KDV hariç net cirosu nedir? | m.son_alisveris_tarihi için date(...,'-90 days') doğru, ancak s.siparis_tarihi için sabit '2026-09-01'..'2026-12-01' yazıldı |
| 35 | `enterprise` | `ENT-119` | answered | `toplama` | 2026 Kasım ayında hedefinin en az %100'üne ulaşan başarılı bayiler hangileridir? | Bayi-ay satırları yerine gereksiz SUM + GROUP BY uygulandı ve b.sehir dışarıda bırakıldı |
| 36 | `turspider` | `turspider-dev-0013` | answered | `join` | Şarkıcısının yaşı ortalamanın üstünde olan bütün şarkıları listele. | Gereksiz JOIN konserdeki_şarkıcı çoklu satır üretti (altın SQL tek tablo şarkıcı) |
| 37 | `turspider` | `turspider-dev-0017` | answered | `toplama` | Bütün stadyumların maksimum kapasitesi ve ortalaması nelerdir? | MAX(kapasite), AVG(kapasite) yerine stadyum.en_yüksek ve ortalama sütunlarını doğrudan seçti |
| 38 | `turspider` | `turspider-dev-0018` | answered | `toplama` | Stadyumların ortalama ve maksimum kapasiteleri nelerdir? | AVG(kapasite), MAX(kapasite) yerine stadyum.ortalama ve en_yüksek sütunlarını doğrudan seçti |
| 39 | `turspider` | `turspider-dev-0024` | answered | `şema_projeksiyon` | Stadyumlarda kaçar konser yapılıyor? | stadyum.isim yerine stadyum.stadyum_no seçti |
| 40 | `turspider` | `turspider-dev-0025` | retry_budget_exhausted | `mantık` | 2014 yılı ve sonrasında en çok konser gerçekleşen stadyumun ismini ve kapasitesini göster. | SELECT s.isim, s.kapasite GROUP BY s.stadyum_no -> L6 semantik denetimi grupsuz sütun hatası verdi (bütçe doldu) |
| 41 | `turspider` | `turspider-dev-0026` | retry_budget_exhausted | `mantık` | 2013 sonrası en fazla konser yapılmış stadyumun ismi ve kapasitesi nedir? | SELECT s.isim, s.kapasite GROUP BY s.stadyum_no -> L6 semantik denetimi grupsuz sütun hatası verdi (bütçe doldu) |
| 42 | `turspider` | `turspider-dev-0029` | answered | `şema_projeksiyon` | Konser yapılmamış bütün stadyumları göster. | SELECT isim yerine SELECT * döndürdü |
| 43 | `turspider` | `turspider-dev-0034` | retry_budget_exhausted | `linking` | Bütün konserlerin ismini ve temalarını ve her konserdeki şarkıcı sayısını göster. | HybridSchemaLinker konser tablosunu kaçırdı (['şarkıcı', 'konserdeki_şarkıcı']); model SQL üretemedi |
| 44 | `turspider` | `turspider-dev-0035` | answered | `linking` | Her konserin ismi, teması ve şarkıcı sayısı nelerdir? | HybridSchemaLinker konser tablosunu kaçırdı; isim/tema olmadan konser_no döndürdü |
| 45 | `turspider` | `turspider-dev-0038` | answered | `linking` | 2014 yılındaki konserlerin tüm şarkıcı isimlerini listele. | HybridSchemaLinker konser tablosunu kaçırdı; şarkı_çıkış_tarihi uydurdu |
| 46 | `turspider` | `turspider-dev-0039` | answered | `linking` | 2014'te konser veren şarkıcıların isimleri nelerdir? | HybridSchemaLinker konser tablosunu kaçırdı; STRFTIME('%Y', konser_no) hatası yaptı |
| 47 | `turspider` | `turspider-dev-0042` | answered | `mantık` | 2014 ve 2015 yıllarında konser gerçekleşen stadyumların isimlerini ve konumlarını bulun. | 2014 ve 2015 kesişimi (INTERSECT) yerine WHERE yıl IN ('2014','2015') (birleşim) yazdı |
| 48 | `turspider` | `turspider-dev-0043` | answered | `mantık` | 2014 ve 2015 yıllarında konser gerçekleşmiş stadyumların ismileri ve konumları nerelerdir? | 2014 ve 2015 kesişimi (INTERSECT) yerine WHERE yıl IN ('2014','2015') (birleşim) yazdı |
| 49 | `birdturk` | `0` | answered | `şema_projeksiyon` | Alameda County'deki okullarda K-12 öğrencileri için en yüksek uygun ücretsiz yemek oranı nedir? | oransal formül yerine yuzde_ucretsiz_k_12 ve okullar.ilce = 'Alameda County' (ham değer 'Alameda') seçildi |
| 50 | `birdturk` | `1` | answered | `değer` | Devam okullarındaki 5-17 yaş arası öğrenciler için en düşük üç uygun ücretsiz yemek oranını listeleyin. | 'Devam okulları' için egitimsel_secenek_tipi='Continuation School' yerine durum_tur='Active' kullandı |
| 51 | `birdturk` | `2` | answered | `değer` | Fresno County Eğitim Ofisi'ndeki tüm charter okullarının posta kodunu listeleyin. | ilce_ad='Fresno County Office of Education' yerine ilce_tipi='County Office of Education (COE)' seçti |
| 52 | `birdturk` | `4` | answered | `şema_projeksiyon` | 2000/1/1 tarihinden sonra açılan doğrudan charter fonlu okulların telefon numaralarını listeleyin. | frpm.ozel_fonlama_tipi yerine okullar.finansman_tipi sütunu üzerinden filtreledi |
| 53 | `birdturk` | `5` | answered | `değer` | SAT sınavında Matematik ortalama puanı 400'den yüksek olan kaç okul tamamen sanaldır? | 'Tamamen sanal' (İng. Full virtual = 'F') için yanlış kod 'P' (Part virtual) seçti |
| 54 | `birdturk` | `6` | answered | `mantık` | 500'den fazla SAT sınavına giren öğrenciye sahip okullar arasında, magnet okulları veya magnet programı sunan okulları listeleyin. | WHERE magnet = 1 filtresini atlayıp tüm okulları magnet sütununa göre sıraladı |
| 55 | `birdturk` | `11` | answered | `toplama` | Toplam kaydı 500'ün üzerinde olan okulların kodlarını listeleyin. | kayit_k_12 + kayit_yaslar_5_17 toplamı yerine yalnızca kayit_k_12 > 500 yazdı |
| 56 | `birdturk` | `12` | answered | `mantık` | SAT mükemmeliyet oranı 0.3'ün üzerinde olan okullar arasında, 5-17 yaş arası öğrenciler için en yüksek uygun ücretsiz yemek oranı nedir? | Oran (adet_ge_1500 / sinava_giren_sayisi > 0.3) yerine ham sayı > 0.3 yazdı |
| 57 | `birdturk` | `13` | answered | `mantık` | En yüksek 3 SAT mükemmeliyet oranına sahip okulların telefon numaralarını listeleyin. | Oran yerine ham adet_ge_1500'e göre sıraladı ve r_tipi='D' gereksiz filtresi ekledi |
| 58 | `birdturk` | `15` | answered | `şema_projeksiyon` | Hangi aktif bölge Okuma'da en yüksek ortalama puana sahiptir? | okullar.ilce_2 yerine nces_bolge seçti ve r_tipi='D'/d_adi='Reading' ekledi |
| 59 | `birdturk` | `16` | retry_budget_exhausted | `cot_kesilmesi` | Birleştirilmiş Alameda'da sınava giren öğrenci sayısı 100'den az olan kaç okul vardır? | Model 512 token sınırında <think> bloğunu bitiremeden kesildi (retry_budget_exhausted) |
| 60 | `birdturk` | `17` | answered | `şema_projeksiyon` | Yazma'daki ortalama puanı 499'dan yüksek olan okulları, charter numaralarını göstererek sıralayın. | ortalama_puan_yazma yerine ortalama_puan_okuma filtreledi ve RANK() çıktısını atladı |
| 61 | `birdturk` | `18` | answered | `şema_projeksiyon` | Fresno'da (doğrudan fonlanan) sınava giren öğrenci sayısı 250'den fazla olmayan kaç okul vardır? | frpm.ilce_adi ve ozel_fonlama_tipi yerine okullar.sehir/finansman_tipi kullandı |
| 62 | `birdturk` | `19` | answered | `değer` | Matematik'te en yüksek ortalama puana sahip okulun telefon numarası nedir? | Gereksiz WHERE r_tipi = 'M' filtresi ekledi |
| 63 | `birdturk` | `21` | answered | `şema_projeksiyon` | Los Angeles'ta K-12 için 500'den fazla ücretsiz yemek ancak 700'den az ücretsiz veya indirimli yemek sunan kaç okul vardır? | frpm_sayi_k_12 < 700 yerine yuzde_ucretsiz_k_12 < 700 ve sehir = 'Los Angeles' kullandı |
| 64 | `birdturk` | `22` | answered | `değer` | Contra Costa'da en yüksek sayıda sınava giren öğrenciye sahip okul hangisidir? | sat_skorlari.c_adi = 'Contra Costa' yerine yalnızca okullar.eyalet = 'CA' filtreledi |
| 65 | `birdturk` | `23` | answered | `mantık` | K-12 ve 5-17 yaş arası kayıtlar arasında 30'dan fazla fark olan okulların adlarını listeleyin. Lütfen okulların tam sokak adresini de belirtin. | Fark (k12 - 5_17 > 30) yerine mutlak değer ABS(...) ve LIMIT 30 ekledi |
| 66 | `birdturk` | `24` | answered | `şema_projeksiyon` | K-12'de ücretsiz yemek için uygunluk yüzdesi 0.1'den fazla olan ve sınav puanı 1500'den büyük veya eşit olan sınava giren öğrencilere sahip okulların adlarını belirtin. | '1500+ alan öğrenci (adet_ge_1500 > 0)' yerine ortalama_puan_okuma > 1500 yazdı |
| 67 | `birdturk` | `25` | retry_budget_exhausted | `cot_kesilmesi` | Riverside'da SAT için ortalama matematik puanının ortalaması 400'den büyük olan okulların adlarını belirtin, bu okulların finansman türü nedir? | Model 512 token sınırında <think> bloğunu bitiremeden kesildi (retry_budget_exhausted) |
| 68 | `birdturk` | `26` | answered | `şema_projeksiyon` | Monterey'de 15-17 yaş arası için 800'den fazla ücretsiz veya indirimli yemek sunan liselerin adlarını ve tam iletişim adreslerini belirtin. | Sayı sütunu (ucretsiz_yemek_sayisi_yaslar_5_17) yerine yuzde_ucretsiz_5_17 > 800 ve tam adres eksikleri |
| 69 | `birdturk` | `27` | answered | `zaman` | 1991'den sonra açılan veya 2000'den önce kapanan okulların Yazma'daki ortalama puanı nedir? Okul adlarını puanla birlikte listeleyin. Ayrıca, varsa okulların iletişim numarasını da listeleyin. | strftime('%Y', ...) > '1991' yerine >= '1991-01-01' sınır hatası ve LEFT JOIN yerine INNER JOIN |
| 70 | `birdturk` | `28` | answered | `şema_projeksiyon` | Yerel olarak finanse edilen okulların K-12 kaydı ile 15-17 yaş kaydı arasındaki ortalama farkı göz önünde bulundurarak, bu ortalamanın üzerinde farka sahip okulların adlarını ve DOC türünü listeleyin. | okullar.belge ('DOC türü') yerine frpm.ilce_adi seçti ve okul_tipi filtresi ekledi |
