"""İlan eleme kuralları.

ALgpt'nin (analyzer.py + location_filter.py) kuralları aynen alındı, üstüne uzaktan çalışma kapısı eklendi:

  konum_karari()  -> ilan nerede? ("Varşova" | "Uzaktan · PL/TR" | "Uzaktan · Avrupa/Dünya" | "Uzaktan · ülke belirsiz")
                     ya da ret sebebi. Türkiye'de ofisli iş, Kraków ofisi, "Remote - US" vb. elenir.
  title_prefilter() -> sadece başlık (kıdem, staj, istenmeyen teknoloji, yabancı dil)
  hard_reject()   -> tam metin: Lehçe ilan / Lehçe şartı, başka dil şartı, vatandaşlık, 5+ yıl, teknoloji,
                     yalnızca B2B (Varşova ilanlarında)
"""
from __future__ import annotations

import re

from config import BLACK_LIST_COMPANIES, MAX_YEARS_EXPERIENCE, SADECE_B2B_ELE

# ---------------------------------------------------------------------------
# Konum (ALgpt location_filter.py)
# ---------------------------------------------------------------------------
WARSAW_RE = re.compile(r"\b(warsaw|warszaw\w*|varsovi[ae]|warschau|varşova)\b", re.I)
REMOTE_RE = re.compile(r"\b(remote\w*|zdaln\w*|virtual\w*|wirtualn\w*|home[- ]?office|work from home|wfh|"
                       r"telecommut\w*|anywhere|praca zdalna|uzaktan|evden|distributed)\b", re.I)
STRONG_REMOTE_RE = re.compile(
    r"\b(fully|100\s*%|full[- ]time|completely|entirely|permanently)\s*[- ]?remote\w*|\bremote[- ](first|only|"
    r"position|role|job|work(ing)?\s+(from|in)\s+(anywhere|poland|home))\b|\bwork(ing)? (fully )?remotely from "
    r"(anywhere|home|poland)\b|\bpraca (w pełni |całkowicie )?zdaln\w*|\b100\s*%\s*zdaln\w*|\bvirtual (role|position)\b"
    r"|\blocation\s*[:\-]\s*(remote|virtual|anywhere)\b|\b(tamamen )?uzaktan (çalışma|calisma)\b",
    re.I)
OTHER_PL_CITY_RE = re.compile(
    r"\b(krak[oó]w\w*|cracow|wroc[lł]aw\w*|gda[nń]sk\w*|gdyni\w*|sopot|tr[oó]jmiast\w*|tricity|pozna[nń]\w*|"
    r"[lł][oó]d[zź]|katowic\w*|lublin\w*|szczecin\w*|bydgoszcz\w*|bia[lł]ystok\w*|rzesz[oó]w\w*|toru[nń]\w*|"
    r"opol\w*|kielc\w*|olsztyn\w*|gliwic\w*|cz[eę]stochow\w*|radom\w*|zielona g[oó]ra|bielsko[- ]bia[lł]\w*|"
    r"sosnowiec\w*|tychy|rybnik\w*|elbl[aą]g\w*|p[lł]ock\w*|wa[lł]brzych\w*|tarn[oó]w\w*|legnic\w*|"
    r"koszalin\w*|kalisz\w*|gorz[oó]w\w*|zabrze|bytom\w*|chorz[oó]w\w*|ruda [sś]l[aą]ska|mys[lł]owic\w*|"
    r"stryk[oó]w)\b", re.I)
POLAND_RE = re.compile(r"\b(?i:poland|polska|polen|pologne|polonia|polonya)\b|\bPL\b|\bPOL\b")
TURKEY_RE = re.compile(r"\b(?i:turkey|t[uü]rkiye|turkiye|türkei|turquie)\b|\bTR\b|\bTUR\b")
TR_CITY_RE = re.compile(r"\b(istanbul|İstanbul|ankara|izmir|İzmir|bursa|antalya|kocaeli|eskişehir|eskisehir)\b", re.I)
EUROPE_RE = re.compile(r"\b(emea|europe|european|eu|eea|european union|cet|cest|eu timezones?|europe/|"
                       r"central europe|eastern europe|cee)\b", re.I)
WORLD_RE = re.compile(r"\b(worldwide|world ?wide|anywhere|global(ly)?|international|any (country|location)|"
                      r"all countries|location[- ]independent|work from anywhere|dünya geneli)\b", re.I)
