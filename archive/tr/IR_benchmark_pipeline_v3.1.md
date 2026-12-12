# Kitap PDF'lerinden IR Pipeline Benchmark'ı — Tasarım (v3.1)

> Bu araç, ders kitaplarından "dersi anlamadım" prompt'ları üretir ve bir görüntü üreticisini bu prompt'larla **ölçer**.
> Şu an ölçülen sistem irpipe (`../IR-image-pipeline-1.0`). irpipe bir **kapalı kutu**: içine prompt girer, dışına görüntü çıkar. Koduna dokunulmaz.
> Benchmark **genel**dir: aynı prompt seti başka görüntü üreticileriyle ve ileride video pipeline'ıyla da kullanılır.
>
> v2 arşivde: `arsiv/IR_benchmark_pipeline_v2.md`. Gerekçeler: `benchmark_oneriler.md`.

**IR burada "intermediate representation" (ara gösterim) demek, kızılötesi değil.** v2'deki FID/KID, termal tutarlılık ve white-hot/black-hot metrikleri kaldırıldı.

## 0. Kararlar (12 Aralık 2026, son güncelleme aynı gün)

| Konu | Karar |
|---|---|
| Amaç | Matematiksel altyapısı olan STEM konularında, pipeline'ın hangi konuları kapsadığını ölçmek |
| Girdi | Kullanıcının seçtiği klasördeki ders PDF'leri, sayısı ne olursa olsun. Mevcut 35 kitap sadece test için |
| Prompt türü | Öğrenci ağzından "dersi anlamadım" prompt'u. İngilizce |
| Ayrıntı seviyeleri | Her kavram için L1, L2 ve L3 (bölüm 2.4) |
| Üretici model | `claude -p` (abonelik). Model parametreyle seçilir |
| Ölçülen giriş | `irpipe lesson "<prompt>" --frames 1` |
| En-boy oranı | Hem 9:16 hem 16:9 |
| Dil | Sadece İngilizce (`--lang en`) |
| Ara çıktılar | Kullanılmaz. Sadece son görüntü ölçülür |
| Hakem (VLM) | Qwen3-VL-235B-A22B-Instruct, **OpenRouter** üzerinden (bölüm 2.9) |
| Prompt sayısı | Kavram sayısını kitaplar belirler. İsteğe bağlı üst sınır çalıştırırken girilir |
| İnsan seti | İsteğe bağlı. Yapılmayabilir |
| Yanlılık önlemleri | `benchmark_oneriler.md` 15.2'deki hepsi kabul edildi |
| Ekip | Pipeline'ı geliştirenler ile benchmark'ı yapanlar aynı 2 kişi |
| Dev/test ayrımı | **Yok.** Bütün kavramlar ölçülür. Görüntüleri 2 kişi tek tek kontrol eder (bölüm 2.10) |
| Kod | `irbench` paketi, bu klasörde. Kullanım: `README.md` |

## 1. Genel akış

```mermaid
flowchart TD
    classDef adim fill:#EFEFEF,stroke:#5E5E5E,color:#2C2C2C
    classDef yeni fill:#E1F5EE,stroke:#0F6E56,color:#085041
    classDef kutu fill:#EFEFEF,stroke:#5E5E5E,color:#2C2C2C,stroke-dasharray:6 4

    S[Başlat<br/>klasör seç, PDF'leri bekle] --> A[Kitap PDF'leri]
    A --> B[Ön işleme<br/>metin çıkarma, temizlik]
    B --> C[Bölümleme<br/>PDF yer imleri, kaynak izi]
    C --> D[Kavram + prompt üretimi<br/>claude -p: L1 / L2 / L3 + gizli referans]
    D --> K[Kontroller<br/>şema, kopya, sayılar, doğruluk]
    K --> E[Tekillik<br/>embedding top-k + claude -p]
    E --> P[prompts.csv + references.jsonl]
    P --> F[Adaptör: irpipe lesson<br/>--frames 1, 9:16 ve 16:9]
    F --> G[Görüntü kaydı<br/>images.csv]
    G --> H[Değerlendirme<br/>Qwen3-VL + programatik]
    H --> R[Kapsama raporu<br/>alan / konu / kavram]

    class A,B,C,G adim
    class S,D,K,E,P,H,R yeni
    class F kutu
```

