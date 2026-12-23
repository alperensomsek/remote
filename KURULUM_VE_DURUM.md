# Remote İş Botu: Yapılanlar ve Sıradaki Adımlar

*23 Aralık 2026 itibarıyla durum*

---

## 1. Proje nerede?

| Ne | Nerede |
|---|---|
| Projenin tamamı | Sohbette gönderilen **`remote-is-botu.zip`** dosyası. Bu dosyayı aç, içindekiler proje. |
| Hedef GitHub reposu | https://github.com/alperensomsek/remote (sen açtın; şu an boş ve public) |
| Daha önceki 285 ilanlık liste | https://claude.ai/artifact/7hBBiJAfL1rpjiwMREjHDD + sohbette gönderilen `is-ilanlari.xlsx` |

Proje şu an yalnızca benim çalıştığım bulut ortamında (`/home/user/remote-is-botu`) ve sana gönderdiğim zip'te duruyor. **GitHub'a henüz yüklenmedi.** Claude'un `alperensomsek/remote` reposuna yazma izni yok. Yüklemeyi sen VS Code'dan yapacaksın (adım 3).

---

## 2. Neler yapıldı?

### 2.1 Taranacak siteler (`taranacak_siteler/` klasörü)

Her site tek tek kayıtlı. Tamamının okunabilir listesi `taranacak_siteler/LISTE.md` dosyasında.

| Dosya | İçerik |
|---|---|
| `sirketler.json` | **1.266 şirket.** Bot her şirketin ilan altyapısını (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Personio, Breezy) kendisi bulur ve ilanları resmi JSON'dan okur. Bulamazsa şirketin kariyer sayfasını Chrome ile açar. Kaynakları aşağıda. |
| `is_panolari.json` | 10 uzaktan iş panosu: Remotive, RemoteOK, Himalayas, Jobicy, We Work Remotely, Working Nomads, Arbeitnow, Jobspresso, Remote.co, EU Remote Jobs |
| `arama_sorgulari.json` | **130 LinkedIn/Indeed araması.** Daha önceki taramada kullandığım sorguların hepsi, üstüne AI trainer, matematik ve Türkçe aramaları. |
| `tarayici_linkleri.json` | **640 link.** ALgpt'deki Polonya iş sitesi aramalarının hepsi ve 341 Varşova şirket kariyer sayfası. Chrome ile taranır. |
| `ai_platformlari.json` | 21 AI eğitimi platformu (Outlier, DataAnnotation, Mercor, Alignerr, Mindrift…). Ayda bir Telegram'a hatırlatılır. |

`sirketler.json`'daki şirketler şu kaynaklardan geldi:
- elle seçilen 138 şirket: AI eğitimi (Scale/Outlier, Snorkel, Alignerr, Mercor, Turing, Toloka, Surge, Invisible…), Türkiye (Insider, Getir, Trendyol, Jotform…), Polonya, Türkçe BPO (TTEC, Concentrix, Teleperformance…)
- açık GitHub listelerinden 600'den fazla uzaktan çalışan şirket
- ALgpt'deki 341 Varşova şirketi
- önceki taramada ilan veren 114 şirket

### 2.2 Eleme kuralları (`filtreler.py`)

ALgpt'deki kuralların hepsi geçerli, üstüne uzaktan çalışma kuralları eklendi.

**Kabul edilen konumlar:**
- Varşova'da ofis veya hibrit iş
- Polonya'dan ya da Türkiye'den uzaktan iş
- Avrupa, EMEA ya da dünya geneli uzaktan iş

**Elenen konumlar:**
- "Remote - US", "must be located in the US", "authorized to work in the US" gibi sadece başka ülkeden yapılabilen uzaktan işler
- Bir ülke listesi ve yanında "Remote" yazan ilanlar, liste Polonya'yı, Türkiye'yi ya da Avrupa'yı içermiyorsa
- Kraków, Gdańsk gibi başka Polonya şehirlerinde ofisli işler
- Türkiye'de ofisli işler (Türkiye'den yalnızca uzaktan iş kabul)

