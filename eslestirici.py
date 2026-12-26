"""Çevrimdışı AI eşleştirme: ilan CV'ne uyuyor mu?

Üç katman (hepsi GitHub makinesinde, internet/API/kota olmadan çalışır; modeller ilk çalışmada bir kez iner,
sonra .models/ önbelleğinden gelir):

  1. Anlamsal benzerlik  — intfloat/multilingual-e5-large (1024 boyut, 100+ dil; Türkçe/İngilizce/Lehçe ilanlar)
                           İlan metni, CV özetin ve hedef rollerinle karşılaştırılır.
  2. Yeniden sıralayıcı  — BAAI/bge-reranker-v2-m3 (çok dilli cross-encoder). CV ile ilanı YAN YANA okur;
                           "bu aday bu ilana uyar mı" sorusuna tek tek cevap verir. En pahalı adım, bu yüzden
                           yalnızca ön puanı makul olan ilanlara uygulanır.
  3. ALgpt tarzı kural puanı — beceri karşılama oranı, başlık rolü, Türkçe, AI eğitimi, junior, yıl.

Model yüklenemezse sırayla daha küçük modele (bge-small) ve en son yalnızca kural puanına düşer:
bot hiçbir koşulda durmaz.
"""
from __future__ import annotations

import os
import re
import time

import numpy as np

import profil as P

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".models")
EMBED_MODELLERI = [m for m in [os.getenv("AI_MODEL", "intfloat/multilingual-e5-large"), "BAAI/bge-small-en-v1.5"] if m]
RERANKER = os.getenv("AI_RERANKER", "BAAI/bge-reranker-v2-m3")
RERANK_LIMIT = int(os.getenv("AI_RERANK_LIMIT", "350"))
# Yeniden sıralayıcı ham skoru (logit) -> 0-1. 23.12.2026 testi: uygun ilanlar -2..-4, alakasız -8..-10.
RR_ALT, RR_UST = -9.0, -2.0

# Kategori: (ad, başlık deseni, puan)
KATEGORILER = [
    ("AI eğitimi", r"\b(ai (trainer|tutor|training|data|evaluat\w*|rater|writer)|rlhf|llm|annotat\w*|data label\w*|"
                   r"labell?ing|prompt (writer|engineer|evaluat\w*)|model evaluat\w*|rater|evaluator|generalist|"
                   r"search quality|transcri\w*|ai (specialist|reviewer|analyst)|red team\w*|"
                   r"(math|mathematics|stem|physics|statistics) (expert|specialist|reviewer|writer))\b", 26),
    ("Türkçe dil işi", r"\b(turkish|türkçe|turkce|türk)\b", 24),
    ("Compliance / Risk / Fraud", r"\b(compliance|kyc|aml|fraud|financial crime|sanctions?|due diligence|risk|"
                                  r"trust (and|&) safety|content moderat\w*|moderator|investigat\w*|"
                                  r"onboarding|audit\w*|controls?|regulatory|policy)\b", 25),
    ("Veri / Analiz", r"\b(data|analyst|analytics|reporting|business intelligence|bi|sql|power bi|excel|"
                      r"insights?|statistic\w*|quantitative|research)\b", 22),
    ("Matematik", r"\b(math\w*|statistic\w*|quantitative|actuar\w*|tutor)\b", 20),
    ("Operasyon / Destek", r"\b(operations?|back[- ]office|support|customer (success|service|care)|"
                           r"coordinator|associate|specialist|assistant|administrat\w*|quality)\b", 12),
    ("Fiziksel iş", r"\b(warehouse|picker|packer|driver|courier|cleaner|kitchen|barista|production worker|"
                    r"retail|cashier|housekeep\w*|waiter|loader|forklift)\b", 8),
]
SKILL_PATTERNS = {s: re.compile(rf"(?<![\w.#+]){re.escape(s)}(?![\w#+])", re.I) for s in P.SKILL_VOCAB}
IGNORED_FOR_COVERAGE = {"english", "polish", "german", "turkish", "microsoft office", "reporting", "ai", "training"}
CV_SKILLS = set(P.CV_SKILLS)
# Python bilen biri için doğal sayılan kütüphaneler ve genel kavramlar: "bilinmeyen araç" cezası almaz.
GENEL_ARACLAR = {"pandas", "numpy", "jupyter", "pytest", "api", "rest api", "html", "css", "bash", "linux", "kpi",
                 "lean", "scrum", "confluence", "sla", "pivot tables", "vlookup", "data warehouse", "etl"}