# Uzaktan ama yalnızca şu bölgeden: ret (Polonya/Türkiye/Avrupa da geçmiyorsa)
REGION_BAD_RE = re.compile(
    r"\b(united states|u\.s\.a?\.?|us[- ]only|us[- ]based|americas?|north america|latam|latin america|"
    r"south america|canada|mexico|brazil|argentina|colombia|chile|peru|apac|asia|asia[- ]pacific|india|pakistan|"
    r"philippines|indonesia|vietnam|malaysia|singapore|australia|new zealand|anz|africa|nigeria|kenya|egypt|"
    r"south africa|middle east|mena|uae|dubai|israel|japan|china|korea|uk|united kingdom|england|ireland|"
    r"germany|deutschland|dach|france|spain|portugal|italy|netherlands|belgium|switzerland|austria|nordics?|"
    r"sweden|norway|denmark|finland|czech\w*|romania|hungary|bulgaria|greece|ukraine|baltics?|lithuania|latvia|"
    r"estonia|serbia|croatia|slovakia|slovenia|cyprus|malta|luxembourg|"
    r"alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming|bay area|silicon valley|ontario|quebec|british columbia|alberta|toronto|vancouver|montreal|london|new york city|los angeles|seattle|chicago|boston|austin|denver|atlanta|miami|dallas|houston|bangalore|bengaluru|hyderabad|manila|sao paulo|são paulo|buenos aires|bogota|mexico city|sydney|melbourne|tokyo|singapore|dublin|berlin|munich|paris|madrid|barcelona|lisbon|amsterdam|stockholm|zurich|tel aviv|"
    r"afghanistan|albania|algeria|andorra|angola|antigua|armenia|azerbaijan|bahamas|bahrain|bangladesh|barbados|belarus|belize|benin|bhutan|bolivia|bosnia|botswana|brunei|burkina faso|burundi|cambodia|cameroon|cape verde|central african republic|chad|comoros|congo|costa rica|cote d.ivoire|ivory coast|cuba|djibouti|dominica|dominican republic|ecuador|el salvador|equatorial guinea|eritrea|eswatini|ethiopia|fiji|gabon|gambia|georgia|ghana|grenada|guatemala|guinea|guyana|haiti|honduras|hong kong|iceland|iran|iraq|jamaica|jordan|kazakhstan|kiribati|kosovo|kuwait|kyrgyzstan|laos|lebanon|lesotho|liberia|libya|liechtenstein|macedonia|north macedonia|madagascar|malawi|maldives|mali|marshall islands|mauritania|mauritius|micronesia|moldova|monaco|mongolia|montenegro|morocco|mozambique|myanmar|namibia|nauru|nepal|nicaragua|niger|oman|palau|palestine|panama|papua new guinea|paraguay|qatar|russia|rwanda|saint lucia|samoa|san marino|saudi arabia|senegal|seychelles|sierra leone|solomon islands|somalia|sri lanka|sudan|suriname|syria|taiwan|tajikistan|tanzania|thailand|timor|togo|tonga|trinidad|tunisia|turkmenistan|tuvalu|uganda|united arab emirates|uruguay|uzbekistan|vanuatu|venezuela|yemen|zambia|zimbabwe|puerto rico|guam|"
    r"[a-z]{2,}, (ca|ny|tx|wa|ma|il|co|fl|ga|nc|va|or|az|ut|nj|pa|mn|oh|mi))\b", re.I)
# Büyük harf duyarlı kısaltmalar ("join us" eşleşmesin)
REGION_BAD_CS_RE = re.compile(r"\b(US|USA|EST|PST|CST|MST|EDT|PDT|ET|PT|NYC|SF)\b|\bU\.S\.?(?!\w)|\bU\.K\.?(?!\w)")


def _bolge_disi(text: str) -> str:
    return _first(REGION_BAD_RE, text) or _first(REGION_BAD_CS_RE, text)
LOCATION_LINE_RE = re.compile(
    r"(?:\blocations?|\blokalizacj\w*|miejsce pracy|place of work|work location|job location|based in|"
    r"office in|office location|workplace|where you.ll work)\s*[:\-–]?\s*([^\n]{0,80})", re.I)
