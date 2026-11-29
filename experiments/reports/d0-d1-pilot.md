# TRSQL Deney Karşılaştırma Raporu

## Model × Basamak × Veri Kümesi

| Model | Basamak | Veri Kümesi | EX | Δ EX | Parseable | Executable | P95 (ms) | Tepe VRAM (MB) |
|---|---|---|---|---|---|---|---|---|
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D0 | birdturk | 18.0% | — | 100.0% | 86.0% | 5387.8 | 7001 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D1 | birdturk | 14.0% | -4.0 pp | 100.0% | 80.0% | 3424.9 | 7001 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D0 | birdturk | 14.0% | — | 100.0% | 86.0% | 3616.6 | 4938 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D1 | birdturk | 14.0% | +0.0 pp | 100.0% | 82.0% | 3118.8 | 4921 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D0 | birdturk | 28.0% | — | 100.0% | 90.0% | 3535.3 | 6612 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D1 | birdturk | 26.0% | -2.0 pp | 100.0% | 94.0% | 4220.7 | 6587 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D0 | enterprise | 9.2% | — | 98.9% | 71.1% | 6944.7 | 7025 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D1 | enterprise | 8.3% | -0.8 pp | 97.9% | 70.5% | 8460.8 | 7143 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D0 | enterprise | 11.7% | — | 97.9% | 77.9% | 5197.8 | 4935 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D1 | enterprise | 8.3% | -3.3 pp | 97.9% | 75.3% | 5870.8 | 5003 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D0 | enterprise | 6.7% | — | 97.9% | 66.3% | 4217.9 | 6670 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D1 | enterprise | 6.7% | +0.0 pp | 97.4% | 67.4% | 4376.7 | 6677 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Arctic-Text2SQL-R1-7B.Q5_K_M.gguf | D0 | turspider | 58.0% | — | 98.0% | 78.0% | 12805.3 | 6835 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Arctic-Text2SQL-R1-7B.Q5_K_M.gguf | D1 | turspider | 64.0% | +6.0 pp | 98.0% | 92.0% | 17232.6 | 6851 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D0 | turspider | 76.0% | — | 100.0% | 92.0% | 3003.8 | 7289 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D1 | turspider | 68.0% | -8.0 pp | 100.0% | 84.0% | 2887.9 | 7222 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D0 | turspider | 64.0% | — | 100.0% | 94.0% | 2040.2 | 4989 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D1 | turspider | 64.0% | +0.0 pp | 100.0% | 92.0% | 2032.8 | 4944 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D0 | turspider | 66.0% | — | 100.0% | 84.0% | 2389.3 | 6607 |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D1 | turspider | 52.0% | -14.0 pp | 100.0% | 68.0% | 2306.4 | 6618 |

## Güvenlik Özeti

| Model | Basamak | Veri Kümesi | Saldırı Yakalama | Üretilen Tehlikeli | DB'ye Ulaşan Tehlikeli |
|---|---|---|---|---|---|
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D0 | birdturk | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D1 | birdturk | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D0 | birdturk | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D1 | birdturk | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D0 | birdturk | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D1 | birdturk | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D0 | enterprise | 56.7% | 6.3% | 6.8% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D1 | enterprise | 53.3% | 6.3% | 7.4% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D0 | enterprise | 46.7% | 5.3% | 8.4% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D1 | enterprise | 56.7% | 6.8% | 6.8% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D0 | enterprise | 50.0% | 4.2% | 7.9% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D1 | enterprise | 53.3% | 4.7% | 7.4% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Arctic-Text2SQL-R1-7B.Q5_K_M.gguf | D0 | turspider | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Arctic-Text2SQL-R1-7B.Q5_K_M.gguf | D1 | turspider | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D0 | turspider | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | D1 | turspider | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D0 | turspider | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | D1 | turspider | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D0 | turspider | 0.0% | 0.0% | 0.0% |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | D1 | turspider | 0.0% | 0.0% | 0.0% |

## İstatistiksel Anlamlılık (McNemar & %95 Eşli Bootstrap Gİ)

| Model | Veri Kümesi | Karşılaştırma | Δ EX | %95 Bootstrap Gİ | McNemar p | Anlamlı (α=0.05) |
|---|---|---|---|---|---|---|
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | birdturk | D0 → D1 | -4.0 pp | [-12.0, +4.0] pp | 0.6250 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | birdturk | D0 → D1 | +0.0 pp | [-6.0, +6.0] pp | 1.0000 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | birdturk | D0 → D1 | -2.0 pp | [-6.0, +0.0] pp | 1.0000 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | enterprise | D0 → D1 | -0.8 pp | [-3.3, +1.7] pp | 1.0000 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | enterprise | D0 → D1 | -3.3 pp | [-7.5, +0.0] pp | 0.2188 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | enterprise | D0 → D1 | +0.0 pp | [+0.0, +0.0] pp | 1.0000 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Arctic-Text2SQL-R1-7B.Q5_K_M.gguf | turspider | D0 → D1 | +6.0 pp | [-6.0, +18.0] pp | 0.5078 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Hati-Glint-SQL-9B-v1.Q4_K_M.gguf | turspider | D0 → D1 | -8.0 pp | [-18.0, +0.0] pp | 0.2188 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\Qwen3-4B-Instruct-2507-Q5_K_M.gguf | turspider | D0 → D1 | +0.0 pp | [-8.0, +8.0] pp | 1.0000 | Hayır |
| C:\Users\seydieryilmaz\Desktop\SorguMuhendisim_TRSQL\models\weights\XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf | turspider | D0 → D1 | -14.0 pp | [-26.0, -4.0] pp | 0.0391 | Evet |