# Türkçe gerçekten isteniyorsa (başlıkta ya da "native/fluent Turkish", "Turkish-speaking" gibi) bonus verilir.
TURKCE_SART_RE = re.compile(r"\b(turkish|türkçe|turkce)\b", re.I)
TURKCE_SART_RE_DESC = re.compile(
    r"\b(native|fluent|fluency in|proficien\w* in|speak\w*|command of|knowledge of)\s+(?:\w+\s+){0,2}turkish\b"
    r"|\bturkish[- ](speaking|speaker|native|language skills?|market)\b|türkçe (bilen|konuşan)", re.I)

MUHENDIS_RE = re.compile(r"\b(engineer\w*|developer|scientist|researcher|architect)\b", re.I)


def kategori(title: str, desc: str = "") -> tuple[str, int]:
    for ad, pat, puan in KATEGORILER:
        if ad == "AI eğitimi" and MUHENDIS_RE.search(title or ""):
            continue  # "LLM Engineer" AI eğitimi (trainer/annotator) işi değil
        if re.search(pat, title or "", re.I):
            return ad, puan
    # Açıklamaya bakılırken Türkçe kategorisi atlanır: dil listesinde "Turkish" geçen her ilan Türkçe iş değildir.
    for ad, pat, puan in (KATEGORILER[0], KATEGORILER[2]):
        if len(re.findall(pat, (desc or "")[:4000], re.I)) >= 3:
            return ad, puan // 2
    return "Diğer", 0


