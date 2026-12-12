# IR Benchmark: öneriler ve açık sorular

Tarih: 12 Aralık 2026
İlgili dosyalar: `IR_benchmark_pipeline.md` (tasarım v2), `kitap_listesi_kararlar.md` (35 kitap, 165 konu)
Ölçülen sistem: `../IR-image-pipeline-1.0` (irpipe). Bu belge pipeline'a dokunmaz. Sadece bu klasördeki benchmark sistemi için öneri verir.

Bu belgedeki her şey öneridir. Karar sizin. Sorular en sonda (bölüm 14).

> **Güncelleme (12 Aralık 2026):** Sorular cevaplandı. Alınan kararlar `IR_benchmark_pipeline.md` v3'te. Bu belge gerekçe olarak duruyor; v3 ile çelişirse v3 geçerli.

---

## 0. Kısa özet

1. **Tasarım belgesinin 2.8 bölümü "IR"yi kızılötesi (infrared) sanmış.** irpipe'ta IR, "intermediate representation" (ara gösterim) demek. FID/KID, termal tutarlılık, white-hot/black-hot gibi metrikler bu proje için geçersiz. Yerine bölüm 8.
2. **irpipe'a giden "prompt" bir konu metni.** `irpipe lesson "topic"` bir ders planlar ve birden çok kare çizer. Yani bir prompt birden çok görüntü üretebilir. Tablolar buna göre değişmeli.
3. **Prompt standardı gerekli.** Ama kaliteyi değil, biçimi standartlaştırın. "Ortalama prompt" yerine ayrıntı seviyesini kontrollü bir eksen yapın (L1 kısa, L2 orta, L3 ayrıntılı).
4. **Tekillik, çeşitlilik demek değil.** Konu, görsel tür, ayrıntı seviyesi ve amaç eksenlerinde kota koyun. Yoksa prompt dağılımı kitapların sayfa sayısını izler.
5. **Her prompt'la birlikte gizli bir "cevap anahtarı" üretin.** Pipeline'a gitmez. VLM hakemi bununla çalışır.
6. **VLM'e tek bir 1–5 puan sordurmayın.** Evet/hayır sorulara bölün. Görüntüden konuyu kör tahmin ettirin. Sürümleri ikili karşılaştırın.
7. **Hakemi de ölçün.** Küçük bir insan puan seti ve bilerek bozulmuş görüntülerle.
8. **Video için şimdiden:** `statik_mi` ve `beklenen_adimlar` alanları, ders düzeyinde küçük bir alt set ve kare bazlı modüler hakem.

---

## 1. Önce düzeltilmesi gereken: IR kızılötesi değil

`IR_benchmark_pipeline.md` bölüm 2.8'de şunlar var:

- "IR gerçekçiliği: gerçek IR görüntü setiyle FID / KID"
- "Termal tutarlılık: sıcak nesneler doğru parlaklıkta mı, polarite (white-hot / black-hot)"
- "CLIP tabanlı metrikler RGB ile eğitildiği için IR'da yanıltıcı olabilir"

Bunlar kızılötesi kamera görüntüleri içindir. irpipe ise şu zinciri çalıştırır:

```
konu → planner (Claude) → lesson_plan.json + kare başına brief.json
     → IR ajanı build_ir.py yazar → ir.json → lir.json → Manim → frame.png
```

Çıktı, Manim ile çizilmiş 2B eğitim karesi: geometri, grafik, formül, etiket.
Bu yüzden 2.8 tamamen yeniden yazılmalı. Önerim bölüm 8'de.

Aynı yanlış anlama 2.2'yi de etkilemiş olabilir: kitapların hepsi dijital doğmuş PDF. OCR gerekmiyor (bkz. bölüm 13).

---

## 2. Pipeline'a ne giriyor, ne çıkıyor

### 2.1 Giriş noktaları

| Komut | Girdi | Neyi ölçer |
|---|---|---|
| `irpipe lesson "topic" [--frames N] [--aspect] [--platform] [--lang]` | Serbest metin konu | Tam zincir: planner + ajan + çizim |
| `irpipe agent brief.json` | Yapılandırılmış brief | Sadece ajan + çizim (planner yok) |
| `irpipe eval matris.toml` | Konu listesi × aspect × model × tekrar | Tam zincir, toplu. `results.json`, `summary.md`, `gallery.html` yazar |

**Önerim:** Ana benchmark `irpipe lesson` seviyesinde olsun. Benchmark prompt'u = konu metni.
Çalıştırmayı kendi küçük runner'ımız yapsın: her prompt için `irpipe lesson "<prompt>" -o data/<prompt_id>/runs/<run_id>/`. Böylece prompt ile çıktı klasörü birebir eşleşir. Pipeline koduna dokunulmaz, sadece CLI çağrılır.

### 2.2 Birim: bir prompt, bir ders, N kare

Tasarım belgesi "1 prompt → 1 görüntü" varsayıyor. irpipe'ta bir prompt bir ders üretir, ders 1–6 kare olur.

Önerim:
- **Ana set:** `--frames 1`. Her prompt tek kare. Görüntü düzeyinde ölçüm. Tablolar basit kalır.
- **Ders alt seti:** ~%10 prompt, `--frames 3` veya `4`. Kareler arası tutarlılık ölçülür (renk, gösterim, anlatı sırası). Bu, video için köprüdür (bölüm 11).
- `images.csv`'ye eklenecek alanlar: `frame_id`, `frame_sirasi`, `purpose` (introduce/define/example/counterexample/summary).

