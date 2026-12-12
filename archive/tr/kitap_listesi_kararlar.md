# Kapsam konuları için kitap listesi: kararlar ve devir notu

Tarih: 12 Aralık 2026
Proje: "A Low-Cost, Highly Controlled AI Pipeline for Educational Video Generation" (bitirme projesi)

Bu dosya bir sohbetin özetidir. Önce biz okuyacağız. Sonra iş başka bir bilgisayarda, başka bir Claude ile devam edecek. O Claude bu dosyayı okuyarak kaldığımız yerden başlayabilmeli.

---

## 1. Yeni Claude için kısa bağlam

- Proje, sayısal dersler için Manim ile 1-2 dakikalık dikey (9:16) eğitim videoları üreten bir pipeline.
- Kapsamdaki konular `kapsam_konular.xlsx` dosyasında. 165 konu var, öncelikleri A, B, C ve D.
  - A: çekirdek konular (matematik, fizik, algoritmalar).
  - B: ikinci halka (ML, sinyal işleme, diferansiyel denklemler, soyut cebir, bulmacalar...).
  - C: biyoloji, kimya, mühendislik ve ekonomiden matematik modelleri.
  - D: 3B gerektirdiği için ikinci plana atılan konular.
- Çalışma tercihleri:
  - Türkçe konuş. Kısa, net, basit cümleler kur.
  - Boşluk doldurma, uydurma. Kullanıcının söylemediği bir şeyi varsaymadan önce sor.
  - Karar kullanıcının. Sen öneri sunarsın.
  - Pipeline'ın kendisi (prompt'lar, anlatım, ekrandaki yazılar) İngilizce.
- Projenin genel hafızası `proje_hafizasi.md` dosyasında. Bu dosya o hafızaya eklenmedi.

## 2. İstek neydi

Kullanıcının isteği şuydu:

1. `kapsam_konular.xlsx` dosyasındaki her konuyu kapsayan İngilizce kitaplar listelenecek.
2. Kitaplar birbirinin konularını mümkün olduğunca kapsamayacak, yani kesişmeyecek.
3. Kitaplar internette ücretsiz PDF olarak bulunabilirse çok iyi olur. Etik olması için yasal ücretsiz kaynaklar tercih edilecek.

## 3. Alınan kararlar

### 3.1 Kesişmeme kuralı

- **Her konu yalnızca tek bir kitaba bağlı.** Liste bu kurala göre kuruldu.
- İki kitap aynı konuyu anlatıyorsa, konu yalnızca birine yazıldı. Diğer kitaptaki ilgili kısım "Not" sütununda belirtildi. Örnek: Sıralama konusu B15'e bağlı. Quick sort ve heap sort B16'da da var, bu Not'ta yazıyor.
- Bir alan için mümkünse tek kitap ya da tek seri seçildi:
  - Kalkülüs: OpenStax Calculus 1–3 (B01–B03)
  - Fizik: OpenStax University Physics 1–3 (B12–B14)
  - Lineer cebir: Interactive Linear Algebra (B04)
  - Olasılık: Blitzstein ve Hwang (B05), istatistik: OpenIntro (B06)
  - Sayılar teorisi ve soyut cebir: Judson (B10)
  - Ayrık matematik: Levin (B09)
  - Algoritmalar: Competitive Programmer's Handbook (B15) ve Open Data Structures (B16)
  - Biyoloji modelleri: Chasnov (B30)

### 3.2 Ücretsiz ve yasal olma kuralı

- Listedeki 35 kitabın hepsi yasal olarak ücretsiz.
- Çoğu açık lisanslı (CC BY, CC BY-SA, CC BY-NC-SA, GNU FDL). Bunlar yasal olarak indirilebilir.
- Korsan kaynak listeye eklenmedi.
- Ücretsiz ama tam açık lisanslı olmayan kitaplar:
  - **B05 Blitzstein:** Yazarlar ücretsiz web sürümü sunuyor, ama PDF indirilemiyor.
  - **B22 Berkeley sayısal yöntemler:** Yalnızca web sürümü var.
  - **B29 Bézier:** Yalnızca web kitabı.
  - **B25 Smart (kriptografi):** Kitabın telif hakkı yazara geri dönmüş, yazar kitabı ücretsiz yayımlamış. Link bir üniversite sayfasındaki kopyaya gidiyor.
  - **B32 Åström ve Murray (kontrol):** Yayıncının izniyle ücretsiz, yalnızca kişisel kullanım için.
  - **B24 MacKay:** Yazar ve yayıncı izniyle ücretsiz, ekranda okuma için.
  - **B15 Laaksonen** ve **B19 ISLR:** Yazarların kendi sitelerinde ücretsiz.