# Açıklamada "yalnızca şu ülkeden" kısıtı
RESTRICT_RE = re.compile(
    r"(?:must|need to|required to|should|have to|will need to)\s+(?:be\s+)?(?:currently\s+)?(?:physically\s+)?"
    r"(?:based|located|resid\w*|living|live)\s+(?:in|within)\s+(?:the\s+)?([A-Za-z .,/&-]{2,60})"
    r"|\b(?:only|exclusively)\s+(?:open|accepting|hiring|considering)\s+(?:to\s+)?(?:candidates|applicants|"
    r"applications|people)?\s*(?:from|in|based in|located in|residing in)\s+(?:the\s+)?([A-Za-z .,/&-]{2,60})"
    r"|\b(us|u\.s\.|usa|united states|canada|uk|latam|india)[- ]only\b"
    r"|\b(?:legally\s+)?authori[sz]ed to work in (?:the\s+)?(us|u\.s\.|usa|united states|uk|united kingdom|canada|"
    r"australia|india)\b"
    r"|\b(?:valid\s+)?(?:us|u\.s\.)\s+work authori[sz]ation\b|\bssn\b|\bw-?2\b|\bus person\b",
    re.I)
OK_IN_WINDOW_RE = re.compile(r"poland|polska|turkey|t[uü]rkiye|europe|emea|\beu\b|worldwide|anywhere|global", re.I)
PLACEHOLDERS = {"warsaw / remote", "unknown", "see link", "", "n/a", "none"}

VARSOVA = "Varşova"
U_PLTR = "Uzaktan · PL/TR"
U_AVR = "Uzaktan · Avrupa/Dünya"
U_BELIRSIZ = "Uzaktan · ülke belirsiz"
_SIRA = {U_PLTR: 0, VARSOVA: 1, U_AVR: 2, U_BELIRSIZ: 3}


def _first(pattern: re.Pattern, text: str) -> str:
    m = pattern.search(text)
    return m.group(0) if m else ""


def _parca_karari(part: str, remote_flag: bool) -> tuple[str, str]:
    """Tek konum parçası için ("ok", kova) | ("reject", sebep) | ("unknown", "")."""
    p = part.strip()
    if not p:
        return "unknown", ""
    remote = remote_flag or bool(REMOTE_RE.search(p))
    if WARSAW_RE.search(p):
        return "ok", (U_PLTR if remote and not re.search(r"hybrid|hybryd|office|biuro", p, re.I) else VARSOVA)
    if remote:
        if POLAND_RE.search(p) or TURKEY_RE.search(p) or TR_CITY_RE.search(p):
            return "ok", U_PLTR
        if EUROPE_RE.search(p) or WORLD_RE.search(p):
            return "ok", U_AVR
        city = _first(OTHER_PL_CITY_RE, p)
        if city:  # "Remote / Kraków" -> Polonya'dan uzaktan
            return "ok", U_PLTR
        bad = _bolge_disi(p)
        if bad:
            return "reject", f"uzaktan ama sadece {bad}"
        return "ok", U_BELIRSIZ
    # ofis / hibrit
    city = _first(OTHER_PL_CITY_RE, p)
    if city:
        return "reject", f"ofis {city} (yalnızca Varşova)"
    if TURKEY_RE.search(p) or TR_CITY_RE.search(p):
        return "reject", "Türkiye'de ofis işi (Türkiye'den yalnızca uzaktan)"
    if POLAND_RE.search(p):
        return "unknown", "pl"
    bad = _bolge_disi(p)
    if bad:
        return "reject", f"ofis {bad}"
    if EUROPE_RE.search(p) or WORLD_RE.search(p):
        return "unknown", "eu"
    return "unknown", ""


def _parcalar(loc: str) -> list[str]:
    return [x for x in re.split(r"\s*(?:\||;|\n| or | / |•)\s*", loc or "") if x.strip()]


def aciklama_kisiti(desc: str) -> str:
    """Açıklamada 'sadece ABD'den' gibi bir kısıt varsa sebep döner (Polonya/Türkiye/Avrupa da sayılıyorsa boş)."""
    d = (desc or "")[:8000]
    for m in RESTRICT_RE.finditer(d):
        window = d[max(0, m.start() - 60): m.end() + 120]
        if OK_IN_WINDOW_RE.search(window):
            continue
        hedef = next((g for g in m.groups() if g), m.group(0))
        if re.search(r"us|u\.s|usa|united states|america|canada|uk|kingdom|india|latam|ssn|w-?2|"
                     r"australia|philippines|germany|spain|france|brazil|mexico|state", hedef, re.I) \
                or re.search(r"ssn|w-?2|us person|work authori", m.group(0), re.I):
            return f"açıklama: {m.group(0).strip()[:60]}"
    return ""


