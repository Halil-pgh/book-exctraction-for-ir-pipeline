# Kitap PDF'lerinden IR Pipeline Benchmark'ı — Tasarım (v2)

> Bu araç, IR görüntü üretim pipeline'ını **ölçmek** için var. Pipeline bir **kapalı kutu** olarak ele alınır: içine prompt girer, dışına görüntü çıkar.
> Geri besleme döngüsü yoktur. Tekillik kontrolünü her iterasyonda model, mevcut tabloyu okuyarak yapar.
>
> **[EK]** ile işaretlenen adımlar önerilen eklemelerdir.

## 1. Genel akış

```mermaid
flowchart TD
    classDef mevcut fill:#EFEFEF,stroke:#5E5E5E,color:#2C2C2C
    classDef ek fill:#E1F5EE,stroke:#0F6E56,color:#085041
    classDef kutu fill:#EFEFEF,stroke:#5E5E5E,color:#2C2C2C,stroke-dasharray:6 4

    A[Kitap PDF'leri<br/>ham kaynak] --> B[EK: Ön işleme<br/>metin çıkarma, OCR, temizlik]
    B --> C[EK: Bölümleme + kaynak izi<br/>bölüm bazlı, sayfa aralığı]
    C --> D[Claude + system prompt<br/>yeni prompt + tekillik kontrolü]
    D --> E[Benchmark prompt tablosu<br/>prompt_id, kitap, konu, alt konu]
    E -. her iterasyonda tablo okunur .-> D
    E --> F[IR pipeline - kapalı kutu<br/>girdi: prompt, çıktı: görüntü]
    F --> G[Prompt ile aynı klasöre kayıt<br/>manifest ile eşleştirme]
    G --> H[EK: Değerlendirme + rapor<br/>prompt–görüntü uyumu, IR kalitesi]

    class A,D,E,G mevcut
    class B,C,H ek
    class F kutu
```

## 2. Adımlar

