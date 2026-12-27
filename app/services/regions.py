"""Conservative African geography signals for human screening. Never infer a confirmed site."""
import json
import re
import unicodedata
from collections import Counter

from app.services import catalogue

# Sovereign states grouped using https://unstats.un.org/unsd/methodology/m49/overview/
GROUPS = {
    "Northern": "Algeria|Egypt|Libya|Morocco|Sudan|Tunisia",
    "Western": "Benin|Burkina Faso|Cabo Verde|Côte d’Ivoire|Gambia|Ghana|Guinea|Guinea-Bissau|Liberia|Mali|Mauritania|Niger|Nigeria|Senegal|Sierra Leone|Togo",
    "Middle": "Angola|Cameroon|Central African Republic|Chad|Republic of the Congo|Democratic Republic of the Congo|Equatorial Guinea|Gabon|São Tomé and Príncipe",
    "Eastern": "Burundi|Comoros|Djibouti|Eritrea|Ethiopia|Kenya|Madagascar|Malawi|Mauritius|Mozambique|Rwanda|Seychelles|Somalia|South Sudan|Tanzania|Uganda|Zambia|Zimbabwe",
    "Southern": "Botswana|Eswatini|Lesotho|Namibia|South Africa",
}
COUNTRIES = {name: group for group, names in GROUPS.items() for name in names.split("|")}


def normalize(text):
    ascii_text = "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", ascii_text).strip()


ALIASES = {normalize(name): name for name in COUNTRIES}
ALIASES.update({
    "ivory coast": "Côte d’Ivoire", "cape verde": "Cabo Verde", "swaziland": "Eswatini",
    "democratic republic of congo": "Democratic Republic of the Congo",
    "dr congo": "Democratic Republic of the Congo", "congo kinshasa": "Democratic Republic of the Congo",
    "republic of congo": "Republic of the Congo", "congo brazzaville": "Republic of the Congo",
    "sao tome e principe": "São Tomé and Príncipe",
    "papua new guinea": None, "new guinea": None, "guinea pig": None, "guinea pigs": None,
    "guinea worm": None, "guinea fowl": None, "guinea grass": None, "gulf of guinea": None,
    "niger delta": None, "niger state": None, "niger river": None, "aspergillus niger": None,
    "benin city": None, "benin republic": "Benin", "sudan stain": None, "sudan black": None,
})
NAMES = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(ALIASES, key=len, reverse=True))) + r")\b")
METHOD = re.compile(r"\b(methods?|methodology|study setting|study sites?|study population|participants|recruitment|study design|patients and methods)\b", re.I)


def signals(meta, sections):
    hits = {}
    broad = False
    for field, text in [("title", meta["title"]), *sections]:
        if field != "title":
            label = meta["sections"][field - 1]
            if label == "Abstract":
                field = "abstract"
            elif METHOD.search(label):
                field = "methods"
            else:
                continue
        normalized = normalize(text)
        broad |= bool(re.search(r"\bafrica[n]?\b", normalized))
        for match in NAMES.finditer(normalized):
            name = ALIASES[match.group()]
            if name and field not in hits.setdefault(name, []):
                hits[name].append(field)
    return {"countries": hits, "africa_term": broad}


def read_signals(rows):
    data = json.loads((catalogue.ROOT / "regions.json").read_text(encoding="utf8"))
    if data["snapshot"] != catalogue.snapshot_id(rows) or data["records"].keys() != rows.keys():
        raise ValueError("Stale regional data")
    return data["records"]


def summarize(rows, evidence, terms, country="", methods=False, domain="", offset=0):
    """Count distinct articles per cell. Keep the denominator independent of the country filter."""
    cells = {region: Counter() for region in GROUPS}
    counts = Counter()
    totals = Counter()
    selected = []
    matched = broad_only = 0
    for key in terms:
        row = rows[key]
        if domain and row["domain"] != domain:
            continue
        totals[row["domain"]] += 1
        flags = evidence[key]
        names = {n: fields for n, fields in flags["countries"].items() if not methods or "methods" in fields}
        if not names:
            broad_only += int(flags["africa_term"] and not flags["countries"])
            continue
        matched += 1
        counts.update(names.keys())
        for region in {COUNTRIES[n] for n in names}:
            cells[region][row["domain"]] += 1
        if not country or country in names:
            selected.append({"id": key, "title": row["title"], "url": row["url"],
                             "domain": row["domain"], "year": row["year"], "signals": names})
    return {"domains": catalogue.LABELS, "totals": totals, "screened": sum(totals.values()),
            "matched": matched, "broad_only": broad_only, "regions": cells,
            "countries": {k: counts[k] for k in sorted(COUNTRIES)}, "selected": len(selected),
            "records": selected[offset:offset + 20]}