Not: `--frames 1` ile planner neredeyse hep `define` veya `introduce` seçer. Amaç çeşitliliği istiyorsanız prompt'ta açıkça yazılabilir ("a counterexample showing ...").

### 2.3 Dışarıdan görünen çıktılar

Her karede irpipe şunları yazıyor: `frame.png`, `report.json` (READY / hata / uyarılar), `meta.json` (sürümler), `alt.txt`, `brief.json`, `ir.json`, `scene.py`. Ders düzeyinde `lesson.json` (kare durumu, maliyet, tur sayısı, planner'a dönüş).

Bunlar pipeline'ın **çıktıları**. Kaydetmek kapalı kutu ilkesini bozmaz. Önerim: `status`, `cost_usd`, `turns`, `returns` ve süre `images.csv`'ye yazılsın.

**Dikkat: READY, iyi demek değil.** irpipe'ın kontrolleri yapısal: kenar dışı, yazı çakışması, kontrast, yazı boyutu. İçerik doğruluğu ve öğreticilik ölçülmüyor. Örnek: `evals/lessons/.../missing_side/frame.png` READY ve 0 uyarı. Ama karenin büyük kısmı boş, şekil küçük. Benchmark kendi değerlendirmesini yapmalı.

**Doygunluk:** irpipe'ın kendi eval'inde 40 karenin 40'ı READY. Hep geçilen bir benchmark ayırt edici değildir. Zor prompt'lar lazım (bölüm 4).

---

## 3. Prompt standardı ve "ortalama prompt" sorusu

### 3.1 Standart gerekli mi?

Evet. Prompt kalitesindeki rastgele farklar, pipeline farkı gibi görünür. Ölçmek istediğimiz şey pipeline. Prompt'lar kontrollü bir değişken olmalı.

Ama standart, **biçim kuralları ve meta veri** olmalı. Kalite seviyesi değil.

Önerilen zorunlu kurallar:

1. Dil İngilizce (pipeline İngilizce).
2. Tek kavram, tek ana fikir.
3. Kendi başına anlaşılır. "Şekil 3.2'deki gibi", "yukarıdaki örnek" gibi kitaba atıf yok.
4. Kitap metni kopyalanmaz. **Otomatik kontrol:** prompt ile kaynak parça arasında 8 kelime veya daha uzun ortak dizi varsa reddet.
5. Stil talimatı yok: renk, en-boy oranı, yazı tipi, platform. Bunlar koşu parametresi (`--aspect`, `--platform`, `--lang`). Neden: pipeline'ın stil kararlarını da ölçüyoruz.
6. Ayrıntı seviyesine göre uzunluk sınırı (3.2).
7. Sayısal değerler sadece L3'te verilir.
8. Statik 2B bir resimle gösterilebilir olmalı. Değilse etiketlenir (`statik_mi = false`) ve stres setine gider.
9. Bilimsel olarak doğru olmalı. Gizli referansla birlikte kontrol edilir (bölüm 6).

### 3.2 "Ortalama prompt" yazmak mantıklı mı?

Sezgi doğru:
- Gerçek kullanıcı mükemmel prompt yazmaz.
- Çok ayrıntılı prompt, planner'ın işini onun yerine yapar. Ölçüm doyar.

Ama "ortalama" tanımsız. Modele "ortalama yaz" derseniz tutarsız çıkar. Elinizde tek bir sayı kalır, nedenini göremezsiniz.

**Önerim: ayrıntıyı kontrollü bir eksen yapın.** Aynı kavram için 2–3 sürüm:

| Seviye | Ne | Örnek | Uzunluk |
|---|---|---|---|
| L1 kısa | Gerçek kullanıcı gibi, sadece konu | `Bayes' theorem` | 2–10 kelime |
| L2 orta | Konu + açı veya amaç | `Bayes' theorem: why a positive result on a test for a rare disease can still mean you are probably healthy` | 12–35 kelime |
| L3 ayrıntılı | Ne görünmeli, hangi sayılar | `... 1% prevalence, 90% sensitivity, 9% false positive rate; 1000 people split into sick and healthy, then by test result ...` | 35–100 kelime |

Ne kazanırsınız:
- **Ana skor L1 + L2'den.** Gerçekçi kullanım.
- **L3 tavan değeri verir.** Pipeline en iyi koşulda ne yapar.
- **L3 − L1 farkı = prompt hassasiyeti.** Fark küçükse pipeline sağlam. Büyükse planner zayıf.
- irpipe'ta planner kısa konuyu ayrıntılı brief'e çeviriyor. L1, planner'ın bilgisini ve yaratıcılığını ölçer. L3, talimata sadakatini ölçer.

Maliyet: prompt sayısı 2–3 katına çıkar. Ucuz alternatif: tüm kavramlar L2, rastgele %20'lik alt kümede ayrıca L1 ve L3.

"Bilerek kötü prompt" (yazım hatası, belirsiz, çelişkili) ana sete girmesin. İsterseniz ayrı bir "dayanıklılık" alt seti olur.

### 3.3 Prompt'u yazan model

Ayrıntılı tartışma ve model önerisi bölüm 15'te.

---

## 4. Çeşitlilik ve kapsama

Tekillik kontrolü tekrarı engeller. Setin dengeli olmasını sağlamaz.

### 4.1 Sorun: kitap boyları çok farklı

Parça bazlı üretimde prompt sayısı sayfa sayısını izler. University Physics 1 yaklaşık 1000 sayfa, Bézier primer tek bir web sayfası. Sonuç: fizik setin büyük kısmını kaplar, birçok konu birkaç prompt'la kalır.

**Önerim: 165 konu listesini omurga yapın ve kota koyun.**
- Her konu için hedef prompt sayısı. Örnek: öncelik A için 8, B için 6, C ve D için 4.
- Parçalar konulara eşlenir. Bir konunun kotası dolunca o konu için üretim durur.
- Rapor, konu ve alan bazında dengeli olur.

### 4.2 Görsel tür ekseni

Aynı konu farklı görsel türlerle anlatılabilir. Her prompt'a bir `gorsel_tur` etiketi:

| Görsel tür | Örnek |
|---|---|
| Geometrik çizim | üçgen, çember, açılar |
| Fonksiyon grafiği | eksenler, eğri, teğet |
| Vektör diyagramı | toplama, izdüşüm |
| Veri grafiği | histogram, saçılım, dağılım eğrisi |
| Graf / ağaç | düğüm–kenar, BST, olasılık ağacı |
| Algoritma durumu | dizi, yığın, adım tablosu |
| Fiziksel düzenek | serbest cisim, makara, devre, ışın yolu |
| Süreç / akış | durum makinesi, akış şeması |
| Tablo / matris | Cayley tablosu, DP tablosu |
| Küme / sayı doğrusu | Venn, aralıklar |
| Türetme adımları | denklem çözümü |
| Karşılaştırma | iki panel, örnek ve karşı örnek |

irpipe'ın IR şemasında daire, doğru, çokgen, yay, yol, bölge, formül, metin, eksen, graf, küme parantezi ve açı var. Tablo ve 3B için doğrudan bir nesne görünmüyor. Bu türler stres testi olur. İyi bir benchmark pipeline'ın sınırını bulmalı.

### 4.3 Diğer eksenler

- `seviye`: L1 / L2 / L3 (bölüm 3.2)
- `amac`: introduce / define / example / counterexample / summary (irpipe'ın kendi kavramı)
- `zorluk`: temel / orta / ileri
- `gorsel_karmasiklik`: beklenen öğe sayısı, 2–3 / 4–6 / 7+

Hedef: konu × görsel tür × seviye × amaç matrisinde anlamlı hücreleri boş bırakmamak.

### 4.4 Tekillik kontrolü (tasarım 2.4) için öneriler

- **Tüm tabloyu her turda vermek ölçeklenmez.** 2000 prompt × ~40 token = her çağrıda ~80 bin token. Uzun listede model tekrarları kaçırır.
- **Gömme (embedding) ile ön eleme.** Her aday için en benzer 10–20 mevcut prompt bulunur. Claude'a sadece bunlar verilir. Gömme yerel bir modelle yapılabilir (ör. sentence-transformers), ücretsizdir.
- **Tekrarın yazılı tanımı.** Aynı kavram + aynı görsel tür + aynı ana örnek = tekrar. Aynı kavram, farklı görsel tür = tekrar değil, hatta istenir.
- **Konu bazında paralellik.** Farklı konuların prompt'ları birbirinin tekrarı olamaz. Konular paralel, bir konunun içi sıralı çalışır. Tasarımdaki "tamamen sıralı" kısıtı gevşer, süre kısalır.
- **Dondurmadan önce son tarama.** Tüm sette gömme kümeleme + elle örnekleme.
- **Çeşitlilik ölçüsü.** Prompt gömmeleri arasındaki ortalama uzaklık, konu başına küme sayısı. Aynı ölçü çıkan görüntülere de uygulanır (bölüm 8.2).

---

## 5. Kitaplardan prompt üretimi

- **OCR gerekmiyor.** İndirilen PDF'lerin hepsinde metin katmanı var (bölüm 13).
- **Bölümleme için PDF yer imleri (outline).** Başlık tespiti yerine kullanılır. Daha güvenilir.
- **Atılacak kısımlar:** alıştırmalar, cevap anahtarları (OpenStax kitaplarında yüzlerce sayfa), dizin, kaynakça, önsöz. Büyük maliyet tasarrufu.
- **Formüller bozuk çıkar.** pdftotext üsleri, kökleri, kesirleri dağıtır. Claude çoğunu çözer ama risk var. Kitabın asıl rolü kapsam ve doğruluk kaynağı olmak: hangi konular, hangi örnekler, hangi tipik hatalar. Gerekirse kritik sayfalar görüntü olarak gönderilir (pahalı).
- **Kitap şekilleri kopyalanmasın.** Hem telif hem de benchmark "kitaptaki şekli kopyala" yarışına döner. Ama şekil altyazıları "bu konu görselleştirilebilir" sinyali olarak işe yarar.
- **Kontrollü konu sözlüğü.** Modelin serbest yazdığı konu başlıkları dağınık olur ("Derivatives" / "Differentiation"). Rapor kırılımı parçalanır. `konu_no` 165'lik listeden seçilsin. `alt_konu` serbest kalabilir.
- **Kitapsız 8 konu.** Modelin bilgisinden üretilebilir (`book_id = none`, `kaynak = model`). Ya da dışarıda kalır. Soru 14.
- **Kitaplar listedeki konulardan fazlasını içeriyor.** Calculus 1 sadece 10 konuya bağlı ama çok daha fazlasını anlatıyor. Sadece 165 konu mu, kitaptaki her şey mi? Soru 14.

---

## 6. Gizli referans (hakem için cevap anahtarı)

En önemli önerim bu. Her prompt üretilirken, aynı çağrıda pipeline'a **gitmeyen** bir referans da üretilsin:

```json
{
  "prompt_id": "B05-0012",
  "ana_fikir": "When a disease is rare, most positive test results come from healthy people.",
  "beklenen_ogeler": [
    "a population split into sick and healthy groups",
    "each group split by test result",
    "the positive results highlighted"
  ],
  "olgusal_kontroller": [
    "the false positives outnumber the true positives",
    "the group sizes add up to the total"
  ],
  "olmamasi_gerekenler": [
    "P(A|B) shown as equal to P(B|A)"
  ],
  "gorsel_tur": "agac",
  "statik_mi": true,
  "beklenen_adimlar": null
}
```

- Ayrı dosyada durur: `references.jsonl`. Pipeline'a giden prompt'a sızmamalı.
- **Neden:** VLM hakemi "bu iyi mi?" yerine "şu var mı?" sorusuna cevap verir. Daha tutarlı, daha açıklanabilir.
- **Kitabın asıl katkısı burada.** Doğru bilgi ve tipik yanlışlar kitapta yazıyor.
- **L1'de dikkat:** L1 prompt sadece "Bayes' theorem" der. Pipeline başka, ama geçerli bir açı seçebilir. Bu yüzden L1'de `beklenen_ogeler` gevşek tutulur. `olgusal_kontroller` ve `olmamasi_gerekenler` sıkı kalır.
- Referansın kendisi de denetlenmeli: küçük bir örneklem elle kontrol edilir.

---

## 7. Koşu tasarımı

- **`pipeline_etiketi`** = irpipe git commit + `pipeline.toml` hash + planner ve ajan model adları. Pipeline LLM kullandığı için model adı sürümün parçası. irpipe her karede `meta.json` yazıyor (Manim, LaTeX, font sürümleri). Saklayın.
- **Koşu parametreleri prompt'ta değil, koşu tanımında.** `runs.csv`: `run_id, pipeline_etiketi, aspect, platform, lang, frames, tarih`.
- **Tekrar.** LLM aynı girdiye farklı cevap verir. Önerim: tüm set 1 kez, %20'lik alt küme 3 kez. Kararlılık ayrı bir metrik olur.
- **Hatalar kaydedilir.** Zaman aşımı, READY olmayan kare, planner'a dönüş. Tasarımdaki gibi.
- **Kaba bütçe** (irpipe'ın kendi eval özetinden: 40 kare $1.26, yani kare başı ~$0.03; 8 paralel işte 2 karelik bir ders ~3.2 dk): 1000 prompt × 1 kare ≈ $30–40 ve ~5–7 saat. %20 alt küme × 3 tekrar bunun üstüne ~%40 ekler. Abonelikle (`claude -p`) çalışıyorsa asıl sınır kullanım limitleri.
- **Dev / test ayrımı.** Pipeline'ı geliştiren ekip benchmark görüntülerine bakıp pipeline'ı düzeltecek. Bu, pipeline'ın benchmark'a ezber yapmasına yol açar. Önerim: setin %70'i dev (bakılabilir), %30'u test (sadece skor, görüntülere bakılmaz). Konu bazında katmanlı bölünür.
- **Benchmark sürümü.** `benchmark_v1` dondurulurken `prompts.csv` hash'i alınır. Sonra değişmez. Yeni prompt'lar v2'ye girer.

---

## 8. VLM ile değerlendirme

### 8.1 Neden tek puan değil

"1–5 arası puanla" sorusunda hakem tutarsız olur, puanlar 3–4'e yığılır, neyin eksik olduğunu söylemez.

### 8.2 Önerilen katmanlar

**(a) Programatik kontroller.** Ucuz ve kesin.
- Boş veya tek renk kare, yanlış en-boy oranı, çözünürlük.
- Yazı kontrolü: beklenen etiketler görüntüde okunuyor mu? (OCR veya VLM'e yazıları okut, sonra metin eşleştir.)
- Doluluk oranı: karenin ne kadarı kullanılmış? (`missing_side` örneğindeki boşluk sorunu.)
- Algısal hash ile yakın kopya: farklı prompt'lar neredeyse aynı görüntüyü mü üretiyor?
- Düzen şablonu tekrarı: her kare "başlık üstte, şekil solda, formül sağda" mı? Çıktı çeşitliliği ölçülür.

**(b) Soru tabanlı sadakat (TIFA / DSG tarzı).**
- Referanstaki her `beklenen_oge` ve `olgusal_kontrol` bir evet/hayır sorusuna çevrilir. Örnek: "Is the right angle marked?"
- VLM sadece görüntüyü ve soruyu görür.
- Skor = evet oranı. Hangi öğenin eksik olduğu da görülür.
- Bağımlı sorular: "Üçgen var mı?" hayır ise "dik açı işaretli mi?" sorulmaz.

**(c) Kör tanıma.**
- VLM'e sadece görüntü gösterilir, prompt gösterilmez. "Bu görüntü hangi kavramı öğretiyor? Ana fikri ne?"
- Cevap, referanstaki `ana_fikir` ile karşılaştırılır.
- Çoktan seçmeli sürüm: doğru kavram + aynı alandan 3 çeldirici. Doğruluk oranı. Basit, sağlam, oyunlanması zor.
- "Görüntü kendi başına öğretiyor mu?" sorusunu ölçer. Videoda da aynen çalışır.

**(d) Boyutlara bölünmüş, çapalı rubrik.**

| Boyut | Soru |
|---|---|
| Bilimsel doğruluk | Yanlış bilgi, yanlış etiket, yanlış formül var mı? |
| Okunabilirlik | Yazılar okunuyor mu? Çakışma, kesilme var mı? |
| Öğreticilik | Bir öğrenci ana fikri anlatım olmadan anlar mı? Odak belli mi? |
| Görsel düzen | Denge, boşluk, kalabalık, görsel hiyerarşi |
| Yanlış anlama | Görüntü bir yanlış anlamayı besliyor mu? (`olmamasi_gerekenler`) |

- Her puan seviyesinin somut tanımı yazılı olur (1 = ..., 3 = ..., 5 = ...).
- Önce gerekçe, sonra puan. JSON çıktı.
- Kısa ölçek (evet / kısmen / hayır) çoğu zaman 1–5'ten daha tutarlıdır.

**(e) Hata etiketleri.** Hakem her görüntü için hata türlerini sabit bir listeden seçer: eksik öğe, yanlış bilgi, okunmaz yazı, çakışma, kenar dışı, aşırı kalabalık, boş, konu dışı, yanlış ölçek. Rapor alan bazında en sık hataları gösterir. Pipeline geliştiricisine en çok bu yarar.

**(f) İkili karşılaştırma (sürümler arası).**
- Aynı prompt, iki pipeline sürümü. "Hangisi daha iyi?" boyut bazında sorulur.
- Sıra yanlılığına karşı iki sırayla da sorulur. Çelişirse berabere.
- Mutlak puandan daha hassastır. Küçük iyileşmeleri yakalar.

### 8.3 Hakem pratikleri

- **Sabit hakem.** Model sürümü, sıcaklık 0, `judge_prompts/v1.md`. Ham çıktılar saklanır.
- **Hakem pipeline'ın kendi açıklamasını görmez.** irpipe her karede `alt.txt` yazıyor, yani karenin ne gösterdiğini iddia ediyor. Bu hakeme verilmez.
- **Aile yanlılığı.** Planner ve ajan Claude. Hakem de Claude ise kendi tarzını kayırabilir. Mümkünse ikinci bir aileden hakem (ör. Gemini, GPT veya yerel bir Qwen-VL) ve iki hakem arası uyum ölçülür.
- **VLM'lerin zayıf yanları:** kesin geometri okuma (30° mi 35° mi), küçük yazı, sayma. Sorular buna göre yazılır ("işaretli mi", "yaklaşık"). Kesin ölçüm gerekiyorsa programatik yol.
- **Görüntü boyutu.** Çok küçültülürse yazılar okunmaz. Kısa kenar 1080 piksel kalsın.
- **Maliyet.** Kare başı ~3 çağrı (sorular, kör tanıma, rubrik). Tüm sorular tek çağrıda sorulursa daha ucuz, biraz daha az güvenilir.

---

## 9. Hakemi doğrulamak

- **İnsan altın seti.** 100–150 görüntü, katmanlı seçilir (alan × görsel tür × skor aralığı). 2–3 kişi bağımsız puanlar. Önce kişiler arası uyum (Cohen kappa / Krippendorff alfa). Sonra hakem–insan uyumu. Uyumu düşük boyutların otomatik skoru "düşük güven" diye raporlanır.
- **Bilerek bozulmuş görüntüler.** İyi görüntüler üzerinde (PIL ile, pipeline'a dokunmadan): bir etiketi sil, iki etiketi yer değiştir, bir sayıyı değiştir, şekli aynala, bir öğeyi kapat. Hakem bunları yakalıyor mu? Hakemin duyarlılığı böyle ölçülür.
- **Karıştırılmış çiftler.** Prompt A ile görüntü B eşleştirilir. Hakem düşük puan vermeli.
- **Tekrar tutarlılığı.** Aynı görüntü 3 kez puanlatılır. Dalgalanma ölçülür.

---

## 10. Raporlama

- **Kırılımlar:** alan, konu, görsel tür, seviye, amaç, zorluk, `pipeline_etiketi`.
- **Güven aralığı.** Alt gruplar küçük. Bootstrap ile %95 aralık verilir.
- **Sürüm karşılaştırması.** Aynı prompt'lar kullanıldığı için eşli test (eşli bootstrap veya Wilcoxon). "İyileşti" demeden önce.
- **Galeri.** Prompt, görüntü, skorlar ve hakem gerekçesi yan yana. irpipe'ın `gallery.html`'i gibi.
- **Ana tablo birkaç sayı:** başarı oranı, soru tabanlı sadakat, kör tanıma doğruluğu, bilimsel hata oranı, ortalama süre ve maliyet.

---

## 11. Video pipeline'a taşınabilirlik

- **Veri modeli.** Birim "örnek" = prompt → çıktı. `artifacts.csv`: `artifact_id, prompt_id, run_id, tur (image/video), yol, sure`. `scores.csv` `artifact_id` ve isteğe bağlı `zaman_araligi` ile anahtarlanır.
- **Aynı prompt seti.** Görüntü ve video aynı prompt'larla ölçülürse videonun ne kattığı görülür.
- **Şimdiden eklenecek prompt alanları:**
  - `statik_mi`: statik kavram mı, süreç mi? (Sıralama algoritması, dalga yayılması, limit süreç; etiketli bir diyagram statik.)
  - `beklenen_adimlar`: sıralı olaylar. Örnek: "pivot seçilir → dizi bölünür → iki parça ayrı sıralanır".
  - Görüntü benchmark'ında süreç konuları zor alt set olur. Videoda ana set olur.
- **Ders alt seti (bölüm 2.2) videonun statik prototipi.** Kareler arası renk ve gösterim tutarlılığı, anlatı sırası (introduce → define → example → summary).
- **Modüler hakem.** Kare hakemi (bugün) + dizi hakemi (video). Video için:
  - Anahtar kareler (sahne değişimi) alınır, kare hakemi tekrar kullanılır.
  - Dizi hakemi: adım sırası doğru mu? Nesneler kareler boyunca tutarlı mı? Yazılar okunacak kadar ekranda kalıyor mu? Anlatım varsa ses ile görüntü uyumlu mu? Süre 1–2 dk ve 9:16 güvenli alan.
  - Videoyu doğrudan alan VLM'ler var. Ama anahtar kare yöntemi hakem modelinden bağımsızdır.
- **Kör tanıma videoda da çalışır.** "Bu video ne öğretiyor?"
- Video tarafında boyutlara bölünmüş değerlendirme için örnek bir çalışma: VBench. Fikir aynı: tek puan yerine boyutlar.

---

## 12. Tasarım belgesinde değişiklik önerileri

| Bölüm | Şu an | Öneri |
|---|---|---|
| 2.1 | `book_id` = SHA-256 ilk 12 karakter | Kalsın. Yanına okunabilir `kod` (B01) da eklensin. Yeni baskı yeni hash demek |
| 2.2 | OCR | Gerekmiyor, kitaplar dijital |
| 2.3 | Başlık tespiti | PDF yer imleri. Alıştırma ve cevap bölümleri atılır |
| 2.4 | Tüm tablo bağlamda, tamamen sıralı | Gömme ile en benzer 10–20 + konu bazında paralel |
| 2.4 | Serbest konu başlıkları | `konu_no` 165'lik listeden |
| 2.5 | Prompt alanları | + `konu_no, gorsel_tur, seviye, amac, zorluk, statik_mi, split`. Referans ayrı dosyada |
| 2.6 | 1 prompt → 1 görüntü | 1 prompt → ders → N kare. `frame_id`, `status`, `cost_usd`, `turns`, `returns` |
| 2.7 | `data/{book}/{konu}/{alt_konu}/{prompt}` | `data/{prompt_id}/`. Gruplama CSV ile. Model çıktısından gelen slug'lar kırılgan |
| 2.8 | FID/KID, termal, CLIP | Bölüm 8 ve 9 |
| 4 | Telif | + otomatik n-gram kontrolü |

---

## 13. Kitapların indirme durumu (12 Aralık 2026)

**35 kitabın 30'u indi:** 28 PDF `books/pdf/` altında, 2 web kitabı `books/web/` altında. Toplam yaklaşık 19.100 PDF sayfası, ~930 MB.

Dosyalar:
- `books/books.csv`: tasarım 2.1'deki alanlar + `kod`, `bicim`, `indirme_url`, `durum`, `konu_nolari`. `yayin_yili` boş bırakıldı, uydurmamak için.
- `books/sources.tsv`: indirme linkleri ve dosya adları.
- `scripts/kitaplari_indir.sh`: başka bir bilgisayarda aynı kitapları indirir, sonra `books.csv`'yi yeniden üretir.
- `scripts/books_csv.py`: `books.csv`'yi üretir.

Kontrol sonuçları:
- **Hepsinde metin katmanı var.** OCR gerekmiyor.
- **28 PDF'in 26'sında yer imi (outline) var.** B24 (MacKay) ve B25 (Smart) yer imsiz. Bu ikisi içindekiler sayfasından bölümlenir.
- **Boyutlar çok dengesiz.** B18 (D2L) 3251 sayfa ama 7 konuya bağlı. B30 (Chasnov) 115 sayfa, 5 konu. Kota önerisinin (4.1) sebebi bu.
- **Web kitapları:** B22'den sadece kök bulma (bölüm 19) ve sayısal integral (bölüm 21) sayfaları indi. B29 tek bir HTML sayfası.
- **Link değişiklikleri:** Judson'ın eski sitesi (abstract.pugetsound.edu) artık açılmıyor. Yeni adres judsonbooks.org, 2025-08-01 sürümü indi. B16 için Python sürümü, B18 için PyTorch sürümü, B32 için 2020 düzeltilmiş genel sürüm indi.

**Elle indirilmesi gereken 5 kitap.** İndirince `sources.tsv`'deki adla `books/pdf/` altına koyun, sonra `python3 -I scripts/books_csv.py .` çalıştırın.

| Kod | Kitap | Neden olmadı | Nereden |
|---|---|---|---|
| B05 | Blitzstein & Hwang | probabilitybook.net yazarların Google Drive PDF'ine yönlendiriyor. Otomatik indirme PDF yerine sayfa döndü. Not: kitap listesinde "PDF indirilemez" yazıyor ama yazarların sitesi bir PDF'e gidiyor; tarayıcıda bakılmalı | http://probabilitybook.net |
| B06 | OpenIntro Statistics 4e | Ücretsiz PDF sitede bir seçim formunun arkasında | https://www.openintro.org/book/os/ |
| B07 | Africk, Geometry | CUNY sunucusu otomatik isteği reddetti (403) | https://academicworks.cuny.edu/ny_oers/44/ |
| B19 | ISLP | hastie.su.domains bu makineden bağlantı vermedi (zaman aşımı) | https://www.statlearning.com/ |
| B35 | Osborne & Rubinstein | Yayıncı otomatik isteği sınırladı (429). Genişletilmiş 2. baskı 2023, "He" ve "She" sürümleri var | https://www.openbookpublishers.com/product/1159 veya https://library.oapen.org/handle/20.500.12657/63820 |

Bot engellerini aşmaya çalışılmadı.

---

## 14. Sorular

> Cevaplar 12 Aralık 2026'da geldi. Kararlar `IR_benchmark_pipeline.md` v3, bölüm 0'da.

### Başlamadan önce cevap gerekenler
1. **Prompt nereye gidiyor?** `irpipe lesson "konu"` (planner dahil, önerim) mi, `irpipe agent brief.json` (sadece çizen ajan) mı, ikisi ayrı katman olarak mı?
2. **Bir prompt kaç kare?** Ana sette `--frames 1` + ~%10 ders alt seti (`--frames 3–4`) uygun mu?
3. **Kapsam:** Sadece 165 konu mu, yoksa kitaptaki her konu mu? Kitapsız 8 konu için kitapsız prompt üretelim mi?
4. **Ölçek ve erişim:** Hedef kaç prompt (ör. 500 / 1000 / 2000)? Prompt üretimi ve hakem Anthropic API anahtarıyla mı, irpipe gibi `claude -p` aboneliğiyle mi çalışacak?
5. **Ayrıntı seviyeleri:** L1/L2/L3 her kavram için mi, yoksa ucuz sürüm (hepsi L2, %20'de L1 ve L3) mi?

### Değerlendirme
6. Hakem için hangi VLM'lere erişiminiz var? (Claude, Gemini, GPT; yerel model için GPU?)
7. İnsan değerlendirmesine kaç kişi, kaç saat ayırabilirsiniz? (Öneri: 100–150 görüntü × 2–3 kişi.)
8. Pipeline'ın ara çıktıları (`brief.json`, `report.json`, `lesson.json`) teşhis için kullanılabilir mi, yoksa sadece `frame.png` mi? Brief'e bakmak, hatanın planner'da mı ajanda mı olduğunu ayırır.
9. Koşu parametreleri: 9:16 mı (video hedefi), 16:9 mu, ikisi mi? Sadece İngilizce mi, `--lang tr` de ölçülecek mi?
10. Dev/test ayrımı yapalım mı? Pipeline'ı geliştirenler ile benchmark'ı yapanlar aynı kişiler mi?

### Anlamadığım yerler
11. Benchmark sadece irpipe'ın 2B diyagram tarzını mı ölçecek? Yoksa ileride başka görüntü üreticileri (ör. difüzyon modelleri) de ölçülecek mi? Bu, prompt'ların irpipe'a özel mi genel mi yazılacağını belirler. Tasarım belgesindeki kızılötesi metrikleri de bu yüzden soruyorum.
12. Tasarımdaki `konu_basligi`, `alt_konu_basligi` ve `konu` alanlarının farkı ne? 165'lik listedeki "Alan" ve "Konu" ile mi eşleşiyor?
13. Tasarım belgesinin 2.8 bölümünü ben mi yeniden yazayım, yoksa önce bu öneriler üzerine karar mı vereceksiniz?
14. Eksik 5 kitabı siz mi indireceksiniz?

---

## 15. Aynı model ailesi sorunu ve model seçimi (ek, 12 Aralık 2026)

Soru: Pipeline'da planner ve ajan Claude (`pipeline.toml`'da şu an planner Sonnet 5.5, ajan Haiku 5.5; planner Haiku'ya geçebilir). Prompt'ları ve cevap anahtarını da Claude yazarsa, planner L1'i açarken L3'te yazanı zaten düşünebilir. Bu sorun mu?

### 15.1 Sorun nerede

Üç rol var: **üretici** (prompt + cevap anahtarı), **test edilen** (planner + ajan), **hakem** (VLM).

- Üretici ile test edilen aynı aileyse: üretici L3'e modelin "varsayılan" ayrıntısını yazar (Pisagor için 3-4-5 üçgeni gibi). Planner L1'i açınca aynı şeye varır. Cevap anahtarı planner'ın tahminiyle örtüşür. L1 skoru şişer. Pipeline'ın iyiliğini değil, iki Claude'un birbirine benzediğini ölçmüş olursunuz.
- Hakem ile test edilen aynı aileyse: hakem kendi tarzını kayırır. Skorlara doğrudan girer. Bu daha ciddi.
- Planner'ın aynı şeyi düşünmesi tek başına kötü değil. Sorun, bunu "başarı" diye puanlamak.

### 15.2 Çözümler (önem sırasıyla)

1. **Ayrıntıyı kitaptan alın, modelin hayal gücünden değil.** L2 ve L3, kitabın o sayfadaki kendi örneğini, sayılarını ve açısını taşısın. Üreticinin işi yaratmak değil, çıkarmak ve yeniden ifade etmek olur. Planner L1'den kitabın özel örneğini tahmin edemez. L1–L3 farkı gerçek bir bilgi farkı olur. Otomatik kontrol: L3'teki sayılar ve örnek kaynak sayfalarda geçiyor mu?
2. **L1'i model üretmesin.** L1 = 165'lik listedeki konu adı ya da kitabın alt başlığı. İnsan yazımı. Modelin parmak izi kalmaz.
3. **Cevap anahtarını rolüne göre kullanın.**
   - L1'de sadece modelden bağımsız ölçümler: bilimsel doğruluk, yanlış anlama yokluğu, kör tanıma (doğru cevap insan yazımı listeden).
   - L3'te beklenen öğeler = prompt'ta açıkça istenenler. "İstediğini çizdi mi?" sorusu yanlılıktan etkilenmez.
   - "Planner bizim aklımızdakini tahmin etti mi?" diye puan verilmez.
4. **"Varsayılana benzerlik" etiketi.** Haiku'ya sadece L1'i verip "bunu bir kareye nasıl dökersin?" diye sorun (pipeline'ı değil, modeli tek çağrıyla). Bu cevap ile L3 arasındaki benzerlik (embedding) her L3'e etiket olarak yazılır. Filtrelemeyin, etiketleyin. Rapor: pipeline varsayılanına uyan isteklerde mi iyi, uymayanlarda mı?
5. **Yanlılığı ölçün (50–100 kavram).** Aynı kavramların cevap anahtarını iki aile yazsın (Claude ve Gemini). Pipeline'ın skorları iki anahtara göre karşılaştırılır. Fark = yanlılık. Raporda bir sayı olarak durur.
6. **Küçük insan seti.** Ekip 30–50 L1/L2 prompt yazsın. En bağımsız kaynak.
7. **Hakem başka aileden.** Üreticiden daha önemli.

### 15.3 Başka model ne kadar güvenilir

- Kitaptan çıkarma, yeniden yazma ve JSON üretme orta sınıf modeller için kolay bir iş.
- Asıl riskler: cevap anahtarında uydurma bilgi, bozuk JSON, kitaptan kopya.
- Önlemler: her referans alanı kaynak sayfa numarasıyla gelir. Şema ve n-gram kontrolü otomatik. Çapraz denetim: Gemini üretir, Claude Haiku "bu bilgi doğru mu?" diye denetler, anlaşmazlıklar insana gider. Denetleyicinin Claude olması pipeline skorlarını etkilemez, sadece yanlış bilgiyi eler.
- Hiçbir model tek başına güvenilir değil. Bu yüzden insan altın seti (bölüm 9) şart.
- Karar öncesi pilot: 30 parça, iki modelle üretim, 50 prompt'u elle puanlama (doğruluk, çeşitlilik, kopya).

### 15.4 Fiyatlar (USD, 1M token başına, giriş / çıkış)

| Model | Aile | Fiyat | Not |
|---|---|---|---|
| Claude Haiku 5.5 | Anthropic | $0.10 / $0.50 (100K token'a kadar prompt) | Pipeline'ın ajanı |
| Claude Sonnet 5.5 | Anthropic | $2.00 / $10.00 | `pipeline.toml`'daki planner |
| Gemini 2.5 Flash-Lite | Google | $0.10 / $0.40 | Haiku kadar ucuz, ama eski nesil |
| Gemini 3.1 Flash-Lite | Google | $0.25 / $1.50 | |
| Gemini 3.5 Flash-Lite | Google | $0.30 / $2.50 | Ucuz seçenek |
| Gemini 3.8 Flash | Google | $0.75 / $3.75, 31 Aralık 2026'ya kadar. 1 Ocak 2027'den $1.50 / $7.50 | Önerim |
| Qwen3-VL (açık ağırlık, Apache-2.0) | Alibaba | Yerelde ücretsiz, GPU gerekir | 8B/32B: ikinci hakem adayı |
| OpenAI küçük modeller | OpenAI | Resmi API fiyatını doğrulayamadım | Erişiminiz varsa üçüncü aile |

Google'da batch (toplu) çağrılar yarı fiyat. Kaynaklar: Anthropic fiyat tablosu (Kasım 2026), aistudio.google.com/docs/pricing (Aralık 2026).

**Kaba maliyet:** Tüm prompt üretimi ~9M giriş + ~2M çıkış token. Gemini 3.8 Flash ile ~$15 (Ocak 2027'den ~$30), 3.5 Flash-Lite ile ~$8, Haiku ile ~$2. Hakem için 1000 görüntü × 3 çağrı, Flash ile ~$10 civarı. Bu ölçekte fiyat farkı belirleyici değil. Kaliteye göre seçin.

### 15.5 Önerilen düzen

- Pipeline: Claude (değişmez).
- Benchmark tarafı (üretici + hakem): Gemini 3.8 Flash. Pipeline'dan farklı aile.
- Doğruluk denetimi: Claude Haiku 5.5 (sadece yanlış bilgi eleme).
- Hakemin hakemi: insan altın seti. Erişim varsa ikinci hakem olarak Qwen3-VL ya da bir OpenAI modeli.
- Üretici ile hakemin aynı aile olması daha az sorun: hakem sadece açık evet/hayır sorularını cevaplar.
