# Remote İş Botu

Polonya'dan veya Türkiye'den **uzaktan** yapılabilen işleri ve Varşova'da **Lehçe istemeyen** işleri
her gün tarar. Çevrimdışı bir AI modeliyle CV'ne uyanları seçer ve Telegram'a gönderir.
ALgpt'nin (alperensomsek/alperen) kurallarını ve tarayıcı katmanını temel alır.

## Ne tarar?

Hepsi `taranacak_siteler/` klasöründe tek tek kayıtlı ([LISTE.md](taranacak_siteler/LISTE.md)).

| Kaynak | Ne | Nasıl |
|---|---|---|
| 1. İş panoları | Remotive, RemoteOK, Himalayas, Jobicy, We Work Remotely, Working Nomads, Arbeitnow, EU Remote Jobs… | Resmi API / RSS |
| 2. Şirketler (1.200+) | Scale AI, Snorkel AI, Alignerr, Mercor, Turing, Toloka, Anthropic, GitLab, Deel, Kraken, Insider, Docplanner, TTEC… ve açık listelerden uzaktan çalışan yüzlerce şirket | İlan altyapısı (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Personio, Breezy) otomatik bulunur, resmi JSON'dan okunur |
| 3. LinkedIn + Indeed | 130 arama: Türkçe işler, AI trainer, matematik, KYC/AML, veri analizi, Varşova'da fiziksel işler… | python-jobspy |
| 4. Chrome ile siteler | Pracuj, JustJoin, NoFluffJobs, Hays, Michael Page, Glassdoor… + Varşova şirket kariyer sayfaları + API'si olmayan uzaktan şirketler | ALgpt tarayıcısı: gerçek Chrome (patchright), çerezleri otomatik kabul eder, Cloudflare'in "Just a moment" sayfasının geçmesini bekler |
| AI platformları | Outlier, DataAnnotation, Mercor, Alignerr, Mindrift… | İlan değil, profil açılan yerler: ayda bir Telegram'a hatırlatılır |

## Eleme kuralları (`filtreler.py`)

- **Konum.** Kabul edilenler:
  - Varşova'da ofis/hibrit iş
  - Polonya'dan veya Türkiye'den uzaktan iş
  - Avrupa'dan, EMEA'dan veya dünya genelinden uzaktan iş

  Elenenler:
  - "Remote - US", "must be located in the US", "authorized to work in the US" gibi kısıtlı uzaktan işler
  - Kraków ve Gdańsk gibi başka şehirlerde ofisli işler
  - Türkiye'de ofisli işler (Türkiye'den yalnızca uzaktan iş kabul)
- **Dil.** Elenenler:
  - Lehçe yazılmış ilanlar
  - Lehçe şartı olan ilanlar ("Polish is a plus" ilanı elemez)
  - Almanca, Fransızca vb. dil şartı olanlar

  Türkçe şartı **artı puan** sayılır.
- **ALgpt kuralları.** Elenenler:
  - Senior, Manager ve Lead gibi kıdemli unvanlar
  - Staj ilanları
  - 5 yıldan fazla tecrübe isteyenler
  - Java, .NET, SAP, React gibi teknolojiler
  - Vatandaşlık veya güvenlik izni şartı
- **Sözleşme.** Varşova ilanı yalnızca B2B veriyorsa elenir; UoP ya da zlecenie aranır. Uzaktan freelance/contractor işler kabul edilir.

## AI eşleştirme (`eslestirici.py`)

Hepsi GitHub'ın makinesinde çalışır: API anahtarı yok, kota yok, ücret yok.

1. **`intfloat/multilingual-e5-large`** (anlamsal benzerlik, 100+ dil). İlanı CV özetinle ve hedef rollerinle karşılaştırır. Hedef roller arasında AI trainer (matematik), Türkçe dil işleri, compliance, veri analizi ve operasyon var.
2. **`BAAI/bge-reranker-v2-m3`** (çok dilli yeniden sıralayıcı). CV ile ilanı yan yana okuyup "bu aday bu işe uyar mı" diye ayrı bir puan verir.
3. **ALgpt tarzı kural puanı.** Şunlara bakar:
   - beceri karşılama oranı
   - başlıktaki rol
   - Türkçe ve matematik
   - junior olup olmadığı
   - istenen tecrübe yılı

Modeller ilk çalışmada bir kez iner (~3 GB) ve GitHub önbelleğinde saklanır. Model yüklenemezse bot küçük modele, o da olmazsa yalnızca kural puanına geçer; çalışma hiçbir durumda durmaz. Puanı `MIN_PUAN`ı (varsayılan 50) geçen ilanlar Telegram'a gider. Her çalışmada en fazla 120 ilan gönderilir, gerisi ertesi güne kalır.

Profilini değiştirmek için `profil.py` dosyasını düzenle.

## Kurulum (bir kez)

1. **Telegram botu.** Telegram'da @BotFather'a `/newbot` yaz ve verdiği token'ı kopyala. Sonra kendi botuna `/start` yaz. Chat ID'yi bot kendisi bulur.
2. **GitHub Secrets.** Repo > Settings > Secrets and variables > Actions > *New repository secret*:

   | Secret | Değer |
   |---|---|
   | `TELEGRAM_BOT_TOKEN` | BotFather'ın verdiği token |
   | `STATE_KEY` | Hafızayı şifreleyen anahtar. Üretmek için: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
   | `TELEGRAM_CHAT_ID` | (isteğe bağlı) boş bırakılırsa bot `/start` mesajından bulur |

3. **Actions** sekmesi > *Remote Is Botu (gunluk)* > **Run workflow**. Sonrasında bot her gün kendisi çalışır.

Token'lar yalnızca GitHub Secrets'ta durur. Koda ve loglara asla yazılmaz.

## Yerelde çalıştırma

```bash
pip install -r requirements.txt
cp .env.example .env          # içini doldur
python main.py --dry-run --no-browser --max-minutes 20   # Telegram'a göndermeden dene
python -m pytest -q tests
```

## Güvenlik

- **Public repo, gizli bilgi yok.** Token'lar Secrets'ta. Hafıza (`state.json.enc`) `STATE_KEY` ile şifreli olduğu için başvuru geçmişin okunamaz.
- **Yetki ayrımı.** Bot sadece okuma yetkisiyle çalışır. Repoya yazma, bot kodunu çalıştırmayan ve secret görmeyen ayrı bir işte yapılır.
- **Kilitli sürümler.** Action'lar commit SHA'sıyla, paketler sürüm numarasıyla kilitli. Dependabot güncelleme PR'ı açar.
- **Gizli loglar.** Public loglarda ilan başlığı ve şirket adı yazmaz.