### 2.1 Kitap PDF'leri
- Her kitaba sabit bir `book_id` ver (ör. dosyanın SHA-256 hash'inin ilk 12 karakteri). Dosya adı değişse de kimlik aynı kalır, aynı kitap iki kez işlenmez.
- `books.csv`: `book_id, kitap_adi, yazar, yayin_yili, sayfa_sayisi, dil, kaynak_yolu, lisans_notu`.

### 2.2 Ön işleme **[EK]**
- Metin katmanı olan PDF'lerde metni doğrudan çıkar, taranmış sayfalarda OCR kullan.
- Tekrarlayan üst ve alt bilgileri, sayfa numaralarını, dizin ve kaynakça sayfalarını temizle.
- Her sayfa için çıktı: `page_no, text, ocr_kullanildi_mi`.
- **Neden:** Temiz girdi daha isabetli prompt üretir, gereksiz sayfaları çıkarmak maliyeti düşürür.

### 2.3 Bölümleme ve kaynak izi **[EK]**
- ~600 sayfayı tek seferde vermek yerine **bölüm / alt bölüm** bazında parçalara ayır. İçindekiler sayfasını veya başlık tespitini kullanabilirsin.
- Her parça: `chunk_id, book_id, bolum_basligi, sayfa_baslangic, sayfa_bitis`.
- Her parça bir **iterasyon** sayılır (bkz. 2.4).
- **Neden:** Çok uzun girdide metnin ortasındaki konuların atlanma riski artar. Her prompt'un hangi sayfalardan geldiği kayda geçer. Hatalı çıkan bir bölüm tek başına yeniden çalıştırılabilir.

### 2.4 Claude + system prompt (tekillik kontrolü dahil)
Her iterasyonda modele şunlar verilir:
1. Sürümlü system prompt (`system_prompts/v1.md` …)
2. O anki kitap parçası
3. **Mevcut prompt tablosu** (tekillik kontrolü için)

Modelden beklenen:
- Parçadaki konuları çıkarması
- Tablodaki prompt'larla **anlamca aynı olanları üretmemesi**
- Kararını gerekçelendirmesi (denetlenebilirlik için)

Önerilen JSON çıktı şeması:
```json
{
  "yeni_promptlar": [
    {
      "konu_basligi": "…",
      "alt_konu_basligi": "…",
      "konu": "…",
      "prompt": "…",
      "kaynak_sayfalar": "112-115"
    }
  ],
  "atlanan_tekrarlar": [
    {
      "aday_prompt": "…",
      "benzedigi_prompt_id": "B3F2A1-0007",
      "gerekce": "…"
    }
  ]
}
```

**Tablo büyüdükçe dikkat edilecekler:**
- Tablonun tamamı yerine sadece gerekli sütunları ver (`prompt_id, konu, alt_konu_basligi, prompt`). Bu, token sayısını ciddi ölçüde azaltır.
- Tablo çok büyürse, yalnızca o parçanın konusuyla ilgili satırları ver (ör. aynı `konu` değerine sahip olanlar).
- System prompt'u ve tablonun sabit kısmını prompt caching ile önbellekte tutabilirsin.
- **Tekillik kontrolü sıralı ilerlemelidir.** Bir iterasyonun sonucu tabloya yazılmadan bir sonraki iterasyon başlamamalı. Aksi halde paralel çalışan iki tur aynı prompt'u üretebilir.
- `atlanan_tekrarlar` listesini `duplicates.csv` dosyasına kaydet. Modelin tekillik kararlarını sonradan elle örnekleyip doğrulayabilirsin.

Her çıktıyla birlikte kaydedilecek çalışma bilgisi: `system_prompt_version, model, chunk_id, tarih`.

### 2.5 Benchmark prompt tablosu
`prompts.csv` (veya `.parquet`):

| Alan | Açıklama |
|---|---|
| `prompt_id` | Benzersiz kimlik |
| `book_id` | Kitap kimliği |
| `kitap_adi` | Kitap ismi |
| `konu_basligi` | Konu başlığı |
| `alt_konu_basligi` | Alt konu başlığı |
| `konu` | Konu |
| `prompt` | Prompt metni |
| `kaynak_sayfalar` | Örn. `112-115` **[EK]** |
| `chunk_id` | Hangi parçadan üretildiği **[EK]** |
| `iterasyon_no` | Hangi turda eklendiği **[EK]** |
| `system_prompt_version` | **[EK]** |
| `model` | Prompt'u üreten model **[EK]** |
| `olusturma_tarihi` | **[EK]** |

Tabloya yazmadan önce basit bir şema kontrolü yap: JSON geçerli mi, zorunlu alanlar dolu mu? Bu bir kalite filtresi değildir, yalnızca bozuk satırların tabloya girmesini önler.

### 2.6 IR pipeline (kapalı kutu)
Pipeline'ın içi bilinmez ve değiştirilmez. Kayıtta sadece dışarıdan görünenler tutulur:

| Alan | Açıklama |
|---|---|
| `image_id` | Benzersiz kimlik |
| `prompt_id` | Girdi prompt |
| `run_id` | Hangi ölçüm koşusu |
| `pipeline_etiketi` | Ölçülen pipeline'ın adı veya sürüm etiketi (ör. `ir-pipe-2026-12`) |
| `dosya_yolu` | Çıktı görüntüsü |
| `sure_sn` | Üretim süresi |
| `durum` | basarili / hata |
| `olusturma_tarihi` | |

- **`pipeline_etiketi` neden önemli:** Pipeline kapalı kutu olsa bile zamanla değişebilir. Bu etiket olmadan farklı haftaların ölçümleri birbiriyle karşılaştırılamaz.
- **İsteğe bağlı:** Pipeline aynı prompt için her seferinde farklı görüntü üretiyorsa, her prompt'u N kez (ör. 3–4) çalıştır. Tek bir şanslı veya şanssız sonuç ölçümü bozmaz.
- Hata alan ya da boş görüntü dönen çağrılar da kaydedilir. Hata oranı da pipeline'ın bir ölçüsüdür.

### 2.7 Prompt ile aynı klasöre kayıt
```
benchmark/
├── books.csv
├── prompts.csv          # ana prompt tablosu
├── duplicates.csv       # modelin atladığı tekrarlar
├── images.csv           # görüntü manifesti
├── scores.csv           # değerlendirme skorları
├── system_prompts/
│   └── v1.md
└── data/
    └── {book_id}/
        └── {konu_slug}/
            └── {alt_konu_slug}/
                └── {prompt_id}/
                    ├── prompt.json
                    └── images/
                        └── {run_id}_{n}.png
```
- Klasörler, prompt'u ve görüntüyü yan yana görmeyi kolaylaştırır. Karşılaştırma ve analiz ise CSV tabloları üzerinden yapılır.

### 2.8 Değerlendirme ve rapor **[EK]**
Aracın asıl amacı burada gerçekleşir: pipeline'ın ne kadar iyi olduğu sayıya dökülür. Geri besleme olmadığı için bu adım akışın son halkasıdır.

`scores.csv`: `image_id, metrik, deger, degerlendirici, tarih`

| Boyut | Öneri |
|---|---|
| Prompt'a uygunluk | Görsel okuyabilen bir model, görüntünün prompt'taki sahneyi ve nesneleri içerip içermediğini 1–5 arası puanlar |
| IR gerçekçiliği | Gerçek IR görüntü setiyle dağılım karşılaştırması (FID / KID) |
| Termal tutarlılık | Sıcak nesneler doğru parlaklıkta mı, polarite (white-hot / black-hot) tutarlı mı? |
| Güvenilirlik | Hata oranı, ortalama üretim süresi |
| İnsan değerlendirmesi | Küçük ve dengeli bir alt kümede uzman puanı. Otomatik metriklerin doğruluğunu kontrol etmek için kullanılır |

Rapordaki kırılımlar: kitap, konu, alt konu ve `pipeline_etiketi` bazında ortalama skorlar. Böylece pipeline'ın hangi konularda zayıf kaldığı ve sürümler arasında nasıl değiştiği görülür.

> Not: CLIP tabanlı metrikler RGB görüntülerle eğitildiği için IR'da yanıltıcı olabilir. Bu metrikleri insan puanlarıyla karşılaştırarak ne kadar güvenilir olduklarını kontrol edin.

## 3. Eklemelerin özet faydası

| Ek | Faydası |
|---|---|
| Ön işleme | Daha temiz girdi, daha düşük maliyet |
| Bölümleme + kaynak izi | Atlanan konu sayısı azalır, kaynak belli olur, kısmi yeniden çalıştırma mümkün olur |
| Tablo ile tekillik + `duplicates.csv` | Tekrar oluşmaz, modelin tekillik kararları denetlenebilir |
| Sürümlü system prompt + JSON | Ölçümler tekrarlanabilir, tablo hatasız dolar |
| `pipeline_etiketi` + `run_id` | Kapalı kutunun farklı sürümleri karşılaştırılabilir |
| Değerlendirme + rapor | Benchmark ölçülebilir bir sonuca dönüşür |

## 4. Dikkat edilecekler
- **Telif:** Prompt'lar kitap metnini kopyalamamalı. Kitaptaki bilgiden türetilmiş, özgün sahne tarifleri olmalı.
- **Sıralı çalışma:** Tekillik kontrolü tabloya dayandığı için iterasyonlar sırayla çalışmalı (bkz. 2.4).
- **Hata kaydı:** Başarısız Claude çağrıları ve pipeline çağrıları `chunk_id` / `prompt_id` ile ayrı bir dosyaya yazılsın. Böylece yeniden denenebilirler.