## 2. Adımlar

### 2.0 Başlatma

- Araç açılınca bir **klasör seçme penceresi** açılır (zenity veya tkinter; ekran yoksa terminalden yol sorulur).
- Klasörde PDF yoksa araç **bekler**. Klasördeki PDF sayısını gösterir. Kullanıcı hazır olunca Enter'a basar.
- Klasördeki tüm PDF'ler işlenir. Sayı sınırı yok.
- Çalıştırma parametreleri (sorulur veya bayrakla verilir):
  - `--max-kavram N`: isteğe bağlı üst sınır. Verilmezse tüm kavramlar kullanılır.
  - `--model`: üretici model (varsayılan `claude-sonnet-5-5`).
  - `--aspect`: varsayılan `9:16,16:9`.
  - `--tekrar`: her prompt kaç kez çalıştırılsın (varsayılan 1).
- Her çalıştırma `calismalar/<ad>/` altında bir klasör açar. Yarıda kalan iş kaldığı yerden devam eder.

### 2.1 Kitaplar

- `book_id` = dosyanın SHA-256 hash'inin ilk 12 karakteri. Dosya adı değişse de kimlik aynı kalır.
- `books.csv`: `book_id, kitap_adi, yazar, yayin_yili, sayfa_sayisi, dil, kaynak_yolu, lisans_notu`.
- Kitap adı ve yazar PDF meta verisinden ya da ilk sayfalardan okunur. Bulunamazsa boş kalır, uydurulmaz.

### 2.2 Ön işleme

- Metin `pdftotext` ile çıkarılır. Test kitaplarının hepsinde metin katmanı var. OCR gerekmez. Metni olmayan bir PDF gelirse uyarı verilir ve atlanır.
- Tekrarlayan üst/alt bilgiler, sayfa numaraları, "Access for free at openstax.org" gibi satırlar temizlenir: sayfanın ilk ve son 3 satırında, sayfaların en az %15'inde tekrar eden satırlar atılır.
- **Atılan bölümler:** alıştırmalar, cevap anahtarları, dizin, kaynakça, önsöz, "Key Terms", "Key Equations", "Chapter Review" gibi özetler. Yer imi başlıklarına göre bulunur.
- **Bilinen sorun: formüller kayboluyor.** OpenStax PDF'lerinde satır içi formüller metne hiç çıkmıyor. Örnek: Calculus Volume 1, Example 4.1'de "radius is 3 cm" metinde yok, sadece sayfa görüntüsünde var. Çözüm 2.4'te.
- Sayfa başına çıktı: `page_no, text, bos_mu`.

### 2.3 Bölümleme ve kaynak izi

- Bölümler **PDF yer imlerinden** (outline) çıkarılır. Test kitaplarının 28 PDF'inden 26'sında yer imi var.
- Yer imi derinliği kitaba göre seçilir: bölümlerin sayfa ağırlıklı ortanca uzunluğu 15 sayfayı geçmeyen en sığ derinlik. Çoğu kitapta bu alt bölüm (section) seviyesidir.
- Aynı sayfada başlayan yer imleri (bölüm, "Outline", "Introduction") tek parça olur.
- Yer imi yoksa sabit 8 sayfalık pencereler kullanılır (test kitaplarında B24 ve B25). İçindekiler sayfasını okuma yapılmadı.
- Bir parça = bir alt bölüm. 25 sayfadan uzun bölümler 12 sayfalık parçalara, 60.000 karakterden uzun parçalar sayfa sınırından bölünür.
- Atılan bölümler başlığın tamamına bakılarak bulunur ("Exercises", "Chapter Review", "Key Concepts and Summary", "Additional Exercises: …" gibi). "Solutions and Colloids" gibi konu başlıkları atılmaz.
- Her parça: `chunk_id, book_id, bolum_basligi, alt_bolum_basligi, sayfa_baslangic, sayfa_bitis`.
- Her parça bir **iterasyon** sayılır. Hatalı çıkan parça tek başına yeniden çalıştırılabilir.