### 3.3 Kapsama durumu

Her konunun kapsaması üç değerden biri:

- **Tam:** Kitap konuyu anlatıyor. 147 konu.
- **Kısmi:** Kitap konunun bir kısmını anlatıyor ya da tam emin olunamadı. 10 konu.
- **Boşluk:** Uygun ücretsiz kitap bulunamadı. 8 konu.

### 3.4 Yapılmayanlar (bilinçli olarak)

- **Bölüm numarası verilmedi.** Kitaplar tek tek açılıp bakılmadı. Bölüm numarası yazmak uydurma riski taşıyordu.
- Boşluk konular için ders notu ya da makale önerilmedi. Liste yalnızca kitaplardan oluşuyor.

## 4. Kitap listesi (35 kitap)

| Kod | Kitap | Yazar(lar) | Konular (No) | Erişim | Lisans | Link |
|---|---|---|---|---|---|---|
| B01 | Calculus Volume 1 | Gilbert Strang, Edwin Herman (OpenStax) | 1, 2, 3, 4, 5, 7, 8, 157, 159, 160 | Ücretsiz PDF + web | CC BY-NC-SA 4.0 | https://openstax.org/details/books/calculus-volume-1 |
| B02 | Calculus Volume 2 | Gilbert Strang, Edwin Herman (OpenStax) | 6, 143 | Ücretsiz PDF + web | CC BY-NC-SA 4.0 | https://openstax.org/details/books/calculus-volume-2 |
| B03 | Calculus Volume 3 | Gilbert Strang, Edwin Herman (OpenStax) | 112, 152, 155, 156, 158 | Ücretsiz PDF + web | CC BY-NC-SA 4.0 | https://openstax.org/details/books/calculus-volume-3 |
| B04 | Interactive Linear Algebra | Dan Margalit, Joseph Rabinoff | 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 36, 151, 153, 154 | Ücretsiz PDF + web | GNU FDL | https://textbooks.math.gatech.edu/ila/ |
| B05 | Introduction to Probability (2nd ed.) | Joseph K. Blitzstein, Jessica Hwang | 19, 20, 21, 22, 23, 24, 25, 26, 27, 30, 150 | Ücretsiz web (PDF indirilemez) | Yazarların izniyle ücretsiz | http://probabilitybook.net |
| B06 | OpenIntro Statistics (4th ed.) | David Diez, Mine Çetinkaya-Rundel, Christopher Barr | 28, 29 | Ücretsiz PDF | CC BY-SA | https://www.openintro.org/book/os/ |
| B07 | Elementary College Geometry | Henry Africk | 31, 33, 34, 35, 39 | Ücretsiz PDF | CC BY-NC-SA 4.0 | https://academicworks.cuny.edu/ny_oers/44/ |
| B08 | Algebra and Trigonometry 2e | Jay Abramson (OpenStax) | 32, 37, 38, 40, 41, 42, 43, 44 | Ücretsiz PDF + web | CC BY 4.0 | https://openstax.org/details/books/algebra-and-trigonometry-2e |
| B09 | Discrete Mathematics: An Open Introduction | Oscar Levin | 45, 50, 51, 52, 53, 54 | Ücretsiz PDF + web | CC BY-SA | https://discrete.openmathbooks.org/ |
| B10 | Abstract Algebra: Theory and Applications | Thomas W. Judson | 47, 48, 49, 123, 124, 125, 126, 127, 128 | Ücretsiz PDF + web | GNU FDL | http://abstract.pugetsound.edu/ |
| B11 | A First Course in Complex Analysis | M. Beck, G. Marchesi, D. Pixton, L. Sabalka | 55, 56, 57 | Ücretsiz PDF + web | Telif yazarlarda, ücretsiz dağıtım | https://matthbeck.github.io/complex.html |
| B12 | University Physics Volume 1 | S. J. Ling, J. Sanny, W. Moebs (OpenStax) | 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 84, 146, 162 | Ücretsiz PDF + web | CC BY 4.0 | https://openstax.org/details/books/university-physics-volume-1 |
| B13 | University Physics Volume 2 | S. J. Ling, J. Sanny, W. Moebs (OpenStax) | 72, 73, 74, 75, 76, 77, 78, 79, 161 | Ücretsiz PDF + web | CC BY 4.0 | https://openstax.org/details/books/university-physics-volume-2 |
| B14 | University Physics Volume 3 | S. J. Ling, J. Sanny, W. Moebs (OpenStax) | 69, 70, 71, 80, 81, 82, 83 | Ücretsiz PDF + web | CC BY 4.0 | https://openstax.org/details/books/university-physics-volume-3 |
| B15 | Competitive Programmer's Handbook | Antti Laaksonen | 85, 86, 87, 90, 91, 92, 93 | Ücretsiz PDF | Yazarın sitesinde ücretsiz | https://cses.fi/book/book.pdf |
| B16 | Open Data Structures | Pat Morin | 88, 89 | Ücretsiz PDF + web | CC BY | https://opendatastructures.org/ |
| B17 | Introduction to Theory of Computation | Anil Maheshwari, Michiel Smid | 122 | Ücretsiz PDF | CC BY-SA 4.0 | https://cglab.ca/~michiel/TheoryOfComputation/ |
| B18 | Dive into Deep Learning | A. Zhang, Z. C. Lipton, M. Li, A. J. Smola | 94, 95, 96, 97, 98, 102, 103 | Ücretsiz PDF + web | CC BY-SA 4.0 | https://d2l.ai/ |
| B19 | An Introduction to Statistical Learning (Python ed.) | G. James, D. Witten, T. Hastie, R. Tibshirani, J. Taylor | 99, 100, 101 | Ücretsiz PDF | Yazarların sitesinde ücretsiz | https://www.statlearning.com/ |
| B20 | Think DSP | Allen B. Downey | 104, 106, 107 | Ücretsiz PDF + web | CC BY-NC-SA 4.0 | https://greenteapress.com/wp/think-dsp/ |
| B21 | Notes on Diffy Qs | Jiří Lebl | 108, 109, 110, 111, 164 | Ücretsiz PDF + web | CC BY-SA | https://www.jirka.org/diffyqs/ |
| B22 | Python Programming and Numerical Methods | Q. Kong, T. Siauw, A. Bayen | 113, 114 | Ücretsiz web (Berkeley) | Yazarların izniyle ücretsiz | https://pythonnumericalmethods.studentorg.berkeley.edu/ |
| B23 | Algorithms for Optimization | Mykel J. Kochenderfer, Tim A. Wheeler | 115 | Ücretsiz PDF | Creative Commons (MIT Press) | https://algorithmsbook.com/optimization/ |
| B24 | Information Theory, Inference, and Learning Algorithms | David J. C. MacKay | 116, 117 | Ücretsiz PDF (ekranda okuma) | Yazar/yayıncı izniyle ücretsiz | https://www.inference.org.uk/itila/book.html |
| B25 | Cryptography: An Introduction (3rd ed.) | Nigel Smart | 118, 119 | Ücretsiz PDF | Telif yazara döndü, yazar ücretsiz yayımladı | https://www.cs.umd.edu/~waa/414-F11/IntroToCrypto.pdf |
| B26 | Lessons in Electric Circuits, Vol. IV – Digital | Tony R. Kuphaldt | 120, 121 | Ücretsiz web + PDF | Design Science License | https://www.allaboutcircuits.com/textbook/digital/ |
| B27 | Lessons in Electric Circuits, Vol. II – AC | Tony R. Kuphaldt | 147 | Ücretsiz web + PDF | Design Science License | https://www.allaboutcircuits.com/textbook/alternating-current/ |
| B28 | Mathematical Recreations and Essays | W. W. Rouse Ball | 131 | Ücretsiz PDF (Gutenberg) | Kamu malı | https://www.gutenberg.org/ebooks/26839 |
| B29 | A Primer on Bézier Curves | Pomax (Mike Kamermans) | 133 | Ücretsiz web kitabı | Ücretsiz çevrimiçi | https://pomax.github.io/bezierinfo/ |
| B30 | Mathematical Biology (lecture notes) | Jeffrey R. Chasnov | 135, 136, 137, 138, 139 | Ücretsiz PDF | CC BY 3.0 HK | https://www.math.hkust.edu.hk/~machas/mathematical-biology.pdf |
| B31 | Chemistry 2e | P. Flowers, K. Theopold, R. Langley, W. R. Robinson (OpenStax) | 140, 141, 142 | Ücretsiz PDF + web | CC BY 4.0 | https://openstax.org/details/books/chemistry-2e |
| B32 | Feedback Systems (2nd ed.) | Karl J. Åström, Richard M. Murray | 144 | Ücretsiz PDF (kişisel kullanım) | Princeton UP izniyle | https://fbsbook.org/ |
| B33 | Engineering Statics: Open and Interactive | Daniel W. Baker, William Haynes | 145 | Ücretsiz PDF + web | CC BY-NC-SA 4.0 | https://engineeringstatics.org/ |
| B34 | Principles of Economics 3e | S. A. Greenlaw, D. Shapiro, D. MacDonald (OpenStax) | 148 | Ücretsiz PDF + web | CC BY 4.0 | https://openstax.org/details/books/principles-economics-3e |
| B35 | Models in Microeconomic Theory | Martin J. Osborne, Ariel Rubinstein | 149 | Ücretsiz PDF (açık erişim) | CC BY-NC-ND 4.0 | https://www.openbookpublishers.com/product/1159 |