def konum_karari(job: dict) -> tuple[str, str]:
    """(kova, "") uygunsa; ("", sebep) değilse."""
    city = (job.get("city") or "").strip()
    loc = "\n".join(f for f in [job.get("location") or "", "" if city.lower() in PLACEHOLDERS else city] if f)
    remote_flag = bool(job.get("remote"))
    desc = (job.get("description") or "")[:8000]
    title = job.get("title") or ""
    kovalar, retler, bilinmeyen = [], [], []
    parcalar = _parcalar(loc)
    # "Remote | Lebanon", "Canada; UK | Remote": ayrı bir "Remote" parçası varsa diğer parçalar uzaktan
    # çalışılabilecek yerlerin listesidir.
    remote_flag = remote_flag or any(REMOTE_RE.fullmatch(p.strip().split("(")[0].strip()) or
                                     re.fullmatch(r"(?i)remote[\w\s()-]{0,30}", p.strip()) for p in parcalar)
    for part in parcalar:
        v, why = _parca_karari(part, remote_flag)
        (kovalar if v == "ok" else retler if v == "reject" else bilinmeyen).append(why)
    if not kovalar and not retler and job.get("card"):
        for part in _parcalar(job["card"])[:6]:
            v, why = _parca_karari(part, False)
            if v == "ok":
                kovalar.append(why)
            elif v == "reject" and why.startswith("ofis") and OTHER_PL_CITY_RE.search(why):
                retler.append(why)  # kartta başka Polonya şehri

    if kovalar:
        kova = min(kovalar, key=lambda k: _SIRA[k])
        if kova == U_BELIRSIZ and retler:
            # "United States; Canada; Remote": uzaktan ama ülke listesi açıkça başka yerler
            return "", retler[0]
        if kova in (U_AVR, U_BELIRSIZ):
            kisit = aciklama_kisiti(desc)
            if kisit:
                return "", kisit
            if kova == U_BELIRSIZ and (POLAND_RE.search(desc) or TURKEY_RE.search(desc)) and \
                    re.search(r"(hire|hiring|based|located|work) (from|in)[^.]{0,80}(poland|turkey|t[uü]rkiye)", desc, re.I):
                kova = U_PLTR
        return kova, ""
    if retler:
        return "", retler[0]

    # Konum alanı belirsiz ("Poland", "Europe" ya da boş): açıklamaya bak (ALgpt mantığı).
    remote_text = REMOTE_RE.search(title) or STRONG_REMOTE_RE.search(desc) or remote_flag or job.get("remote_board")
    for m in LOCATION_LINE_RE.finditer(desc):
        v, why = _parca_karari(m.group(1), bool(remote_text))
        if v == "ok":
            return why, ""
        if v == "reject" and "ofis" in why:
            return "", why
    if remote_text:
        kisit = aciklama_kisiti(desc)
        if kisit:
            return "", kisit
        if POLAND_RE.search(loc) or TURKEY_RE.search(loc):
            return U_PLTR, ""
        return (U_AVR if "eu" in bilinmeyen else U_BELIRSIZ), ""
    if WARSAW_RE.search(desc):
        return VARSOVA, ""
    if "pl" in bilinmeyen:
        city = _first(OTHER_PL_CITY_RE, f"{title}\n{desc}")
        if city:
            return "", f"ofis {city} (yalnızca Varşova)"
        return VARSOVA, ""  # "Poland" ve başka şehir yok: Varşova kabul (arama Varşova filtreli)
    return "", "konum Polonya/Türkiye/uzaktan değil"


def card_wrong_city(card: str) -> str:
    """Arama kartı açıkça başka bir Polonya şehri (ofis) gösteriyorsa sebep (ALgpt tarayıcısı için)."""
    for part in _parcalar(card or "")[:6]:
        if WARSAW_RE.search(part) or REMOTE_RE.search(part):
            return ""
    city = _first(OTHER_PL_CITY_RE, card or "")
    return city if city else ""


def card_abroad(card: str) -> bool:
    """Şirket kariyer sayfası kartı yalnızca yurt dışı bir ofis gösteriyorsa True (detay açılmaz)."""
    if not card:
        return False
    if WARSAW_RE.search(card) or POLAND_RE.search(card) or REMOTE_RE.search(card):
        return False
    first = "\n".join(_parcalar(card)[:6])
    return bool(_bolge_disi(first) or TURKEY_RE.search(first))