class Eslestirici:
    def __init__(self, ai: bool = True):
        self.model = None
        self.model_adi = ""
        self.reranker = None
        self.cv_vec = None
        self.role_vecs = None
        if not ai:
            print("🧠 AI kapalı (--no-ai): yalnızca kural puanı.")
            return
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        try:
            from fastembed import TextEmbedding
        except ImportError:
            print("⚠️ fastembed kurulu değil: yalnızca kural puanı.")
            return
        for ad in EMBED_MODELLERI:
            try:
                t = time.monotonic()
                self.model = TextEmbedding(ad, cache_dir=MODEL_DIR, threads=os.cpu_count())
                self.model_adi = ad
                self.cv_vec = self._embed([P.SUMMARY], sorgu=True)[0]
                self.role_vecs = self._embed(P.TARGET_ROLES, sorgu=True)
                print(f"🧠 Anlamsal model hazır: {ad} ({time.monotonic() - t:.0f} sn)")
                break
            except Exception as e:
                print(f"⚠️ {ad} yüklenemedi ({str(e)[:120]}); sıradaki deneniyor.")
                self.model = None
        if RERANKER:
            try:
                from fastembed.rerank.cross_encoder import TextCrossEncoder

                t = time.monotonic()
                self.reranker = TextCrossEncoder(RERANKER, cache_dir=MODEL_DIR, threads=os.cpu_count())
                print(f"🧠 Yeniden sıralayıcı hazır: {RERANKER} ({time.monotonic() - t:.0f} sn)")
            except Exception as e:
                print(f"⚠️ Yeniden sıralayıcı yüklenemedi ({str(e)[:120]}); onsuz devam.")

    # ------------------------------------------------------------------
    def _embed(self, texts: list, sorgu: bool = False) -> np.ndarray:
        if "e5" in self.model_adi:
            texts = [("query: " if sorgu else "passage: ") + t for t in texts]
        elif "bge" in self.model_adi and sorgu:
            texts = ["Represent this sentence for searching relevant passages: " + t for t in texts]
        v = np.array(list(self.model.embed(texts, batch_size=16)), dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    @staticmethod
    def _metin(job: dict, n: int = 1200) -> str:
        return f"{job.get('title', '')} at {job.get('company', '')}. {(job.get('description') or '')[:n]}"

    def _sem_normalize(self, sim: float) -> float:
        # Modelin benzerlik aralığına göre 0-1'e çevir (e5 skorları dar ve yüksek, bge-small daha geniş).
        lo, hi = (0.76, 0.88) if "e5" in self.model_adi else (0.50, 0.72)
        return float(min(max((sim - lo) / (hi - lo), 0.0), 1.0))

    # ------------------------------------------------------------------
    def kural_puani(self, job: dict, kova: str, years) -> dict:
        title = job.get("title") or ""
        desc = job.get("description") or ""
        text = f"{title}\n{desc[:20000]}"
        ad_skills = {s for s, p in SKILL_PATTERNS.items() if p.search(text)} - IGNORED_FOR_COVERAGE
        matched = sorted(ad_skills & CV_SKILLS)
        missing = sorted(ad_skills - CV_SKILLS)
        coverage = (len(matched) + 1) / (len(ad_skills) + 2) if len(ad_skills) >= 2 else 0.5
        kat, rol = kategori(title, desc)
        bonus = 0
        etiket = []
        if re.search(r"\b(junior|jr\.?|entry[- ]level|graduate|associate|no experience)\b", title, re.I):
            bonus += 6
        if TURKCE_SART_RE.search(title) or TURKCE_SART_RE_DESC.search(desc[:20000]):
            bonus += 10
            etiket.append("Türkçe")
        if kat == "AI eğitimi":
            bonus += 6
            if re.search(r"\b(math\w*|statistic\w*|stem|quantitative)\b", text, re.I):
                bonus += 8
                etiket.append("matematik")
        if years is not None and years <= 3:
            bonus += 4
        if kova.startswith("Uzaktan · PL/TR"):
            bonus += 4
        # CV'de olmayan araç/programlar (26.12.2026: "değişik programlar isteyen" ilanlar geliyordu).
        # İlki tolere edilir, sonrası her biri -5, en fazla -20.
        gercek_eksik = [m for m in missing if m not in GENEL_ARACLAR]
        ceza = min(20, 5 * max(0, len(gercek_eksik) - 1))
        if ceza:
            bonus -= ceza
            etiket.append(f"{len(gercek_eksik)} bilinmeyen araç")
        if job.get("card_only"):
            bonus -= 5
            etiket.append("sadece kart")
        return {"coverage": coverage, "matched": matched, "missing": missing, "kategori": kat, "rol": rol,
                "bonus": bonus, "etiket": etiket}

    def puanla(self, jobs: list[dict]) -> list[dict]:
        """jobs: hard filtreden geçmiş ilanlar (her biri 'kova', 'years' içerir). Her ilana 'puan' ve
        açıklama alanları ekler."""
        if not jobs:
            return jobs
        for j in jobs:
            j["_k"] = self.kural_puani(j, j.get("kova", ""), j.get("years"))
        sem = np.full(len(jobs), np.nan, dtype=np.float32)
        if self.model is not None:
            t = time.monotonic()
            vecs = self._embed([self._metin(j) for j in jobs])
            sims = np.maximum(vecs @ self.cv_vec, (vecs @ self.role_vecs.T).max(axis=1))
            sem = np.array([self._sem_normalize(float(s)) for s in sims], dtype=np.float32)
            print(f"   🧠 {len(jobs)} ilan anlamsal olarak puanlandı ({time.monotonic() - t:.0f} sn)")
        for i, j in enumerate(jobs):
            k = j["_k"]
            s = 0.5 if np.isnan(sem[i]) else float(sem[i])
            j["_sem"] = s
            # Ön puan (reranker yokken nihai puan): ALgpt formülüne yakın
            j["puan"] = int(round(min(100, max(0, 40 * s + 22 * k["coverage"] + k["rol"] + k["bonus"]))))
        if self.reranker is not None:
            sira = sorted(range(len(jobs)), key=lambda i: -jobs[i]["puan"])[:RERANK_LIMIT]
            sira = [i for i in sira if jobs[i]["puan"] >= 25]
            if sira:
                t = time.monotonic()
                logits = np.array(list(self.reranker.rerank(P.RERANK_SORGU, [self._metin(jobs[i], 1000) for i in sira],
                                                            batch_size=8)), dtype=np.float32)
                rr = np.clip((logits - RR_ALT) / (RR_UST - RR_ALT), 0.0, 1.0)
                for i, r in zip(sira, rr):
                    k = jobs[i]["_k"]
                    jobs[i]["_rr"] = float(r)
                    jobs[i]["puan"] = int(round(min(100, max(0, 22 * jobs[i]["_sem"] + 30 * float(r)
                                                             + 15 * k["coverage"] + k["rol"] + k["bonus"]))))
                print(f"   🧠 {len(sira)} ilan yeniden sıralayıcıyla okundu ({time.monotonic() - t:.0f} sn)")
        for j in jobs:
            k = j.pop("_k")
            j["kategori"] = k["kategori"]
            j["eslesen"] = k["matched"][:8]
            j["eksik"] = k["missing"][:6]
            j["etiket"] = k["etiket"]
            j["ai"] = {"anlamsal": round(j.pop("_sem"), 2), "okuma": round(j.pop("_rr"), 2) if "_rr" in j else None}
        return jobs