## 5. Konu → kitap eşlemesi (165 konu)

"Kitap" sütunu, konunun bağlı olduğu tek kitabın kodudur. "—" kitap olmadığını gösterir.

| No | Öncelik | Alan | Konu | Kitap | Kapsama | Not |
|---|---|---|---|---|---|---|
| 1 | A | Kalkülüs | Limit | B01 | Tam | — |
| 2 | A | Kalkülüs | Türev | B01 | Tam | — |
| 3 | A | Kalkülüs | Türev uygulamaları | B01 | Tam | — |
| 4 | A | Kalkülüs | İntegral | B01 | Tam | — |
| 5 | A | Kalkülüs | Daire alanı | B01 | Tam | Halka yöntemi integralle anlatılır; görsel ispatın kendisi kitapta yok. |
| 6 | A | Kalkülüs | Seriler | B02 | Tam | — |
| 7 | A | Kalkülüs | e sayısı | B01 | Tam | Bileşik faiz ve e^x türevi. |
| 8 | A | Kalkülüs | L'Hôpital | B01 | Tam | — |
| 9 | A | Lineer Cebir | Vektörler | B04 | Tam | — |
| 10 | A | Lineer Cebir | Matris = dönüşüm | B04 | Tam | — |
| 11 | A | Lineer Cebir | Matris çarpımı | B04 | Tam | — |
| 12 | A | Lineer Cebir | Determinant | B04 | Tam | — |
| 13 | A | Lineer Cebir | Gauss eliminasyonu | B04 | Tam | — |
| 14 | A | Lineer Cebir | Lineer denklem sistemi | B04 | Tam | — |
| 15 | A | Lineer Cebir | Nokta çarpım | B04 | Tam | — |
| 16 | A | Lineer Cebir | Ters matris, rank, sıfır uzay | B04 | Tam | — |
| 17 | A | Lineer Cebir | Özvektör ve özdeğer | B04 | Tam | — |
| 18 | A | Lineer Cebir | Baz değişimi | B04 | Tam | — |
| 19 | A | Olasılık ve İstatistik | Temel olasılık | B05 | Tam | — |
| 20 | A | Olasılık ve İstatistik | Koşullu olasılık ve Bayes | B05 | Tam | — |
| 21 | A | Olasılık ve İstatistik | Olasılık ağacı | B05 | Tam | — |
| 22 | A | Olasılık ve İstatistik | Paradokslar | B05 | Tam | — |
| 23 | A | Olasılık ve İstatistik | Dağılımlar | B05 | Tam | — |
| 24 | A | Olasılık ve İstatistik | Merkezi limit teoremi | B05 | Tam | — |
| 25 | A | Olasılık ve İstatistik | Beklenen değer ve yayılım | B05 | Tam | — |
| 26 | A | Olasılık ve İstatistik | Büyük sayılar yasası | B05 | Tam | — |
| 27 | A | Olasılık ve İstatistik | Monte Carlo ile π | B05 | Kısmi | Büyük sayılar yasası ve simülasyon var; π örneği ayrıca anlatılmıyor olabilir. |
| 28 | A | Olasılık ve İstatistik | Korelasyon ve regresyon | B06 | Tam | — |
| 29 | A | Olasılık ve İstatistik | Hipotez testi | B06 | Tam | — |
| 30 | A | Olasılık ve İstatistik | İki değişkenli normal dağılım | B05 | Tam | — |
| 31 | A | Geometri ve Trigonometri | Pisagor | B07 | Tam | — |
| 32 | A | Geometri ve Trigonometri | Birim çember | B08 | Tam | — |
| 33 | A | Geometri ve Trigonometri | Açılar | B07 | Tam | — |
| 34 | A | Geometri ve Trigonometri | Alanlar | B07 | Tam | — |
| 35 | A | Geometri ve Trigonometri | Benzerlik ve Thales | B07 | Tam | — |
| 36 | A | Geometri ve Trigonometri | Geometrik dönüşümler | B04 | Kısmi | Dönme ve yansıma matris olarak var; öteleme ve simetri yok. |
| 37 | A | Geometri ve Trigonometri | Konikler (2B) | B08 | Tam | — |
| 38 | A | Geometri ve Trigonometri | Sinüs ve kosinüs teoremi | B08 | Tam | — |
| 39 | A | Geometri ve Trigonometri | Kutunun köşegeni | B07 | Tam | — |
| 40 | A | Cebir ve Fonksiyonlar | Fonksiyon dönüşümleri | B08 | Tam | — |
| 41 | A | Cebir ve Fonksiyonlar | Kareye tamamlama | B08 | Tam | — |
| 42 | A | Cebir ve Fonksiyonlar | Polinomlar | B08 | Tam | — |
| 43 | A | Cebir ve Fonksiyonlar | Üstel ve logaritma | B08 | Tam | — |
| 44 | A | Cebir ve Fonksiyonlar | Diziler | B08 | Tam | — |
| 45 | A | Cebir ve Fonksiyonlar | Tümevarım | B09 | Tam | — |
| 46 | A | Cebir ve Fonksiyonlar | Eşitsizlikler | — | Boşluk | AM-GM'nin geometrik ispatı için uygun ücretsiz kitap bulunamadı. |
| 47 | A | Sayılar Teorisi ve Ayrık Matematik | Asallar | B10 | Tam | — |
| 48 | A | Sayılar Teorisi ve Ayrık Matematik | EBOB | B10 | Tam | — |
| 49 | A | Sayılar Teorisi ve Ayrık Matematik | Modüler aritmetik | B10 | Tam | — |
| 50 | A | Sayılar Teorisi ve Ayrık Matematik | Fibonacci ve altın oran | B09 | Tam | — |
| 51 | A | Sayılar Teorisi ve Ayrık Matematik | Pascal üçgeni | B09 | Tam | — |
| 52 | A | Sayılar Teorisi ve Ayrık Matematik | Sayma | B09 | Tam | — |
| 53 | A | Sayılar Teorisi ve Ayrık Matematik | Diğer | B09 | Tam | Güvercin yuvası, kümeler, Venn. İkilik sistem B26'da. |
| 54 | A | Sayılar Teorisi ve Ayrık Matematik | Euler formülü V−E+F=2 | B09 | Tam | — |
| 55 | A | Karmaşık Sayılar | Karmaşık düzlem | B11 | Tam | — |
| 56 | A | Karmaşık Sayılar | Euler formülü | B11 | Tam | — |
| 57 | A | Karmaşık Sayılar | Birimin n'inci kökleri | B11 | Tam | — |
| 58 | A | Fizik: Klasik Mekanik | Kinematik | B12 | Tam | — |
| 59 | A | Fizik: Klasik Mekanik | Newton yasaları | B12 | Tam | — |
| 60 | A | Fizik: Klasik Mekanik | Çembersel hareket | B12 | Tam | — |
| 61 | A | Fizik: Klasik Mekanik | İş ve enerji | B12 | Tam | — |
| 62 | A | Fizik: Klasik Mekanik | Momentum | B12 | Kısmi | Çarpışmalar var; π sayan bloklar yok. |
| 63 | A | Fizik: Klasik Mekanik | Tork ve denge | B12 | Tam | — |
| 64 | A | Fizik: Klasik Mekanik | Salınım | B12 | Tam | — |
| 65 | A | Fizik: Klasik Mekanik | Kütle çekimi | B12 | Tam | — |
| 66 | A | Fizik: Dalgalar ve Optik | Dalga türleri | B12 | Tam | — |
| 67 | A | Fizik: Dalgalar ve Optik | Dalga olayları | B12 | Tam | — |
| 68 | A | Fizik: Dalgalar ve Optik | Doppler etkisi | B12 | Tam | — |
| 69 | A | Fizik: Dalgalar ve Optik | Girişim | B14 | Tam | — |
| 70 | A | Fizik: Dalgalar ve Optik | Işık yolu | B14 | Tam | — |
| 71 | A | Fizik: Dalgalar ve Optik | Mercek ve aynalar | B14 | Tam | — |
| 72 | A | Fizik: Elektrik ve Manyetizma | Elektrostatik | B13 | Tam | — |
| 73 | A | Fizik: Elektrik ve Manyetizma | Devreler | B13 | Tam | — |
| 74 | A | Fizik: Elektrik ve Manyetizma | Manyetizma | B13 | Tam | — |
| 75 | A | Fizik: Termodinamik | Kinetik teori | B13 | Tam | — |
| 76 | A | Fizik: Termodinamik | Gaz yasaları | B13 | Tam | — |
| 77 | A | Fizik: Termodinamik | Hız dağılımı | B13 | Tam | — |
| 78 | A | Fizik: Termodinamik | Entropi | B13 | Tam | — |
| 79 | A | Fizik: Termodinamik | Isı iletimi (1B) | B13 | Tam | — |
| 80 | A | Fizik: Modern | Özel görelilik | B14 | Tam | — |
| 81 | A | Fizik: Modern | Radyoaktif bozunma | B14 | Tam | — |
| 82 | A | Fizik: Modern | Bohr modeli | B14 | Tam | — |
| 83 | A | Fizik: Modern | Fotoelektrik olay | B14 | Tam | — |
| 84 | A | Fizik: Akışkanlar | Basit akışkanlar | B12 | Tam | — |
| 85 | A | Algoritmalar ve Veri Yapıları | Arama | B15 | Tam | — |
| 86 | A | Algoritmalar ve Veri Yapıları | Sıralama | B15 | Tam | Bubble, merge, counting. Quick ve heap sort B16'da. |
| 87 | A | Algoritmalar ve Veri Yapıları | Teknikler | B15 | Tam | — |
| 88 | A | Algoritmalar ve Veri Yapıları | Veri yapıları | B16 | Tam | — |
| 89 | A | Algoritmalar ve Veri Yapıları | Ağaçlar | B16 | Tam | BST, heap. Metin trie'si B15'te. |
| 90 | A | Algoritmalar ve Veri Yapıları | Özyineleme | B15 | Tam | Geri izleme (N-vezir). Hanoi B28'de. |
| 91 | A | Algoritmalar ve Veri Yapıları | Graf algoritmaları | B15 | Tam | — |
| 92 | A | Algoritmalar ve Veri Yapıları | Dinamik programlama | B15 | Tam | Sırt çantası, edit distance. LCS ayrıca anlatılmıyor olabilir. |
| 93 | A | Algoritmalar ve Veri Yapıları | Karmaşıklık | B15 | Tam | Big-O burada; P ve NP B17'de. |
| 94 | B | Sinir Ağları ve ML | Temel öğrenme | B18 | Kısmi | Gradyan inişi var; klasik perceptron kısa geçiliyor. |
| 95 | B | Sinir Ağları ve ML | Kayıp yüzeyi | B18 | Tam | — |
| 96 | B | Sinir Ağları ve ML | Ağın yapısı | B18 | Tam | — |
| 97 | B | Sinir Ağları ve ML | Geri yayılım | B18 | Tam | — |
| 98 | B | Sinir Ağları ve ML | Çıktı katmanı | B18 | Tam | — |
| 99 | B | Sinir Ağları ve ML | Klasik yöntemler | B19 | Tam | — |
| 100 | B | Sinir Ağları ve ML | PCA | B19 | Tam | — |
| 101 | B | Sinir Ağları ve ML | Aşırı öğrenme | B19 | Tam | — |
| 102 | B | Sinir Ağları ve ML | Görüntü | B18 | Tam | — |
| 103 | B | Sinir Ağları ve ML | Dil modelleri | B18 | Tam | — |
| 104 | B | Sinyal İşleme ve Fourier | Fourier serisi | B20 | Tam | — |
| 105 | B | Sinyal İşleme ve Fourier | Epicycle'lar | — | Boşluk | Epicycle çizimi ders kitaplarında yok; Fourier temeli B20'de. |
| 106 | B | Sinyal İşleme ve Fourier | Örnekleme | B20 | Tam | — |
| 107 | B | Sinyal İşleme ve Fourier | Konvolüsyon ve filtreleme | B20 | Tam | — |
| 108 | B | Diferansiyel Denklemler | Yön alanı | B21 | Tam | — |
| 109 | B | Diferansiyel Denklemler | Temel modeller | B21 | Tam | — |
| 110 | B | Diferansiyel Denklemler | Faz uzayı | B21 | Tam | — |
| 111 | B | Diferansiyel Denklemler | Euler yöntemi | B21 | Tam | — |
| 112 | B | Çok Değişkenli Kalkülüs | Kısmi türev ve gradyan | B03 | Tam | — |
| 113 | B | Sayısal Analiz ve Optimizasyon | Kök bulma | B22 | Tam | — |
| 114 | B | Sayısal Analiz ve Optimizasyon | Sayısal integral | B22 | Tam | — |
| 115 | B | Sayısal Analiz ve Optimizasyon | Optimizasyon | B23 | Tam | — |
| 116 | B | Bilgi Kuramı, Kodlama, Kriptografi | Bilgi | B24 | Tam | — |
| 117 | B | Bilgi Kuramı, Kodlama, Kriptografi | Hata yakalama | B24 | Tam | — |
| 118 | B | Bilgi Kuramı, Kodlama, Kriptografi | Klasik şifreler | B25 | Tam | — |
| 119 | B | Bilgi Kuramı, Kodlama, Kriptografi | Açık anahtar | B25 | Tam | — |
| 120 | B | Sayısal Mantık ve Hesaplama | Mantık devreleri | B26 | Tam | — |
| 121 | B | Sayısal Mantık ve Hesaplama | Sayı temsili | B26 | Kısmi | İkilik, onaltılık, ikiye tümleyen var; kayan nokta zayıf. |
| 122 | B | Sayısal Mantık ve Hesaplama | Hesaplama modelleri | B17 | Tam | — |
| 123 | B | Soyut Cebir | Simetri grupları | B10 | Tam | — |
| 124 | B | Soyut Cebir | Cayley tablosu | B10 | Tam | — |
| 125 | B | Soyut Cebir | Devirli gruplar | B10 | Tam | — |
| 126 | B | Soyut Cebir | Permütasyonlar | B10 | Tam | — |
| 127 | B | Soyut Cebir | Alt grup ve Lagrange | B10 | Tam | — |
| 128 | B | Soyut Cebir | Sonlu cisimler | B10 | Tam | — |
| 129 | B | Bulmacalar | Moser'in çember problemi | — | Boşluk | Moser'in çember problemi için ücretsiz kitap bulunamadı. |
| 130 | B | Bulmacalar | Satranç tahtası | — | Boşluk | Köşeleri kesik satranç tahtası için ücretsiz kitap bulunamadı. |
| 131 | B | Bulmacalar | Klasik bulmacalar | B28 | Kısmi | Josephus ve Hanoi var; iki ip yakma yok. |
| 132 | B | Bulmacalar | Kelimesiz ispatlar | — | Boşluk | Kelimesiz ispatlar (Nelsen) ücretsiz değil. |
| 133 | B | Bilgisayar Grafiği | Bezier eğrileri | B29 | Tam | — |
| 134 | B | Bilgisayar Grafiği | Rasterleştirme | — | Boşluk | Bresenham için ücretsiz ders kitabı bulunamadı; ders notları var. |
| 135 | C | Biyoloji (matematik modeli) | Popülasyon | B30 | Tam | — |
| 136 | C | Biyoloji (matematik modeli) | Av-avcı | B30 | Tam | — |
| 137 | C | Biyoloji (matematik modeli) | Salgın | B30 | Tam | — |
| 138 | C | Biyoloji (matematik modeli) | Genetik | B30 | Kısmi | Diploid genetik var; Hardy-Weinberg başlıkta adıyla geçmiyor. |
| 139 | C | Biyoloji (matematik modeli) | Biyoinformatik | B30 | Tam | — |
| 140 | C | Kimya (nicel) | Kinetik | B31 | Tam | — |
| 141 | C | Kimya (nicel) | Asit-baz | B31 | Tam | — |
| 142 | C | Kimya (nicel) | Gazlar | B31 | Tam | — |
| 143 | C | Kimya (nicel) | Farmakokinetik | B02 | Kısmi | Ayrı kitap yok; matematiği geometrik seri (B02). |
| 144 | C | Mühendislik | Kontrol | B32 | Tam | — |
| 145 | C | Mühendislik | Statik | B33 | Tam | — |
| 146 | C | Mühendislik | Mekanizmalar | B12 | Kısmi | Makara ve Hooke var; dişli oranları zayıf. |
| 147 | C | Mühendislik | Elektrik | B27 | Tam | — |
| 148 | C | Ekonomi ve Oyun Kuramı | Para ve piyasa | B34 | Tam | Arz-talep. Bileşik faiz B01'de. |
| 149 | C | Ekonomi ve Oyun Kuramı | Oyun kuramı | B35 | Tam | — |
| 150 | C | Ekonomi ve Oyun Kuramı | Karar verme | B05 | Tam | — |
| 151 | D | Lineer Cebir | 3B dönüşümler | B04 | Tam | — |
| 152 | D | Lineer Cebir | Çapraz çarpım | B03 | Tam | — |
| 153 | D | Lineer Cebir | 3×3 determinant | B04 | Tam | — |
| 154 | D | Lineer Cebir | Düzlemler | B04 | Tam | — |
| 155 | D | Çok Değişkenli Kalkülüs | Yüzeyler | B03 | Tam | — |
| 156 | D | Çok Değişkenli Kalkülüs | Katlı integraller | B03 | Tam | — |
| 157 | D | Kalkülüs | Dönel cisimler | B01 | Tam | — |
| 158 | D | Çok Değişkenli Kalkülüs | Vektör kalkülüsü | B03 | Tam | — |
| 159 | D | Geometri ve Trigonometri | Katı cisimler | B01 | Kısmi | Hacimler B01'de; Platonik cisimlerin neden 5 tane olduğu B09'da (düzlemsel graflar). |
| 160 | D | Geometri ve Trigonometri | Küre yüzey alanı | B01 | Tam | Dönel yüzey alanı ile küre. |
| 161 | D | Fizik: Elektrik ve Manyetizma | Elektromanyetik dalga | B13 | Tam | — |
| 162 | D | Fizik: Klasik Mekanik | Açısal momentum | B12 | Tam | — |
| 163 | D | Soyut Cebir | Rubik küpü | — | Boşluk | Rubik küpü ve grup teorisi için ücretsiz kitap seçilmedi. |
| 164 | D | Dinamik Sistemler | Lorenz çekeri | B21 | Tam | — |
| 165 | D | Diğer | Kuaterniyonlar, kristal yapılar | — | Boşluk | Kuaterniyonlar ve kristal yapılar için kitap seçilmedi. |

