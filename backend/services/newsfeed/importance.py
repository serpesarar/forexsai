"""Haberin ÖNEM seviyesi: fiyata bakmadan, yalnız içerik + kaynak + yayın saatinden.

Neden `urgency` yetmedi: 2026-11-05→12-23 ölçümünde (31 bin başlık × 4 sembol) "yüksek" etiketli haberlerin ardından büyük
hareket oranı "orta" ile aynıydı ve günde ~400 haber "yüksek"ti. Burada sıra şudur:
  critical  planlı birinci sınıf veri/karar açıklandığı an (CPI, PCE, tarım dışı, FOMC/ECB kararı)
  high      ikinci sınıf veri, merkez bankası başkanı, resmi tarife/OPEC kararı, birden çok kaynaklı son dakika
  medium    piyasayla ilgili ilk elden haber
  low       özet, görüş, "borsa yükseldi" gibi SONUÇ anlatan başlık (neden değil), toplayıcı kopyası
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

LEVELS = ("low", "medium", "high", "critical")
LEVEL_RANK = {name: i for i, name in enumerate(LEVELS)}
_ET = ZoneInfo("America/New_York")
_RELEASE_TOLERANCE_MIN = 4


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.I)


# (tür, Türkçe etiket, desen, sınıf, planlı ET saatleri). Sıra önemlidir. sınıf 1 = birinci sınıf, 2 = ikinci sınıf.
_KINDS: tuple[tuple[str, str, re.Pattern[str], int, tuple[str, ...]], ...] = (
    ("fomc", "Fed kararı", _rx(r"\bfomc statement\b|\bfed(?:eral reserve)?\b.{0,25}\b(?:holds|cuts|raises|keeps|leaves|hikes)\b.{0,25}\brates?\b"
                               r"|\bfed (?:interest )?rate decision\b|\bfed funds (?:target )?rate\b.*\d"), 1, ("14:00",)),
    ("ecb", "ECB kararı", _rx(r"\becb\b.{0,25}\b(?:holds|cuts|raises|keeps|leaves|hikes)\b.{0,25}\brates?\b|\becb\b.{0,30}\b(?:deposit|refinancing) .*rate\b.*\d"), 1, ("08:15",)),
    ("nfp", "Tarım dışı istihdam", _rx(r"\bnon-?farm payrolls?\b|\bnfp\b|\bus unemployment rate\b"), 1, ("08:30",)),
    ("cpi", "ABD TÜFE", _rx(r"\b(?:us|u\.s\.)\b.*\bcpi\b|\bcore cpi\b"), 1, ("08:30",)),
    ("pce", "ABD PCE", _rx(r"\bpce\b"), 1, ("08:30", "10:00")),
    ("fed_chair", "Fed başkanı", _rx(r"\bpowell\b|\bwarsh\b|\bfed chair\b"), 2, ()),
    ("gdp", "ABD büyüme", _rx(r"\b(?:us|u\.s\.)\b.*\bgdp\b"), 2, ("08:30",)),
    ("ppi", "ABD ÜFE", _rx(r"\b(?:us|u\.s\.)\b.*\bppi\b"), 2, ("08:30",)),
    ("retail", "Perakende satış", _rx(r"\b(?:us|u\.s\.)\b.*\bretail sales\b"), 2, ("08:30",)),
    ("claims", "Haftalık işsizlik", _rx(r"\bjobless claims\b"), 2, ("08:30",)),
    ("adp", "ADP istihdam", _rx(r"\badp\b"), 2, ("08:15",)),
    ("ism", "ISM", _rx(r"\bism\b"), 2, ("10:00",)),
    ("jolts", "JOLTS", _rx(r"\bjolts\b"), 2, ("10:00",)),
    ("umich", "Michigan güven", _rx(r"\bumich\b|\buniversity of michigan\b"), 2, ("10:00",)),
    ("us_pmi", "ABD PMI", _rx(r"\b(?:us|u\.s\.)\b.*\bpmi\b"), 2, ("09:45",)),
    ("eia_crude", "EIA petrol stoku", _rx(r"\b(?:eia|doe|us)\b.*\bcrude\b.*(?:inventor|stock)|\bcrude oil inventor"), 2, ("10:30", "12:00")),
    ("opec", "OPEC", _rx(r"\bopec\+?(?!\w)"), 2, ()),
    ("tariff", "Tarife/ticaret", _rx(r"\btariffs?\b|\btrade (?:deal|war)\b|\bexport controls?\b"), 2, ()),
    ("geopolitics", "Jeopolitik", _rx(r"\bhormuz\b|\bceasefire\b|\bairstrikes?\b|\bmissiles?\b|\binvasion\b|\btruce\b|\bnuclear\b"), 2, ()),
)
_EVENT_LABELS = {
    "cb_decision": "Faiz kararı", "cb_speak": "Merkez bankası", "macro_print": "Makro veri", "tariff_trade": "Tarife/ticaret", "energy": "Enerji",
    "metals": "Metal", "geopolitics": "Jeopolitik", "politics_us": "ABD siyaseti", "big_tech": "Büyük teknoloji", "germany_eu": "Almanya/AB",
    "market_move": "Piyasa", "other": "Diğer",
}
_FOREIGN = _rx(r"\b(?:uk|boc|boe|boj|rba|rbnz|snb|canad\w+|japan\w*|tokyo|china|chinese|australia\w*|new zealand|swiss|swedish|norw\w+|turk\w+|india\w*|brazil\w*|mexic\w+"
               r"|spain|spanish|french|france|ital\w+|german\w*|euro ?zone|polish|czech|hungar\w+|south africa\w*|korea\w*)\b")
_NUMERIC = _rx(r"\b(?:actual|est\.?|exp\.?|expected|forecast|f'?cast|prev\.?|previous|prior)\b.*\d|\d.*\b(?:est\.?|exp\.?|expected|forecast|prev\.?|previous)\b")
# Sonucu anlatan ya da geçmişi toplayan başlık: hareketin nedeni olamaz.
_RECAP = _rx(r"\b(?:stocks?|shares|futures|nasdaq|dow|s&p|dax|gold|oil|crude|dollar|yields?|bitcoin|wall street|markets?)\b.{0,40}"
             r"\b(?:higher|lower|rises?|rose|falls?|fell|gains?|slips?|slides?|climbs?|jumps?|drops?|edges?|rall(?:y|ies|ied)|closes?|ends?|opens?|steady|mixed|at close)\b"
             r"|\bwrap\b|\brecap\b|\bpreview\b|\bahead of\b|\bafter\b.{0,40}\b(?:data|decision|report)\b|\bweek ahead\b|\bwhat to\b|\bwatch\b|\bprobabilit|\bpricing\b|\bodds\b|\bchance\b|\bpolymarket\b|\bkalshi\b")
_FIRST_HAND = {"official", "squawk", "wire"}
MULTI_SOURCE_MIN = 3


@dataclass(frozen=True)
class Importance:
    """Önem seviyesi, tür ve insan okunur gerekçe."""

    level: str
    kind: str
    label: str
    reason: str
    scheduled: bool = False   # önceden bilinen saatte açıklandı (ancak bunlar "önceden fiyatlanabilir")


def _at_release(ts: float, slots: tuple[str, ...]) -> bool:
    local = datetime.fromtimestamp(ts, timezone.utc).astimezone(_ET)
    minute = local.hour * 60 + local.minute
    return any(-1 <= minute - (int(s[:2]) * 60 + int(s[3:])) <= _RELEASE_TOLERANCE_MIN for s in slots)


def _kind_of(text: str) -> tuple[str, str, int, tuple[str, ...]] | None:
    foreign = bool(_FOREIGN.search(text))
    for kind, label, rx, cls, slots in _KINDS:
        if rx.search(text) and not (foreign and slots and kind not in ("ecb", "eia_crude")):
            return kind, label, cls, slots
    return None


def assess(headline: str, tier: str, event_ts: float, *, n_sources: int = 1, urgency: str = "medium",
           is_opinion: bool = False, event_type: str = "other") -> Importance:
    """Başlığın önem seviyesini verir; fiyat bilgisi kullanmaz, yön söylemez."""
    text = headline or ""
    found = _kind_of(text)
    kind, label = (found[0], found[1]) if found else (event_type, _EVENT_LABELS.get(event_type, event_type))
    if is_opinion or tier == "aggregator":
        return Importance("low", kind, label, "görüş yazısı ya da toplayıcı kopyası")
    first_hand = tier in _FIRST_HAND
    numeric = bool(_NUMERIC.search(text))
    if found and found[3] and _at_release(event_ts, found[3]) and first_hand and (numeric or kind in ("fomc", "ecb")):
        return Importance("critical" if found[2] == 1 else "high", kind, label, "planlı açıklama saatinde, ilk elden", True)
    if _RECAP.search(text):
        return Importance("low", kind, label, "hareketi ya da beklentiyi anlatıyor; nedeni değil")
    if found and first_hand:
        if kind in ("fomc", "ecb"):
            return Importance("high", kind, label, "merkez bankası kararı, planlı saat dışında")
        if not found[3] and (tier == "official" or (urgency == "breaking" and n_sources >= MULTI_SOURCE_MIN)):
            return Importance("high", kind, label, "resmi kaynak ya da birden çok kaynakta son dakika")
        return Importance("medium", kind, label, "ilk elden, planlı açıklama değil")
    if first_hand and event_type not in ("other", "market_move"):
        return Importance("medium", kind, label, "ilk elden piyasa haberi")
    if n_sources >= MULTI_SOURCE_MIN and event_type not in ("other", "market_move"):
        return Importance("medium", kind, label, "birden çok kaynakta")
    return Importance("low", kind, label, "ikinci el ya da genel haber")
