# taranacak_siteler/

Botun taradığı her site bu klasörde, tek tek kayıtlı. Bir site eklemek/çıkarmak için ilgili JSON'u düzenlemen yeter.

| Dosya | İçerik | Nasıl taranır |
|---|---|---|
| `sirketler.json` | Uzaktan çalışan / Polonya'da ilan veren şirketler (AI eğitimi, Türkiye, Polonya, Avrupa, dünya geneli) | Şirketin ilan altyapısı (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Personio, Breezy) otomatik bulunur ve resmi JSON'dan okunur. Bulunamazsa `web` adresi Chrome ile açılır. |
| `is_panolari.json` | Remotive, RemoteOK, Himalayas, Jobicy, We Work Remotely... | API / RSS |
| `arama_sorgulari.json` | LinkedIn ve Indeed aramaları (Varşova + uzaktan PL/TR/AB) | python-jobspy |
| `tarayici_linkleri.json` | ALgpt'deki Polonya iş sitesi aramaları + Varşova şirket kariyer sayfaları | Gerçek Chrome (çerez onayı, Cloudflare bekleme) |
| `ai_platformlari.json` | Outlier, DataAnnotation, Mercor, Alignerr... (ilan değil, profil açılan platformlar) | Ayda bir Telegram'a hatırlatma |
| `_secilmis_sirketler.json` | Elle seçilmiş şirketler (bilinen ATS bilgisiyle) | `sirketler.json`'a eklenir |
| `_liste_ham.json` | Açık GitHub listelerinden (remoteintech/remote-jobs, established-remote, awesome-remote-job) çıkarılan ham şirket listesi | `sirketler.json`'a eklenir |
| `LISTE.md` | Hepsinin okunabilir tablosu | — |

Yeni şirket eklemek: `sirketler.json`'a `{"sirket": "Ad", "web": "https://.../careers", "bolge": "uzaktan", "kaynak": "elle", "ats": "", "ats_slug": "", "aday_sluglar": ["ad"]}` satırı ekle. ATS'yi biliyorsan `ats` ve `ats_slug` doldur (ör. `"greenhouse"`, `"scaleai"`).