**Dil:**
- Lehçe yazılmış ilan elenir.
- Lehçe şartı olan ilan elenir. "Polish is a plus" diyen ilan elenmez.
- Almanca, Fransızca vb. dil şartı olan ilan elenir.
- Türkçe isteyen ilan artı puan alır.

**ALgpt kuralları** (hepsi elenir):
- Senior, Staff, Lead, Manager gibi kıdemli unvanlar
- Staj ilanları
- 5 yıldan fazla tecrübe isteyen ilanlar
- Java, .NET, SAP, React, Salesforce gibi teknolojiler
- Vatandaşlık veya güvenlik izni şartı

**Sözleşme:**
- Varşova ilanı sadece B2B veriyorsa elenir; UoP ya da zlecenie aranır.
- Uzaktan freelance/contractor işler kabul edilir (Snorkel'deki gibi).

Bu kurallar için 26 test var (`tests/test_filtreler.py`), hepsi geçiyor.

### 2.3 Çevrimdışı AI eşleştirme (`eslestirici.py`)

Hepsi GitHub'ın makinesinde çalışır: API anahtarı, kota ve ücret yok. Üç katman var:

1. **`intfloat/multilingual-e5-large`.** 100'den fazla dil bilen anlamsal model. İlanı CV özetin ve hedef rollerinle karşılaştırır. Hedef roller: compliance, veri analizi, matematik AI trainer, Türkçe dil işleri, KYC/fraud.
2. **`BAAI/bge-reranker-v2-m3`.** Çok dilli yeniden sıralayıcı. CV'nle ilanı yan yana okuyup ayrı bir uygunluk puanı verir.
3. **ALgpt tarzı kural puanı.** Beceri eşleşmesi, başlıktaki rol, Türkçe, matematik, junior olup olmadığı, istenen tecrübe yılı.

Gerçek ilanlarla yapılan ayar testinin sonuçları:

| İlan | Puan |
|---|---|
| Matematik AI Trainer | 97 |
| Junior Data Analyst | 85 |
| Compliance Associate | 79 |
| Türkçe KYC | 70 |
| Aşçı | 12 |

**Puanı 50 ve üstü olan ilanlar Telegram'a gider.**

Profilin `profil.py` dosyasında (ALgpt'deki `profile_data.py`'den alındı, Snorkel deneyimin eklendi). CV değişirse yalnızca bu dosyayı düzenle.

Modeller ilk çalışmada bir kez iner (yaklaşık 4 GB) ve GitHub önbelleğinde saklanır. Model yüklenemezse bot küçük modele, o da olmazsa yalnızca kural puanına geçer; hiçbir durumda durmaz.

### 2.4 Tarayıcı (`tarayici.py`)

ALgpt'nin `scraper.py` dosyası **değiştirilmeden kopyalandı.** Değişen yalnızca iki şey:
- link listesi artık JSON dosyasından okunuyor
- şirket sayfalarında uzaktan işler de kabul ediliyor

Tarayıcının yaptıkları:
- gerçek Chrome'u patchright ile ve görünür modda, sanal ekranda (xvfb) çalıştırır
- çerez butonlarını otomatik tıklar (OneTrust, Cookiebot, "Accept all", "Akceptuj"…)
- Cloudflare'in "Just a moment" sayfası kendiliğinden geçene kadar 25 saniye bekler. Captcha çözmez; captcha çıkarsa arama kartındaki bilgiyle devam eder.
- **sayfa sayfa gezer:**
  - `?page=2` gibi adresle ilerler
  - "Sonraki" ya da "Daha fazla göster" butonuna tıklar
  - LinkedIn'de 10'ar 10'ar ilerler, en fazla 25 sayfa
  - diğer sitelerde en fazla 10 sayfa
  - üst üste 2 sayfada hep daha önce görülmüş ilan çıkarsa durur
- süre dolarsa kaldığı linki hafızaya yazar, ertesi gün oradan devam eder
- Chrome'u her 20 linkte bir yeniden açar, böylece bellek şişmez

### 2.5 Telegram (`notifier.py`)

- Her gün önce bir **özet mesajı** gelir: kaç ilan var ve hangi kovadan (Uzaktan PL/TR, Avrupa/Dünya, Varşova).
- Sonra her ilan için ayrı bir mesaj gelir. Mesajda şunlar var:
  - başlık, şirket ve konum
  - puan ve AI okuma puanı
  - sözleşme türü, maaş, Türkçe etiketi
  - eşleşen becerilerin
  - link
- Bir çalışmada en fazla 120 ilan gönderilir, gerisi ertesi güne kalır.
- **Chat ID gerekmez.** Bota `/start` yazman yeter; bot seni bulup şifreli hafızaya kaydeder.
- 23:00 ile 07:00 arasında gelen mesajlar sessiz bildirimle gelir.

### 2.6 GitHub Actions (`.github/workflows/gunluk.yml`)

- Her gün **02:23'te (Varşova saati)** otomatik çalışır. GitHub bunu bazen birkaç saat geciktirebilir. Elle başlatmak da mümkün.
- Tarama süresi en fazla 300 dakika. Sıra şöyle:
  1. iş panoları
  2. şirket API'leri
  3. LinkedIn/Indeed (en fazla 60 dakika)
  4. Chrome
  5. AI puanlama ve gönderim için 25 dakika ayrılır
- **Güvenlik**, ALgpt'deki düzenin aynısı:
  - bot sadece okuma yetkisiyle çalışır
  - hafıza (`state.json.enc`) şifreli
  - repoya yazma, secret görmeyen ayrı bir işte yapılır
  - action'lar ve paketler sabit sürüme kilitli
  - public loglarda ilan başlığı yazılmaz
- Çalışma yarıda kalırsa Telegram'a uyarı gelir.

### 2.7 Gerçek internette test edilenler

| Durum | Ne |
|---|---|
| ✅ Çalışıyor | Greenhouse (Scale AI 148 ilan, Snorkel 40), Ashby (Mercor 97), Workable, SmartRecruiters, Remotive, RemoteOK, Himalayas, Jobicy, We Work Remotely |
| ✅ Çalışıyor | Uçtan uca deneme: 6.000'den fazla ilan okundu, 151 aday kaldı, 17'si barajı geçti. Telegram mesajları deneme modunda doğru biçimde çıktı. |
| ✅ Çalışıyor | İki AI modeli indi ve çalıştı: 150 ilan yaklaşık 2,5 dakikada puanlandı. |
| ⚠️ Test edilemedi | **Chrome tarayıcı katmanı.** Benim ortamımda Chrome ve o siteler kapalıydı. Kod ALgpt'den aynen alındı ve senin GitHub'ında zaten çalışıyor, ama bu projede ilk kez çalışacak. |
| ⚠️ Test edilemedi | Working Nomads, Arbeitnow, Jobspresso, Remote.co, EU Remote Jobs ve Lever'ın AB sunucusu (ortamım engelliyordu) |
| ⚠️ Sınırlı | **LinkedIn:** 1 aramada 10 ilan geldi, sonra "çok sık istek" (429) uyarısı verdi. Aramaların arasına 8-15 saniye bekleme kondu. GitHub'da ne kadar sonuç döneceğini ilk gerçek çalışma gösterecek. |

---

## 3. Sıradaki adımlar (sırayla)

### Adım 1: Zip'i aç ve VS Code'da aç

1. `remote-is-botu.zip` dosyasını bir klasöre çıkar, örneğin `C:\Users\<sen>\remote`.
2. VS Code'da **File → Open Folder** ile o klasörü aç.
3. `.github` klasörünün göründüğünden emin ol. Günlük otomatik çalışma o klasördeki dosyadan geliyor.

### Adım 2 (isteğe bağlı): Yerelde test

Bilgisayarında **Python 3.13** varsa:

```bash
pip install -r requirements.txt
python -m pytest -q tests
python main.py --dry-run --no-browser --no-jobspy --max-minutes 20
```

`--dry-run` Telegram'a göndermez, sadece ekrana yazar. İlk çalışmada AI modelleri yaklaşık 4 GB iner. Bu adımı atlayabilirsin; GitHub zaten her çalışmada testleri koşturuyor.

### Adım 3: GitHub'a yükle (VS Code terminali)

```bash
git init -b main
git add -A
git commit -m "Remote iş botu: ilk sürüm"
git remote add origin https://github.com/alperensomsek/remote.git
git push -u origin main
```

Yükledikten sonra GitHub sayfasında `.github/workflows/gunluk.yml`, `taranacak_siteler/` ve `main.py` görünmeli. Görünüyorsa yükleme tamam demektir.

### Adım 4: Telegram botunu oluştur

1. Telegram'da **@BotFather**'ı aç ve `/newbot` yaz.
2. Bota bir ad ver (ör. "Remote İş Botu") ve `bot` ile biten bir kullanıcı adı seç (ör. `alperen_remote_is_bot`).
3. BotFather'ın verdiği **token'ı** kopyala. Biçimi şuna benzer: `123456789:AA...`. **Bu token'ı kimseyle ve hiçbir sohbette paylaşma**, Claude dahil.
4. Kendi botunu aç ve **`/start`** yaz. Bu önemli: bot seni bu mesajdan buluyor.

ALgpt'nin Telegram botunu da kullanabilirsin. Ama mesajlar karışmasın diye ayrı bir bot önerilir.

### Adım 5: Hafıza anahtarı (STATE_KEY) üret

VS Code terminalinde:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Çıkan uzun metni kopyala. Bu anahtar botun hafızasını şifreliyor; public repoda başvuru geçmişin bu sayede okunamaz.

### Adım 6: GitHub Secrets'a ekle

GitHub'da repo sayfasında **Settings → Secrets and variables → Actions → New repository secret**:

| Name | Secret |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Adım 4'teki token |
| `STATE_KEY` | Adım 5'teki anahtar |
| `TELEGRAM_CHAT_ID` | *(isteğe bağlı, boş bırakabilirsin)* |

Token'lar yalnızca burada durur; koda, loglara ve repoya asla yazılmaz.

### Adım 7: Actions iznini kontrol et

**Settings → Actions → General** sayfasında:
- **Actions permissions:** "Allow all actions and reusable workflows" seçili olsun.
- **Workflow permissions:** "Read and write permissions" seç. Botun şifreli hafızasını repoya kaydeden adım bu izne ihtiyaç duyar.

### Adım 8: İlk çalışmayı elle başlat

1. Repo sayfasında **Actions** sekmesini aç. "Workflows aren't being run…" uyarısı çıkarsa **Enable** de.
2. Soldan **Remote Is Botu (gunluk)** iş akışını seç.
3. **Run workflow** düğmesine bas. "Tarama süresi" alanını ilk denemede **60** yapabilirsin, sonuç daha hızlı gelir.

İlk çalışmada bilmen gerekenler:
- AI modelleri iner (yaklaşık 4 GB, birkaç dakika). Sonraki çalışmalarda önbellekten gelir.
- 1.266 şirketin ilan altyapısı birkaç güne yayılarak keşfedilir: her çalışmada 300 şirket. Yani ilk 4-5 gün her gün daha fazla şirket taranır.
- Telegram'a önce özet mesajı, sonra ilanlar gelir. AI platformları listesi de ilk gün gelir, sonra ayda bir tekrarlanır.

### Adım 9: İlk çalışmadan sonra kontrol et

- **Actions → çalışma → run-bot → Run bot** logunda **"KAYNAK RAPORU"** bölümü var. Her kaynağın kaç ilan okuduğunu ve kaç aday çıkardığını gösterir. 0 ilan getiren ya da hata veren kaynak varsa bana logu at, düzeltelim. Bu özellikle Chrome katmanı ve LinkedIn için önemli.
- Telegram'a ilan geldi mi? Gelmediyse:
  - Bota `/start` yazdığından emin ol.
  - Ya da `TELEGRAM_CHAT_ID` secret'ını ekle. Değerini öğrenmek için Telegram'da @userinfobot'a yaz.
- Çalışma bitince repoda `state.json.enc` dosyası oluşmalı. Bu, botun şifreli hafızası.

### Adım 10: Ayar (gerekirse)

| İstek | Ne değişecek |
|---|---|
| Daha az ama daha iyi ilan | `config.py` → `MIN_PUAN` değerini 55-60 yap |
| Daha çok ilan | `MIN_PUAN` değerini 45 yap |
| Günlük gönderim sınırı | `config.py` → `GUNLUK_LIMIT` (varsayılan 120) |
| Yeni şirket ekleme | `taranacak_siteler/sirketler.json` (nasıl yapılacağı `taranacak_siteler/README.md` dosyasında) |
| Yeni LinkedIn araması | `taranacak_siteler/arama_sorgulari.json` |
| Bir şirketi hiç görmemek | `config.py` → `BLACK_LIST_COMPANIES` |
| CV / profil değişti | `profil.py` |
| Çalışma saati | `.github/workflows/gunluk.yml` → `cron: '23 1 * * *'` (UTC; Varşova = UTC+1) |

---

## 4. Botu beklemeden kendin yapman gerekenler

Bu platformların ilan API'si yok, o yüzden bot buralara başvuramaz. Profil açıp kimlik doğrulamasını senin yapman gerekiyor:

1. **Outlier.** Polonya ve Türkiye resmi ülke listesinde var; kimlik için **Türk pasaportun yeterli**. https://app.outlier.ai
2. **DataAnnotation.** Matematik/STEM projeleri saatlik $40-125+ ödüyor, ödeme PayPal ile. https://www.dataannotation.tech
3. **Mercor Mathematician Talent Network.** Saatlik $40-75 ödüyor, Snorkel'deki işinin neredeyse aynısı. https://work.mercor.com
4. **Snorkel.** Eski hesabına girip yeni proje var mı bak. Yeni başvuru şu an sadece ABD'den kabul ediliyor.

---

## 5. Sonra yapabileceklerimiz

- ALgpt'deki gibi **ilana özel cover letter ve CV** üretip Telegram mesajına eklemek. ALgpt'deki `letters.py` ve `cv_builder.py` bu bota taşınabilir.
- İlk çalışmanın kaynak raporuna göre çalışmayan siteleri düzeltmek ve yeni kaynak eklemek.
- Telegram'dan komutla ayar değiştirmek, ör. `/puan 60`.
- Alternatif çalıştırma yolları:
  - **Kendi bilgisayarında** Windows Görev Zamanlayıcı ile (ALgpt'deki `run_daily.bat` gibi). Bilgisayarın açık olması gerekir.
  - **Ücretsiz bir Oracle Cloud sunucusunda.** Kurulumu daha uğraştırıcı.

  GitHub Actions şu an en iyi seçenek: public repoda ücretsiz, 4 çekirdek ve 16 GB bellek AI modellerine yetiyor.

---

## 6. Dosya haritası

```
remote/
├── main.py                 # ana akış: topla → ele → AI puanla → Telegram
├── config.py               # ayarlar (puan barajı, limitler, sayfa sınırları)
├── profil.py               # CV özetin, hedef roller, beceriler
├── filtreler.py            # eleme kuralları (konum, dil, kıdem, sözleşme)
├── eslestirici.py          # çevrimdışı AI (e5-large + reranker + kural puanı)
├── tarayici.py             # ALgpt Chrome tarayıcısı (çerez, Cloudflare, sayfalama)
├── notifier.py             # Telegram
├── state.py                # şifreli hafıza (görülen/gönderilen ilanlar)
├── schedule_window.py      # sessiz saatler (ALgpt'den)
├── kaynaklar/
│   ├── ats.py              # Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Personio, Breezy
│   ├── panolar.py          # Remotive, RemoteOK, Himalayas, Jobicy, WWR, RSS'ler
│   └── jobspy_kaynak.py    # LinkedIn + Indeed
├── taranacak_siteler/      # TÜM siteler tek tek (JSON + LISTE.md)
├── scripts/site_listesi_olustur.py   # şirket listesini yeniden üretme aracı
├── tests/test_filtreler.py # 26 test
├── .github/workflows/gunluk.yml      # günlük otomatik çalışma
├── .github/dependabot.yml  # paket güncelleme PR'ları
├── requirements.txt        # yerel kurulum
├── requirements-ci.txt     # GitHub için kilitli sürümler (Python 3.13)
├── .env.example            # yerelde token için şablon (.env asla yüklenmez)
├── README.md               # genel tanıtım
└── KURULUM_VE_DURUM.md     # bu dosya
```