## 6. Kitap bulunamayan 8 konu

| No | Konu | Neden |
|---|---|---|
| 46 | Eşitsizlikler (AM-GM'nin geometrik ispatı) | Uygun ücretsiz kitap bulunamadı. |
| 105 | Epicycle'lar | Ders kitaplarında yok. Fourier temeli B20'de. |
| 129 | Moser'in çember problemi | Ücretsiz kitap bulunamadı. |
| 130 | Köşeleri kesik satranç tahtası | Ücretsiz kitap bulunamadı. |
| 132 | Kelimesiz ispatlar | Bilinen kitap (Nelsen) ücretsiz değil. |
| 134 | Rasterleştirme (Bresenham) | Ücretsiz ders kitabı bulunamadı. Üniversite ders notları var. |
| 163 | Rubik küpü | Ücretsiz kitap seçilmedi. |
| 165 | Kuaterniyonlar, kristal yapılar | Kitap seçilmedi. |

Bu konuların çoğu bulmaca ya da tek bir video konusu. Ders kitaplarında ya hiç geçmiyorlar ya da onları anlatan kitaplar ücretsiz değil.

## 7. Doğrulanmayanlar (dikkat)

- Kitapların içeriği genel olarak doğrulandı: içindekiler sayfaları, yayıncı sayfaları ve açık ders kitabı kütüphaneleri tarandı. Ama her alt başlık kitabın içinde tek tek aranmadı.
- Şu konularda alt başlığın kitapta olduğundan emin değiliz. Not sütununda "olabilir" diye işaretli:
  - 27 Monte Carlo ile π (B05)
  - 92 LCS (B15)
  - 138 Hardy-Weinberg (B30)
- B21'deki Lorenz çekeri (164): Kitapta "Chaos" bölümü olduğu doğrulandı. Lorenz sisteminin o bölümde anlatıldığı tahmin.
- Linkler Aralık 2026'da kontrol edildi. Bazı yazar sayfaları zamanla taşınabilir.
- Bölüm numarası yok. Gerekirse ilgili kitap açılıp bakılmalı, tahminle yazılmamalı.

## 8. Dosyalar ve nerede durduğu

- **Claude Sheet (çevrimiçi tablo):** "Kapsam konuları için ücretsiz İngilizce kitap listesi"
  https://claude.ai/artifact/2pn6xTr7jnNiQgxphAqcoA
  İki sekmesi var: "Kitaplar" ve "Konu eşlemesi". Bu dosyadaki 4. ve 5. bölümlerle aynı içerik. Sheet şimdilik yalnızca sahibine açık. Arkadaşın görebilmesi için paylaşılması gerekir.
- **Bu md dosyası:** Aynı içeriğin okunabilir hali ve kararların açıklaması.
- Kaynak dosya: Projedeki `kapsam_konular.xlsx`. Konu numaraları ve adları bu dosyadan alındı.

## 9. Açık kalanlar / sıradaki olası adımlar

Bunlar öneri, karar verilmedi:

1. Bu listenin projeye (`proje_hafizasi.md` içine ya da ayrı bir not olarak) kaydedilip kaydedilmeyeceği.
2. Boşluk kalan 8 konu için kitap dışı kaynak (ders notu, makale) aranıp aranmayacağı.
3. Kısmi konular için ikinci bir kitap eklenip eklenmeyeceği. Eklenirse kesişmeme kuralı biraz gevşer.
4. Kitapların pipeline'da nasıl kullanılacağı henüz konuşulmadı. Örneğin Planner'a kaynak olarak mı verilecek? Bunu kullanıcıya sormadan varsayma.