### 2.4 Kavram ve prompt üretimi (`claude -p`)

Her parça için bir `claude -p` çağrısı. Girdi:
1. Sürümlü system prompt (`system_prompts/uretici_v1.md`)
2. Parçanın temiz metni, kitap ve bölüm başlıkları
3. Taksonomideki alan listesi (bölüm 2.5)

Parçalar birbirinden bağımsız üretilir, yani **paralel çalışabilir**. Tekillik ayrı bir adımda yapılır (2.6).

Modelden beklenen, parça başına en fazla 5 kavram:

```json
{
  "kavramlar": [
    {
      "alan": "Physics: Waves and Optics",
      "konu": "Sound",
      "alt_konu": "The Doppler Effect",
      "kavram": "Frequency shift from a moving source",
      "L2": "…",
      "L3": "…",
      "L3_kaynak_sayfalar": "856-857",
      "referans": { "…": "bkz. gizli referans şeması" },
      "gerekce": "…"
    }
  ]
}
```

**Seviyeler:**

| Seviye | Ne | Kim yazar | Uzunluk |
|---|---|---|---|
| L1 | Sadece kavramın adı: `I don't understand <kavram>.` | Şablon. Cümleyi model yazmaz, sadece kavramın kısa adını (2–8 kelime, rakamsız) verir | 4–12 kelime |
| L2 | Kafanın karıştığı nokta. Kitabın anlattığı açıdan | Model, kitaptan | 12–35 kelime |
| L3 | Kitaptaki somut örnek, kendi sayılarıyla | Model, kitaptan | 35–100 kelime |

L1'de `alt_konu` yerine `kavram` kullanılır. Neden: bir alt bölümden 5'e kadar kavram çıkar; `alt_konu` kullanılsaydı bunların L1'i aynı cümle olurdu.

**Prompt kuralları:**
1. İngilizce, öğrenci ağzından.
2. Tek kavram.
3. Kendi başına anlaşılır. "Kitabımda", "Şekil 3.2" gibi atıf yok.
4. Kitap metni kopyalanmaz. L2 veya L3'te kaynakla 8 kelime veya daha uzun ortak dizi varsa reddedilir. Sayılar bu sayıma girmez (L3 kitabın sayılarını aynen kullanmalı). Kavram adı kitabın terimi olabilir.
5. Görsel veya stil talimatı yok: renk, en-boy oranı, "Manim", "frame" yok. Benchmark genel olduğu için prompt hiçbir üreticiye özel olmaz.
6. Sayılar sadece L3'te.
7. L2 ve L3'ün ayrıntısı **kitaptan** gelir, modelin hayal gücünden değil.

**L3 sayıları için:** L3'teki bütün sayılar kaynak sayfaların metninde bulunuyorsa ve üretici eksik sayı bildirmediyse `sayi_dogrulandi = metin`. Değilse L3'ün dayandığı 1–3 sayfa PNG'ye çevrilir. İkinci bir `claude -p` çağrısı bu görüntülere bakıp L3'teki sayıları doğrular (`goruntu`) veya düzeltir (`duzeltildi`). Doğrulanamayan: `dogrulanamadi`. Sayısı olmayan L3: `sayi_yok`. Bu kontrol sadece seçilen kavramlarda yapılır.