def konum_uygun(detail: dict, card: str = "") -> bool:
    j = dict(detail)
    if card and not j.get("card"):
        j["card"] = card
    kova, _ = konum_karari(j)
    return bool(kova)


# ---------------------------------------------------------------------------
# Kural tabloları (ALgpt analyzer.py)
# ---------------------------------------------------------------------------
SENIOR_TITLE_RE = re.compile(
    r"\b(senior|sr|lead|leader|head|director|principal|manager|managing|vp|vice president|chief|"
    r"c[eft]o|architect|staff|partner|supervisor|team ?leader|distinguished)\b",
    re.I,
)
INTERN_TITLE_RE = re.compile(r"\b(intern|internship|trainee|praktykant\w*|sta[żz]\w*|student\w*|apprentice|stajyer)\b", re.I)
EXCLUDED_TECH = {
    "Java": r"\bjava\b(?!\s*script)",
    "C++": r"(?<![\w])c\+\+",
    "C#": r"(?<![\w])c#(?![\w])",
    ".NET": r"(?<![\w])\.net\b|\basp\.net\b|\bdotnet\b",
    "Spring": r"\bspring\s*(boot|framework|mvc)\b",
    "Go": r"\bgolang\b",
    "Rust": r"\brust\b",
    "PHP": r"\bphp\b",
    "Ruby": r"\bruby\b",
    "Flutter": r"\bflutter\b",
    "Angular": r"\bangular(js)?\b",
    "React": r"\breact(\.?js)?\b(?!\s+(to|quickly|fast|promptly|appropriately))",
    "Salesforce": r"\bsalesforce\b",
    "SAP": r"\bsap\b",
}
BANNED_LANGUAGES = [
    "german", "deutsch", "french", "italian", "spanish", "dutch", "portuguese", "czech",
    "slovak", "hungarian", "romanian", "swedish", "norwegian", "danish", "finnish",
    "greek", "hebrew", "arabic", "russian", "ukrainian", "japanese", "chinese",
    "mandarin", "korean", "bulgarian", "croatian", "serbian", "lithuanian", "latvian", "estonian",
    "hindi", "vietnamese", "thai", "indonesian", "tagalog", "farsi", "persian", "urdu", "bengali",
]
LANG_REQUIREMENT_RE = re.compile(
    r"\b(b2|c1|c2|fluent|fluency|native|proficien\w*|advanced|very good|excellent|"
    r"business[- ]level|communicative|spoken|written|speaking|speaker|language skills?|"
    r"required|must|mandatory|essential|biegł\w*|dobra znajomość|bardzo dobra)\b",
    re.I,
)
SOFT_CONTEXT_RE = re.compile(
    r"(nice to have|is a plus|would be a plus|an? (advantage|asset|plus)|advantageous|"
    r"beneficial|preferred|desirable|optional|bonus|mile widzian\w*|atut\w*)",
    re.I,
)
ELIGIBILITY_PATTERN = (
    r"\b(eu|e\.u\.|european union|eea|polish|uk|us|u\.s\.) (citizenship|citizens?|nationals?|passport)\b"
    r"|\bsecurity clearance\b|\bnato (secret|clearance)\b|\bpoświadczeni\w* bezpieczeństwa\b"
    r"|\bobywatelstw\w* polskie\w*\b|\bcitizenship (is )?(required|mandatory)\b"
)
ENGLISH_STOPWORDS = set("the and to of a in for with you we our will is are on as be your this that or an at by from have".split())
POLISH_STOPWORDS = set("i w z na się sie do dla oraz jest że ze nie od jak po przez lub są sa który ktory która ktora naszego twój nasz będzie bedzie".split())
TURKISH_STOPWORDS = set("ve bir için ile bu olarak çok veya olan iş deneyim aranan ilgili sahip tercihen".split())
POLISH_CHARS_RE = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
LETTERS_RE = re.compile(r"[a-zA-ZąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
_SAYI = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
         "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
YEARS_RE = re.compile(
    r"(?<![\w.])(\d{1,2}|" + "|".join(_SAYI) + r")\s*(?:\+|plus)?\s*(?:(?:-|–|to|or)\s*\d{1,2}\s*\+?\s*)?"
    r"(?:\(\d{1,2}\)\s*)?(?:years?|yrs?|yıl|sene)\b",
    re.I,
)
# Sayının yakınında bunlardan biri varsa tecrübe şartıdır (24.12.2026: "5+ years in data analysis" kaçıyordu)
EXP_CTX_RE = re.compile(
    r"experience|\bexp\b|background|track record|professional|industry|relevant|hands[- ]on|proven|"
    r"progressive|demonstrated|practical|post[- ]?(qualification|graduate)|working (in|as|with|on)|"
    r"work(ed|ing)? (in|as|with)|years?\s+(in|of|as|within|at)\b|in (a |an )?(similar|related|comparable)|"
    r"deneyim|tecrübe|tecrube",
    re.I,
)
# Şirket tanıtımı / süre ifadesi: tecrübe şartı değil
NOT_EXP_RE = re.compile(
    r"\b(ago|old|founded|history|anniversary|in business|warranty|guarantee|contract (length|term)|our (team|company|"
    r"firm|founders?)|we('ve| have)( been)?|the company has|for (over|more than) \d+ years,)\b|yıldır|yaşında",
    re.I,
)
UOP_RE = re.compile(r"umow\w* o prac\w*|\buop\b|employment contract|contract of employment|permanent contract|"
                    r"full[- ]time employment|etat", re.I)
ZLECENIE_RE = re.compile(r"zlecen\w*|mandate contract|civil (law )?contract", re.I)
B2B_RE = re.compile(r"\bb2b\b", re.I)
FREELANCE_RE = re.compile(r"freelanc\w*|independent contractor|contractor|1099|hourly contract|per hour|/hr\b|"
                          r"\bcontract (role|position|work)\b", re.I)


def _windows(text: str, pattern: str, before: int = 70, after: int = 70):
    for m in re.finditer(pattern, text, re.I):
        yield text[max(0, m.start() - before): m.end() + after], m


def _is_required(window: str) -> bool:
    return bool(LANG_REQUIREMENT_RE.search(window)) and not SOFT_CONTEXT_RE.search(window)


def sozlesme(text: str) -> str:
    t = (text or "")[:20000]
    parts = []
    if UOP_RE.search(t):
        parts.append("UoP")
    if ZLECENIE_RE.search(t):
        parts.append("Zlecenie")
    if B2B_RE.search(t):
        parts.append("B2B")
    if not parts and FREELANCE_RE.search(t):
        parts.append("Freelance")
    return "/".join(parts)


# 26.12.2026: kullanıcıya gelen ilanların çoğu avukatlık, satış, klinik, İK ya da bulut/ML mühendisliği
# gibi CV'siyle ilgisiz işlerdi. Bunlar başlıktan elenir.
ROLE_REJECT_RE = re.compile(
    r"\b(counsel|lawyer|attorney|paralegal|solicitor|antitrust|litigation|sales|account executive|business development|"
    r"recruit\w*|talent acquisition|sourcer|copywrit\w*|marketing|demand gen\w*|accountant|bookkeep\w*|"
    r"payroll|actuar\w*|clinical|pharmacovigilance|medical|nurse|physician|pharmacist|therap\w*|psycholog\w*|"
    r"teacher|hr|human resources|people partner|collections?|debt|telesales|designer|ux|devops|sre|"
    r"site reliability|hardware|mechanical|electrical|civil|chemist\w*|biolog\w*|statistical programmer)\b",
    re.I,
)
TECH_ROLE_RE = re.compile(r"\b(engineer\w*|developer|programmer|scientist|fde)\b", re.I)
JUNIOR_TITLE_RE = re.compile(r"\b(junior|jr\.?|entry[- ]level|graduate|associate)\b", re.I)
AI_GIG_TITLE_RE = re.compile(r"\b(ai (trainer|tutor)|prompt (writer|engineer)|annotat\w*|data label\w*|rater|"
                             r"llm (evaluator|trainer)|rlhf)\b", re.I)


def title_prefilter(title: str) -> str:
    """Ret sebebi; uygunsa boş string."""
    t = title or ""
    m = SENIOR_TITLE_RE.search(t)
    if m:
        return f"kıdem ({m.group(0)})"
    m = INTERN_TITLE_RE.search(t)
    if m:
        return f"staj ({m.group(0)})"
    for name, pat in EXCLUDED_TECH.items():
        if re.search(pat, t, re.I):
            return f"teknoloji ({name})"
    if re.search(r"\b(polish|polski|polskim)\b", t, re.I):
        return "başlıkta Lehçe"
    for lang in BANNED_LANGUAGES:
        if re.search(rf"\b{lang}\b", t, re.I):
            return f"başlıkta yabancı dil ({lang})"
    if AI_GIG_TITLE_RE.search(t):
        return ""  # AI eğitimi (ör. "Financial Analyst - AI Trainer"): alan ne olursa olsun bakılır
    m = ROLE_REJECT_RE.search(t)
    if m:
        return f"alan dışı ({m.group(0).lower()})"
    m = TECH_ROLE_RE.search(t)
    if m and not JUNIOR_TITLE_RE.search(t):
        return f"mühendislik ({m.group(0).lower()})"
    return ""


def required_years(text: str):
    """'3-5 years of experience' -> 3, '5+ years in data analysis' -> 5, 'Experience: six years' -> 6,
    'en az 5 yıl deneyim' -> 5. Birden çok şart varsa en yükseği. Bulamazsa None."""
    t = text[:20000]
    found = []
    for m in YEARS_RE.finditer(t):
        if not EXP_CTX_RE.search(t[max(0, m.start() - 50): m.end() + 70]):
            continue
        cumle = re.split(r"[.!?;\n]", t[max(0, m.start() - 45): m.start()])[-1]  # yalnızca aynı cümle
        if NOT_EXP_RE.search(cumle + " " + t[m.end(): m.end() + 30]):
            continue
        if SOFT_CONTEXT_RE.search(t[max(0, m.start() - 40): m.end() + 60]):
            continue
        n = m.group(1).lower()
        lo = _SAYI.get(n) or int(n)
        if 0 < lo <= 15:
            found.append(lo)
    return max(found) if found else None


def hard_reject(job: dict, kova: str = "") -> str:
    title = job.get("title", "") or ""
    desc = (job.get("description", "") or "")[:30000]
    company = (job.get("company") or "").lower()
    text = f"{title}\n{desc}"

    if company and any(b.lower() in company for b in BLACK_LIST_COMPANIES):
        return "kara liste"
    reason = title_prefilter(title)
    if reason:
        return reason
    if len(desc) < 1500 and re.search(r"captcha|security (check|verification)|verify(ing)? you are (a )?human|"
                                      r"access denied|cloudflare|just a moment", desc, re.I):
        return "bot koruma sayfası"

    letters = len(LETTERS_RE.findall(desc)) or 1
    pl_ratio = len(POLISH_CHARS_RE.findall(desc)) / letters
    words = re.findall(r"[a-ząćęłńóśźżçğıöşü]+", desc.lower())
    n = len(words) or 1
    en = sum(w in ENGLISH_STOPWORDS for w in words) / n
    pl = sum(w in POLISH_STOPWORDS for w in words) / n
    tr = sum(w in TURKISH_STOPWORDS for w in words) / n
    if len(words) >= 40 and tr < 0.02 and (pl > en or (pl_ratio > 0.02 and pl > en * 0.5)):
        return "ilan Lehçe yazılmış"

    for window, m in _windows(text, ELIGIBILITY_PATTERN, before=40, after=40):
        if not SOFT_CONTEXT_RE.search(window) and not re.search(r"\bnot (required|necessary)\b|\bno need\b", window, re.I):
            return f"uygunluk: {m.group(0).strip()}"

    if len(words) >= 80 and en < 0.06 and tr < 0.04:
        return "ilan İngilizce/Türkçe değil"

    for window, _ in _windows(text, r"\b(polish|polski\w*|język\w* polsk\w*)\b", before=45, after=35):
        if _is_required(window):
            return "Lehçe şartı"

    for lang in BANNED_LANGUAGES:
        for window, _ in _windows(text, rf"\b{lang}\b", before=45, after=35):
            if _is_required(window) or re.search(rf"\b(with|speaking|-speaking)\s+{lang}\b|\b{lang}[- ]speak", window, re.I):
                return f"yabancı dil şartı ({lang})"

    for name, pat in EXCLUDED_TECH.items():
        for window, _ in _windows(desc, pat, before=60, after=40):
            if not SOFT_CONTEXT_RE.search(window):
                return f"teknoloji ({name})"

    years = required_years(text)
    if years is not None and years >= MAX_YEARS_EXPERIENCE:
        return f"{years}+ yıl tecrübe"

    if SADECE_B2B_ELE and kova == VARSOVA and sozlesme(text) == "B2B":
        return "yalnızca B2B (UoP/zlecenie yok)"
    return ""
