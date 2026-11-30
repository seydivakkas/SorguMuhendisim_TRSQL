# ADR-0015: Türkçe NLP — Morfoloji Farkındalıklı Ayrıştırıcı ve Zemberek Kararı

- **Durum:** Kabul edildi
- **Tarih:** 2026-11-30
- **İlgili AR paketi:** AR-03, AR-09
- **İlgili ilkeler:** 01, 02, 10

## Bağlam
Türkçede sondan eklemeli çekim ekleri, `İ/i` ve `I/ı` harf dönüştürme tuzakları, ASCII yazımlı girdiler (`istanbul`, `odeme`), göreli zaman ifadeleri (`geçen ay`, `2026 üçüncü çeyreği`, `son 90 gün`) ve belirsiz soruların netleştirilmesi (`NEEDS_CLARIFICATION`) L2 katmanında çözülmelidir. Teknoloji adayı olarak JVM tabanlı Zemberek NLP değerlendirmeye alınmıştır (ADR-0010).

## Karar
- Varsayılan L2 motoru olarak **sıfır harici JVM bağımlılıklı, saf Python morfoloji farkındalıklı `RuleBasedTurkishParser`** (`backend/turkish_nlp`) kalıcı olarak seçilmiştir.
- Sağlanan bileşenler: `tr_casefold` (`İ→i`, `I→ı`), Türkçe ek sıyırma ve sözlük normalizasyonu, göreli zaman çözümleyici (`today` enjeksiyonuyla deterministik), sayı sözcüğü çözümleyici, niyet/sıralama/limit çıkarımı ve belirsizlik tespiti (`enable_ambiguity=true`).
- Zemberek entegrasyonu yalnızca isteğe bağlı bir port kancası (`use_zemberek: bool = False`, opsiyonel `jpype` kurulumu yoksa veya kullanıcı tercih etmedikçe devre dışı) olarak korunur; üretim paketine **zorunlu Java/JVM bağımlılığı alınmaz**.

## Sonuçlar
**Olumlu:**
- D3 → D4 geçişinde tüm 6 model×küme kombinasyonunda EX kaybı **%0.00 pp** (`McNemar p = 1.0000`) ile belirsizlik tespiti devreye alınmış, yanıtlanabilir kurumsal sorularda **sıfır yanlış netleştirme (`clarification_false_positive = 0`)** elde edilmiştir.
- `T-16` ([d7-error-analysis.md](../../experiments/reports/d7-error-analysis.md)) hata analizinde 70 D6 hatasının **%0.0'ı (0/70)** Türkçe dil/ek/morfoloji kaynaklı çıkmıştır.
- Saf Python L2 katmanı <1 ms gecikmeyle ve JVM kurulum yükü olmadan konteyner/yerel kurulumda çalışır.

**Olumsuz / bedeli:**
- Sözlükte tanımlı olmayan alan-dışı çok nadir türemiş sözcükler ek sıyırma kurallarıyla kapsanır; belirsizlik tespiti yanıtlanamaz alt kümede bazı soyut/genel soruları model tahminine bırakabilir (`Hati-9B` D6 `enterprise` belirsizlik recall `%54.2`, `clarification_precision = 92.9%`).

## Değerlendirilen alternatifler
| Alternatif | Neden seçilmedi |
|---|---|
| Zorunlu Zemberek NLP (`jpype` + JVM) | Ek JRE/JVM kurulum ve bellek yükü getirir; mevcut D4/T-16 verileri (`0/70` dil hatası) ek karmaşıklığı gereksiz kılar. |

## Doğrulama
- [`2026-11-29-d4-hati-9b-enterprise`](../../experiments/2026-11-29-d4-hati-9b-enterprise/) (`D3→D4 Δ EX = +0.00 pp`, `McNemar p = 1.0000`)
- [`2026-11-29-d4-xiyansql-7b-turspider`](../../experiments/2026-11-29-d4-xiyansql-7b-turspider/)
- [`2026-11-29-d4-xiyansql-7b-birdturk`](../../experiments/2026-11-29-d4-xiyansql-7b-birdturk/)
- [D7 hata analizi](../../experiments/reports/d7-error-analysis.md) (`türkçe_lehçe = 0/70`)
