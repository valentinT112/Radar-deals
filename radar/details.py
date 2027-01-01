"""Ce completează descrierea și câmpurile anunțului: capacitatea, mărimea, varianta. Plus contradicțiile dintre titlu și restul.

`facts` întoarce un text scurt („256gb”, „45mm disc”), doar cu ce lipsește din titlu. El se păstrează lângă titlu, așa că și
anunțurile cu care comparăm își știu configurația. Descrierea întreagă și datele vânzătorului nu se păstrează."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import time

from . import identify as ident
from . import titles
from .models import norm_text

TRADE = re.compile(r"\b(?:accept |fac |fac si |sau |si |eventual |doresc |vreau |pot face )?schimb\w*\b.{0,160}|\b(?:caut|doresc|cumpar) (?:un |o )?(?:iphone|samsung|telefon|laptop).{0,80}")
NO_TRADE = re.compile(r"\b(?:nu (?:accept\w*|fac\w*|doresc|vreau|ma intereseaza|sunt interesat\w* de)|fara|exclus) (?:\w+ ){0,2}schimb\w*")      # nu taie ce urmează după „nu acceptăm schimburi”
OTHER_ADS = re.compile(r"\b(?:alte (?:produse|anunturi|modele)|vezi (?:si )?(?:restul|celelalte)|verifica(?:ti)? (?:si )?(?:restul|celelalte|si alte)|avem (?:pe stoc|in stoc|o gama)|mai am (?:si|de vanzare)|disponibil\w* si (?:in |pe )?varianta|cumparam|preluam)\b.*$")
GB = re.compile(r"\b(\d{1,4})\s?(gb|tb|giga\w*|tera\w*|gigi)\b(?!\s?(?:ram|de ram|memorie ram|trafic|internet|date|card|sd|micro))")
RAM = re.compile(r"\b(\d{1,3})\s?(?:gb|giga\w*)?\s?(?:de )?(?:memorie )?ram\b|\bram\b\W{0,3}(?:de )?(\d{1,3})\s?gb")
MM = re.compile(r"\b(3[89]|4[0-9])\s?mm\b")
PAIR = re.compile(r"\b(3|4|6|8|12|16)\s?(?:gb)?\s?(?:ram)?\s?[/+]\s?(64|128|256|512)\b")


def _own(desc: str) -> str:
    """Descrierea produsului, fără ce vrea vânzătorul la schimb și fără reclama la alte anunțuri."""
    t = NO_TRADE.sub(" ", titles.fold(re.sub(r"<[^>]+>", " ", desc or ""))[:2500])
    return OTHER_ADS.sub(" ", TRADE.sub(" ", t))


def _one(values) -> str:
    v = set(values)
    return v.pop() if len(v) == 1 else ""


def _capacity(t: str) -> str:
    """Capacitatea din descriere, doar dacă apare una singură de cel puțin 64 GB."""
    got = [f"{int(m[1])}gb" if m[2][0] == "g" else "1tb" if int(m[1]) == 1 else f"{int(m[1])}tb" for m in GB.finditer(t)] + [m[2] + "gb" for m in PAIR.finditer(t)]
    return _one("1tb" if x in ("1000gb", "1024gb") else x for x in got if x.endswith("tb") and int(x[:-2]) <= 8 or x.endswith("gb") and int(x[:-2]) in (64, 128, 256, 512, 1000, 1024, 240, 480, 500, 960))


def facts(title: str, desc: str = "", params: dict | None = None) -> tuple[str, list]:
    """(ce adăugăm la titlu, contradicțiile găsite)."""
    a = ident.identify(title)
    if not a.brand or a.accessory or not desc:
        return "", []
    t, add, clash = _own(desc), [], []
    phone, tablet, watch, mac = a.brand in ident.PHONES and not a.kinds and not a.nouns - {"ssd"} and not a.system and not any(a.mac), "tableta" in a.kinds, "ceas" in a.kinds, any(a.mac)
    lap = a.system == "laptop"
    if (mac or lap) and not a.ram and (r := _one(m[1] or m[2] for m in RAM.finditer(t))) and 4 <= int(r) <= 128:
        add.append(f"{r}gb ram")
    if phone and a.codes or tablet or mac or lap or "ps5" in a.codes or a.brand == "steam deck":
        cap = _capacity(t)
        if cap and not a.storage:
            add.append(cap + (" ssd" if mac or lap else ""))
        elif cap and a.storage and cap not in a.storage and (phone or mac):
            clash.append(f"titlul spune {'/'.join(sorted(a.storage)).upper()}, descrierea {cap.upper()}")
    if watch and not a.sizes and (mm := _one(m[1] for m in MM.finditer(t))):
        add.append(f"{mm}mm")
    if (watch or tablet) and not a.radio:
        sim = re.search(r"\b(lte|cellular|esim|e-sim|cu sim|4g|5g)\b", t)
        no = re.search(r"\b(?:doar |numai |versiunea |varianta |model )(?:wi-?fi|gps|bluetooth|bt)\b|\bfara (?:sim|lte|cellular)\b", t)
        add += ["wifi"] if no else ["lte"] if sim else []
    if "ps5" in a.codes and not a.variants & {"disc", "digital", "pro"}:
        disc, digi = re.search(r"\b(?:cu (?:disc|disk|unitate|cititor|blu-?ray)|disc edition|disk edition|versiunea (?:cu )?dis[ck]|unitate (?:de )?disc|cititor (?:de )?dis[ck])", t), re.search(r"\bdigital\w*\b|\b(?:fara|nu are|nu include) (?:disc|disk|unitate|cititor)\b", t)
        no = re.search(r"\b(?:fara|nu are|nu include) (?:unitate|cititor)\b", t)      # „nu are unitate de disc” conține și „unitate de disc”
        add += ["digital"] if no else ["disc"] if disc and not digi else ["digital"] if digi and not disc else []
    if a.brand == "xbox" and "seriesx" in a.codes and _capacity(t) == "512gb":
        clash.append("Xbox Series X are 1 TB; cu 512 GB e Series S")
    if "ps5" in a.codes and "disc" in a.variants and re.search(r"\bfara (?:unitate\w*|cititor\w*|dis[ck])\b", t):
        clash.append("titlul spune cu cititor de discuri, descrierea spune fără")
    if "dacă are și obiectiv" in a.gaps:
        solo, lens = re.search(r"\b(?:fara obiectiv\w*|doar (?:body|corp\w*|aparatul)|body only|(?:pt|pentru) body|\(?body\)?)\b", t), re.search(r"\b(?:cu|include|impreuna cu|si|plus) (?:un |doua |2 )?obiectiv\w*|\bobiectiv\w* (?:de )?(?:kit|18|16|24|55|50)\b|\b18\s?-\s?\d{2,3}\b", t)
        add += ["body"] if solo else ["cu obiectiv"] if lens else []
    if "ce conține setul" in a.gaps:
        land, seat = re.search(r"\blandou", t), re.search(r"\bscoic", t)
        add += ["3 in 1"] if re.search(r"\b3 ?(?:in|în) ?1\b", t) or land and seat else ["2 in 1"] if land or seat or re.search(r"\b2 ?in ?1\b", t) else []
    if a.system == "laptop" and not a.specs:
        cpu = re.search(r"\b(i[3579])[\s-]?(\d{4,5}[a-z]{0,2}\d?)\b|\b(ryzen [3579])(?: pro)? (\d{4}[a-z]{0,2})\b", t)
        add += [" ".join(x for x in cpu.groups() if x)] if cpu else []
        gpu = re.search(r"\b(rtx|gtx) ?(\d{3,4})( ?ti)?\b", t)
        add += [gpu[0]] if gpu else []
    if a.brand in ident.BIKES and not a.year and (y := _one(m[1] for m in re.finditer(r"\b(?:an(?:ul)?(?: de)?(?: fabricatie)?|model(?:ul)?|din|fabricat\w* in)\W{0,3}(20[012]\d)\b", t))):
        add.append(y)
    if a.cordless and not a.bundle:
        solo = re.search(r"\b(?:fara acumulator\w*|fara baterii?|doar corp\w*|varianta solo|solo|body only|bare tool)\b", t)
        kit = re.search(r"\b(?:cu |include |\d ?(?:x ?)?)(?:doi |doua |un |o )?(?:acumulator\w*|bateri\w*)\b", t)
        add += ["solo"] if solo else ["cu acumulator"] if kit else []
    if a.brand == "ram" and "server" not in a.kinds:             # memoria de server nu merge într-un calculator obișnuit
        add += ["ecc"] if re.search(r"\b(?:ecc|registered|rdimm|lrdimm)\b", t) and not re.search(r"\b(?:non|fara)[ -]?ecc\b", t) else ["sodimm"] if "sodimm" not in a.kinds and re.search(r"\bso-?\s?dimm\b|\bpentru laptop\w*\b|\bmemorie (?:de )?laptop\b", t) else []
    if "casti" in a.kinds and a.brand == "apple" and a.variants == {"pro"} and not a.codes and not a.gen and (g := _one(m[1] or m[2] for m in re.finditer(r"\b(?:generatia|gen\.?) ?(?:a )?([123])\b|\bairpods pro ([23])\b", t))):
        add.append(f"gen {g}")
    if a.brand == "dji" and "generația" in a.gaps and (g := _one(re.sub(r"\s+", " ", m[0]) for m in re.finditer(r"\b(?:mavic mini|mini [2-5](?: (?:pro|se))?|mini 4k|action [2-6]|pocket [2-4]|mobile \d)\b", t))):
        add.append(g)
    if "airwrap" in a.codes and any(g.startswith("modelul exact") for g in a.gaps) and (g := _one(m[0] for m in re.finditer(r"\bhs0\d\b|\bco-?anda 2x\b", t))):
        add.append(g)
    clash += _other_model(a, t, params or {})
    return " ".join(add), clash


def _numbers(code: str) -> tuple:
    """(literele din față, cifrele) dintr-un cod: „rxv361” → („rxv”, „361”)."""
    return re.match(r"[a-z]*", code)[0], "".join(re.findall(r"\d+", code))


def _other_model(a, t: str, params: dict) -> list:
    """Descrierea vorbește despre alt model din aceeași serie (S25 în titlu, S26 în descriere), iar modelul din titlu nu apare în ea.
    Câmpul „Model” de pe OLX e completat la întâmplare (multe iPhone-uri noi au „1st gen”), deci singur nu dovedește nimic."""
    nums = set(re.findall(r"\d+", t[:600]))
    mine = {c for c in a.codes if re.search(r"\d", c)}
    if not mine or any(set(re.findall(r"\d+", c)) <= nums for c in mine):
        return []
    head = ident.identify(t[:110])
    said = {c for c in head.codes if re.search(r"\d", c)} if head.identifiable and not head.accessory and head.brand == a.brand and head.kinds == a.kinds else set()
    for x, n in map(_numbers, mine):
        for y, m in map(_numbers, said):
            if x == y and n != m and (x or len(n) >= 3 and len(n) == len(m)):
                return ["descrierea vorbește despre alt model"]
    model = norm_text(str(params.get("model") or ""))
    if model and a.brand in ident.PHONES and not a.system and "tableta" not in a.kinds and not re.search(r"\b(?:1st gen|gen 1)\b", model):
        b = ident.identify(model if a.brand in model else f"{a.brand} {model}")
        if b.codes and any(_numbers(c)[1] in nums for c in b.codes) and not {_numbers(c)[1] for c in b.codes} & {_numbers(c)[1] for c in mine}:
            return ["descrierea și câmpul „Model” vorbesc despre alt model"]
    return []


def full(title: str, extra: str = "") -> str:
    """Titlul cu detaliile aflate din descriere, pentru identificare."""
    return f"{title} {extra}" if extra else title


def account_days(user: dict | None, now=None):
    """De câte zile există contul vânzătorului; None dacă nu scrie. Numele nu se citește și nu se păstrează."""
    for k in ("created", "memberSince", "registrationDate"):
        m = re.match(r"(20\d\d)-(\d\d)(?:-(\d\d))?", str((user or {}).get(k) or ""))
        if m:
            return max(0, int(((now or time.time()) - time.mktime((int(m[1]), int(m[2]), int(m[3] or 1), 0, 0, 0, 0, 0, 0))) / 86400))
    return None


def seller_key(user_id) -> str:
    """Un semn scurt pentru contul care vinde, din care nu se poate afla contul (HMAC cu tokenul botului). Folosit doar ca să recunoaștem un vânzător marcat de tine ca fals."""
    token = os.environ.get("TELEGRAM_TOKEN", "")
    return hmac.new(token.encode(), str(user_id).encode(), hashlib.sha256).hexdigest()[:12] if user_id and token else ""


def on_page(html: str) -> dict:
    """Ce spune pagina unui anunț OLX despre cont și publicare: {acc: de câte zile există contul, sk: semnul lui, born: când a fost pus}. Numele nu se citește.
    Lista de anunțuri le are și ea, dar un anunț reluat din memorie nu: fără asta, un telefon vândut de pe un cont făcut acum zece zile ieșea „ofertă sigură”."""
    m = re.search(r'window\.__PRERENDERED_STATE__\s*=\s*("(?:[^"\\]|\\.)*")', html or "")
    try:
        a = json.loads(json.loads(m.group(1)))["ad"]["ad"]
        user = a.get("user") if isinstance(a.get("user"), dict) else {}
    except (AttributeError, KeyError, TypeError, ValueError):
        return {}
    return {k: v for k, v in (("acc", account_days(user)), ("sk", seller_key(user.get("id"))), ("born", str(a.get("createdTime") or ""))) if v not in (None, "")}


def seller_risk(days, below=0.0, bad=0) -> dict:
    """Un cont făcut ieri care vinde la jumătate de preț e semnul clasic de țeapă. bad: de câte ori ai marcat tu contul ca fals."""
    if bad:
        return {"risk": 0.9 if bad >= 2 else 0.6, "why": [f"ai marcat deja {'un anunț' if bad == 1 else f'{bad} anunțuri'} de la același vânzător ca fals"]}
    if days is None:
        return {"risk": 0.0, "why": [], "known": False}
    if days <= 7 and below >= 45:
        return {"risk": 1.0, "why": [f"cont OLX făcut acum {days} {'zi' if days == 1 else 'zile'}, la jumătate de preț: semnul clasic de țeapă"]}
    if days < 30:
        return {"risk": 0.8 if below >= 30 else 0.5, "why": [f"cont OLX făcut acum {days} {'zi' if days == 1 else 'zile'}"]}
    if days < 180 and below >= 40:
        return {"risk": 0.3, "why": ["cont OLX mai nou de 6 luni"]}
    return {"risk": 0.0, "why": []}