**Gizli referans** (`references.jsonl`, pipeline'a asla gitmez):

```json
{
  "kavram_id": "93652b-c0132-2",
  "ana_fikir": "When a sound source moves toward you, the waves in front of it are squeezed, so you hear a higher frequency; behind it they are stretched, so the frequency is lower.",
  "beklenen_ogeler": {
    "L1": [],
    "L2": ["a moving source and a listener", "waves closer together in front, farther apart behind"],
    "L3": ["150 Hz source", "35 m/s source speed", "about 167 Hz approaching", "about 136 Hz receding"]
  },
  "olgusal_kontroller": [
    "the approaching frequency is higher than the source frequency",
    "the receding frequency is lower than the source frequency",
    "the source's own frequency does not change"
  ],
  "olmamasi_gerekenler": [
    "the shift explained by loudness",
    "the horn itself changing its pitch"
  ],
  "kor_tanima": {"dogru": "The Doppler effect", "celdiriciler": ["Wave interference", "Resonance", "Beats"]},
  "statik_mi": true,
  "beklenen_adimlar": null,
  "kaynak": {"book_id": "93652b69c431", "sayfalar": "852-857"}
}
```

- L1'de beklenen öğe yok. L1 sadece modelden bağımsız ölçümlerle değerlendirilir (2.8).
- `statik_mi` ve `beklenen_adimlar` video için (bölüm 5).

**Kontroller** (tabloya yazmadan önce; kalite filtresi değil, bozuk satır engeli):
- JSON geçerli mi, zorunlu alanlar dolu mu?
- 8 kelimelik kopya kontrolü.
- L3 sayıları kaynak sayfalarda var mı (metinde veya sayfa görüntüsünde)?
- **Doğruluk denetimi, başka aileden:** referanstaki `olgusal_kontroller` açık kaynak bir modelle (Qwen) kontrol edilir. Anlaşmazlık `denetim.csv`'ye yazılır.

**Varsayılana benzerlik etiketi:** Pipeline Claude ailesinden. Bu yüzden her seçilen kavram için `claude -p --model claude-haiku-5-5`'e sadece L1 verilir (10 kavram bir çağrıda): "Bunu tek bir resimle nasıl anlatırdın? 2–4 cümle." Bu cevap ile L3 arasındaki embedding benzerliği `varsayilana_benzerlik` olarak yazılır. Filtrelenmez, etiketlenir.

**Yanlılık ölçümü:** Rastgele 100 kavramın referansı ikinci kez, Qwen ile (OpenRouter), aynı kitap metninden yazılır: `references_qwen.jsonl`. Bu kavramların görüntüleri iki referansa göre puanlanır. Fark raporda yer alır.

**Hangi adımda hangi model** (hepsi `irbench.toml`'dan değişir):

| Adım | Model |
|---|---|
| Kavram + prompt üretimi | `claude -p`, claude-sonnet-5-5 |
| L3 sayı kontrolü (sayfa görüntüsü) | `claude -p`, claude-sonnet-5-5 |
| Tekillik, ad birleştirme, kapsam eşleme | `claude -p`, claude-haiku-5-5 |
| Varsayılan sondası | `claude -p`, claude-haiku-5-5 |
| Doğruluk denetimi, ikinci referans | OpenRouter, qwen/qwen3-vl-235b-a22b-instruct |
| Hakem | OpenRouter, qwen/qwen3-vl-235b-a22b-instruct |

Her çıktıyla kaydedilir: `system_prompt_version, model, chunk_id, tarih`.

### 2.5 Taksonomi

Dört seviye:

| Seviye | Kaynağı | Örnek |
|---|---|---|
| `alan` | Sabit, sürümlü liste (`taksonomi.json`) | Physics: Waves and Optics |
| `konu` | Kitabın bölüm başlığı, ortak ada çevrilmiş | Sound |
| `alt_konu` | Kitabın alt bölüm başlığı, ortak ada çevrilmiş | The Doppler Effect |
| `kavram` | Model, parçadan | Frequency shift from a moving source |

- `alan` listesi `kitap_listesi_kararlar.md`'deki 165 konunun "Alan" sütunundan başlar (~30 alan). İngilizce adlarla tutulur.
- Model listeden seçer. Hiçbiri uymazsa `Other` + önerdiği ad. Öneriler raporda listelenir. Kullanıcı onaylarsa `irbench alan-ekle "Ad"` ile listeye eklenir ve taksonomi sürümü artar.
- `konu` ve `alt_konu` farklı kitaplarda farklı yazılır ("Derivatives" / "Differentiation"). Aynı alandaki adlardan embedding benzerliği 0.80'in üstünde olanlar gruplanır; sadece bu gruplar `claude -p`'ye gider, tek kalan ad kendi adını korur. Eşleşmeler `taksonomi_eslesme.csv`'de saklanır.
- Kavram 165'lik listedeki bir konuya karşılık geliyorsa `kapsam_no` doldurulur (`kapsam_listesi.json`, `kitap_listesi_kararlar.md` bölüm 5'ten). Seçimden sonra, seçilen kavramlar için yapılır. Böylece video projesinin kapsamı da ayrıca görülür.

### 2.6 Tekillik

- Üretimden sonra yapılır.
- Her aday kavram için, aynı `alan` içinde kabul edilmiş kavramlar arasından **en benzer 15** tanesi bulunur. Embedding yerel bir modelle yapılır (BAAI/bge-small-en-v1.5, fastembed).
- En yakın benzerlik 0.80'in altındaysa aday modele sorulmadan yeni sayılır. Değilse `claude -p` karar verir.
- `claude -p` adayı bu komşularla karşılaştırır: tekrar mı, değil mi, gerekçesi.
- **Tekrar tanımı:** aynı kavram + aynı ana örnek. Aynı kavramın farklı kitaptan farklı bir açısı tekrar değildir.
- Bir alanın içi sırayla işlenir. Farklı alanlar paralel işlenir.
- Atlananlar `duplicates.csv`'ye yazılır: `aday, benzedigi_kavram_id, gerekce`.
- `--max-kavram` verildiyse, tekillikten sonra kavramlar alan ve konu bazında katmanlı seçilir. Her konudan en az bir kavram kalır. Kalan yerler konuların büyüklüğüne göre dağıtılır; bir konunun içinde alt konulara yayılır. Üst sınır konu sayısından küçükse konular alanlar arasında sırayla alınır. Aynı sınır ve tohum hep aynı seçimi verir (`secim.json`).

### 2.7 Tablolar

`kavramlar.csv`: `kavram_id, book_id, chunk_id, alan, alan_onerisi, konu, alt_konu, konu_kaynak, alt_konu_kaynak, kavram, kapsam_no, kaynak_sayfalar, L3_kaynak_sayfalar, statik_mi, secildi, sayi_dogrulandi, denetim, varsayilana_benzerlik, system_prompt_version, model, olusturma_tarihi`

`prompts.csv`: `prompt_id, kavram_id, seviye (L1/L2/L3), prompt`

- `prompt_id` = `<kavram_id>-L1` gibi.
- `kavram_id` = `<chunk_id>-<parçadaki sırası>`, ör. `93652b-c0132-2`. `chunk_id` = `<book_id ilk 6>-c<parça no>`. Böylece kimlik yeniden çalıştırmada değişmez ve kavramın hangi bölümden geldiği görülür.
- `prompts.csv` ve `references.jsonl` sadece seçilen kavramları içerir. `kavramlar.csv` hepsini içerir (`secildi` sütunu).
- Kontrolden geçmeyen adaylar `reddedilenler.csv`'ye nedenleriyle yazılır.
- Referans ayrı dosyada: `references.jsonl`.

### 2.8 Pipeline koşusu (kapalı kutu)

**Adaptör** fikri: Her ölçülen sistem için küçük bir adaptör var. Prompt'u sisteme verir, görüntüyü geri alır. Prompt seti değişmez. İleride video pipeline'ı için yeni bir adaptör yazılır.

irpipe adaptörü:

```
irpipe lesson "<prompt>" --frames 1 --aspect <9:16|16:9> --lang en -o <geçici klasör> --config <irpipe>/pipeline.toml
```

- irpipe'ın kendi klasöründe ve kendi `.venv`'iyle çalıştırılır (`pipeline.toml` orada).
- Sadece son görüntü (`frame.png`) alınır. Ara çıktılar kullanılmaz, geçici klasör silinir.
- `durum` = çıkış kodu + görüntü var mı: `ok`, `hata`, `zaman_asimi`, `goruntu_yok`. Hata ve boş görüntü de kaydedilir: hata oranı da bir ölçü. Abonelik limiti yüzünden düşen iş `ertelendi` sayılır ve sonraki çalıştırmada yeniden denenir; üst üste 3 limit hatasında koşu durur.
- `run_id` = `pipeline_etiketi` ve parametrelerin kısa hash'i. Aynı pipeline sürümüyle yeniden çalıştırınca kaldığı yerden devam eder; yeni sürüm yeni `run_id` alır.

`images.csv`: `image_id, prompt_id, kavram_id, seviye, aspect, run_id, tekrar_no, kare_no, kare_sayisi, pipeline_etiketi, dosya_yolu, sure_sn, durum, cikis_kodu, olusturma_tarihi`

`runs.csv`: `run_id, pipeline_etiketi, adaptor, parametreler, tarih`

- **`pipeline_etiketi`** = irpipe git commit + `pipeline.toml` hash + planner ve ajan model adları. Bu olmadan farklı haftaların ölçümleri karşılaştırılamaz.
- **Ölçek:** 1000 kavram × 3 seviye × 2 oran = 6000 koşu. Deneme (12 Aralık, 6 koşu, 4 paralel): her koşu 3.5–4 dk, irpipe'ın bildirdiği maliyet $0.08–0.13. Bu hızla 6000 koşu 4 paralel işte ~95 saat, 8 paralel işte ~50 saat. `claude -p` abonelik kullanım limitleri bunu uzatabilir. Koşu parçalar halinde yapılır, kaldığı yerden devam eder.
- **Üretim ölçeği:** Deneme: 20 parça, parça başı ~35 sn ve ~$0.10 (abonelikte API karşılığı). 28 test kitabı ~3250 parça: 4 paralel işte ~8 saat, ~$320 karşılığı.

### 2.9 Değerlendirme (v2'deki 2.8 yerine, yeniden yazıldı)

Değerlendirme sadece görüntüye ve gizli referansa bakar. Pipeline'ın kendi açıklamaları kullanılmaz.

**Hakem modeli: Qwen3-VL-235B-A22B-Instruct, OpenRouter üzerinden** (açık ağırlık, Apache-2.0, pipeline'dan farklı aile).
- Anahtar ortam değişkeninden okunur: `OPENROUTER_API_KEY`. Dosyaya yazılmaz.
- Fiyat ~$0.20 / $0.88 (1M token, giriş / çıkış, Aralık 2026). 6000 görüntü × 3 çağrı ≈ $15–25.
- Görüntü hakeme uzun kenarı en fazla 1280 piksel olacak şekilde gider. `temperature = 0`.
- Hakem modeli ve prompt sürümü her puanla kaydedilir. Sağlayıcı `irbench.toml`'da sabitlenebilir (`saglayici`).
- Yerel 8B model kullanılmıyor.

Görüntü başına 3 hakem çağrısı:
1. **kor_acik:** Sadece görüntü. "Ne öğretiyor?" (açık uçlu), görüntüdeki bütün yazılar, rubrik, referanssız hata etiketleri.
2. **kor_secmeli:** Görüntü + 4 seçenek (doğru kavram + 3 çeldirici, görüntüye göre sabit karışık sıra).
3. **referansli:** Görüntü + prompt + gizli referansın kontrolleri (F: olgusal, M: olmaması gereken, B: beklenen öğe).

Pipeline'ın üretemediği, boş ya da yanlış en-boy oranlı görüntü hakeme gitmeden "kaldı" sayılır.

`scores.csv`: `image_id, olcum, deger, hakem_model, hakem_prompt_surumu, ham_cikti_yolu, tarih`

**Ölçüm katmanları:**

| Katman | Ne | Hangi seviyede |
|---|---|---|
| Programatik | Boş/tek renk görüntü, doğru en-boy oranı, çözünürlük, doluluk oranı, algısal hash ile yakın kopya | Hepsi |
| Kör tanıma | Hakem sadece görüntüyü görür. Çoktan seçmeli: doğru kavram + 3 çeldirici. Ayrıca açık uçlu "ne öğretiyor?" | Hepsi |
| Bilimsel doğruluk | `olgusal_kontroller` ve `olmamasi_gerekenler` evet/hayır soruları | Hepsi |
| Sadakat | `beklenen_ogeler` evet/hayır soruları. Skor = evet oranı | L2, L3 |
| Yazı kontrolü | Hakem görüntüdeki yazıları okur, L3'teki sayılarla eşleştirilir | L3 |
| Rubrik | Okunabilirlik, öğreticilik, görsel düzen. Kısa ölçek: evet / kısmen / hayır. Önce gerekçe, sonra puan | Hepsi |
| Hata etiketleri | Sabit listeden: eksik öğe, yanlış bilgi, okunmaz yazı, çakışma, kenar dışı, aşırı kalabalık, boş, konu dışı | Hepsi |
| İkili karşılaştırma | İki `pipeline_etiketi` aynı prompt'ta yan yana. İki sırayla da sorulur | Sürüm karşılaştırmada |

**Hakemi doğrulamak** (insan seti olmadan):
- **Bozulmuş görüntüler:** İyi görüntülerde bir etiket silinir, sayı değiştirilir, şekil aynalanır, bir öğe kapatılır. Hakem bunları yakalamalı.
- **Karıştırılmış çiftler:** A prompt'unun referansı ile B'nin görüntüsü. Hakem düşük vermeli.
- **Tekrar tutarlılığı:** Aynı görüntü 3 kez puanlanır.
- **Bozulmalar nasıl yapılır:** ayna (yatay çevirme), kapat (ortadaki ~%20'lik alan arka plan rengiyle), etiket_sil ve sayi_degistir. Son ikisi için yazıların kutuları hakem modelinin kendisinden alınır (Qwen3-VL kutu verir, 0–1000 koordinat). Sonuçlar `hakem_dogrulama.csv`'de.
- **İnsan incelemesi:** `rapor/inceleme.html` sayfasında görüntüler tek tek incelenir (bölüm 2.10).

### 2.10 Kapsama raporu ve inceleme

**Bir kavram, bir oranda "geçti"** demek:
kör tanıma doğru **ve** bilimsel hata yok **ve** (L2/L3'te) sadakat ≥ 0.8. Eşik `irbench.toml`'dan değişir. `tekrar` > 1 ise bir seviye, görüntülerinin en az yarısı geçtiyse geçmiş sayılır.

**Kavram kapsaması** (her en-boy oranı için ayrı):

| Durum | Anlamı |
|---|---|
| Tam | L1'de geçti: kısa bir istekle bile anlatabiliyor |
| Kısmi | Sadece L2 ve/veya L3'te geçti: ancak yönlendirilince anlatabiliyor |
| Yok | Hiçbir seviyede geçmedi |
| Eksik | Seviyelerin hepsi henüz ölçülmedi |

Ek işaret: L1 geçip L3 kalırsa "talimata uymuyor".

**Rapor** (`rapor/index.html`):
- Alan → konu → alt konu ağacı. Her düğümde kavram sayısı ve Tam / Kısmi / Yok oranları.
- Kitaplarda hiç kavramı olmayan alanlar da gösterilir: içerik boşluğu.
- Kırılımlar: seviye, en-boy oranı, `pipeline_etiketi`, `varsayilana_benzerlik` grupları.
- Bootstrap ile %95 güven aralığı. Sürüm karşılaştırmasında eşli test.
- Yanlılık ölçümünün sonucu (2.4).
- Galeri: prompt, görüntü, skorlar ve hakem gerekçesi yan yana.

**Dev/test ayrımı yok.** Bütün kavramlar ölçülür. Ezber riskine karşı önlem, görüntülerin 2 kişi tarafından tek tek kontrol edilmesidir.

**Tek tek inceleme** (`rapor/inceleme.html`):
- Görüntü, prompt, beklenen öğeler, kontroller ve hakemin kararı yan yana.
- Kısayollar: `g` geçti, `k` kaldı, `e` emin değilim, ← → gezin. Not yazılabilir.
- Kararlar tarayıcıda saklanır. "CSV indir" ile dosya alınır, `irbench insan-ekle <csv>` ile çalışmaya eklenir (`insan.csv`).
- Rapor, her inceleyen için hakemle uyumu, iki inceleyen arasında Cohen kappa'yı gösterir.

## 3. Klasör yapısı

```
book-exctraction/
├── irbench/                    # benchmark kodu
├── system_prompts/             # üretici prompt'ları (uretici_v1.md ...)
├── judge_prompts/              # hakem prompt'ları
├── irbench.toml                # ayarlar (modeller, eşikler, paralellik)
├── irbench.sh                  # çalıştırıcı (.venv ile)
├── taksonomi.json              # alan listesi, sürümlü
├── kapsam_listesi.json         # video projesinin 165 konusu
├── books/                      # test kitapları (sadece deneme için)
└── calismalar/<ad>/            # bir çalıştırma = seçilen bir PDF klasörü
    ├── ayarlar.json            # bu çalışmanın ayarları (irbench.toml'un üstüne)
    ├── books.csv
    ├── chunks.csv
    ├── metin/{book_id}.jsonl   # sayfa metinleri
    ├── reddedilenler.csv       # kontrolden geçmeyen adaylar
    ├── duplicates.csv
    ├── kavramlar.csv
    ├── secim.json
    ├── prompts.csv
    ├── references.jsonl        # gizli, pipeline'a gitmez
    ├── references_qwen.jsonl   # yanlılık ölçümü için ikinci referans
    ├── denetim.csv
    ├── taksonomi_eslesme.csv
    ├── runs.csv
    ├── images.csv
    ├── scores.csv
    ├── hakem_dogrulama.csv
    ├── insan.csv               # inceleme sayfasından eklenen kararlar
    ├── ikili.csv               # sürüm karşılaştırması (isteğe bağlı)
    ├── hatalar.csv             # başarısız claude -p, hakem ve pipeline çağrıları
    ├── ham/                    # her adımın ham cevapları; yeniden başlatma bunlarla
    ├── rapor/                  # index.html, galeri/, inceleme.html
    └── data/{kavram_id}/{seviye}_{aspect}_{run_id}_{tekrar}_{kare}.png
```

Bir kavramın 3 seviye × 2 oranı aynı klasörde yan yana durur. Analiz CSV tabloları üzerinden yapılır.

## 4. Dikkat edilecekler

- **Telif:** Prompt'lar kitap metnini kopyalamaz. Kitaptaki bilgiden türetilmiş, özgün öğrenci soruları olur. Kitap şekilleri kopyalanmaz.
- **Yeniden başlatma:** Her adım ne yaptığını tabloya yazar. Yarıda kalan iş kaldığı yerden devam eder.
- **Hata kaydı:** Başarısız `claude -p`, hakem ve pipeline çağrıları `hatalar.csv`'ye `chunk_id` / `prompt_id` ile yazılır, yeniden denenebilir.
- **Abonelik limitleri:** Üretim ve pipeline koşusu aynı `claude -p` aboneliğini kullanır. İkisi aynı anda çalışmamalı.
- **Benchmark sürümü:** `benchmark_v1` dondurulurken `prompts.csv` hash'i alınır. Sonra değişmez. Yeni prompt'lar v2'ye girer.

## 5. Video pipeline'a taşınabilirlik

- Prompt seti aynen kullanılır. Yeni bir adaptör yazılır.
- `images.csv` yerine genel bir `artifacts.csv` düşünülebilir: `tur = image / video`.
- `statik_mi` ve `beklenen_adimlar` alanları şimdiden üretiliyor. Videoda adım sırası bunlarla ölçülür.
- Hakem modüler: kare hakemi bugün. Videoda anahtar kareler aynı hakemle puanlanır, ayrıca bir dizi hakemi eklenir (adım sırası, kareler arası tutarlılık, yazının ekranda kalma süresi).
- Kör tanıma videoda da aynen çalışır: "Bu video ne öğretiyor?"

## 6. Açık kalanlar

1. Geçme eşiği (sadakat ≥ 0.8) ilk sonuçlardan sonra ayarlanabilir.
2. Tekillik eşiği (0.80) ve bölümleme hedefi (~15 sayfa) ilk tam çalıştırmadan sonra gözden geçirilebilir.
3. Üretici model varsayılanı `claude-sonnet-5-5`; değiştirilebilir.
4. Eksik 5 test kitabı (B05, B06, B07, B19, B35) elle indirilecek.
