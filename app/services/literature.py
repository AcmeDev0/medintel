"""Local screening of indexed prose. Extract quotations, never infer missing facts."""
import re

FIELDS = {
    "Objective": r"objective|purpose|aim(?:ed|s)?|sought to|we (?:investigated|evaluated)",
    "Design": r"randomi[sz]ed|cross[- ]sectional|cohort|case[- ]control|prospective|retrospective|qualitative|systematic review|meta-analysis|mixed.methods|study design|pilot study",
    "Population": r"eligible|inclusion criteria|participants|patients|infants|neonates|newborns|adults|children|respondents|enrolled|recruited",
    "Sample size": r"n\s*=\s*\d+|(?:recruited|enrolled|included|randomi[sz]ed|analysed|analyzed|sample size of)\s+(?:a total of )?\d[\d,]*|\d[\d,]* (?:eligible |adult )?(?:patients|participants|infants|neonates|newborns|children|subjects|studies|respondents|adults)",
    "Setting": r"setting|conducted (?:at|in)|hospitals?|clinics?|rural|urban|study site",
    "Intervention or exposure": r"intervention|exposure|received|treated with|assigned to",
    "Comparator": r"compared (?:to|with)|versus|control (?:group|arm)|placebo|usual care",
    "Outcomes": r"(?:primary |secondary )?(?:outcomes?|endpoints?)|measured|outcome measures",
    "Findings": r"we (?:found|observed)|results showed|no difference|associated with|significant(?:ly)?|increased|decreased|reduced|higher than|lower than",
    "Uncertainty": r"confidence intervals?|CI|credible intervals?|standard errors?|p\s*[=<>]\s*\d+",
    "Limitations": r"limitations?|limited by|small sample|underpowered|cannot be generali[sz]ed|lack of|selection bias",
    "Future research": r"(?:future|further|additional|more|larger) (?:research|work|studies|trials|investigations)|needs? (?:further )?validation|remain(?:s)? (?:unclear|unknown)",
}
THEMES = {
    "Would the findings transfer to other sites?": r"single[- ](?:site|cent(?:er|re)|hospital)|generali[sz]ab\w*|multicen\w+|external validity",
    "Would a larger sample improve precision?": r"small sample|sample size|underpowered|larger (?:sample|studies|trials)|statistical power",
    "Do outcomes persist over longer follow-up?": r"follow[- ]?up|long[- ]term|short duration",
    "Can independent data reproduce the results?": r"external validation|independent (?:validation|cohort)|replicat\w+",
    "How might selection or confounding affect the result?": r"selection bias|confound\w+|sampling bias",
}


def patterns(rules):
    return {key: re.compile(r"\b(?:" + pattern + r")\b", re.I) for key, pattern in rules.items()}


MARKERS = patterns(FIELDS)
TOPICS = patterns(THEMES)
LEADS = {"Limitations", "Future research"}
DOMAINS = ("bias", "directness", "precision", "measurement")


def grade(ratings):
    for level, label in (("high", "High concern"), ("unclear", "Incomplete"),
                         ("some", "Some concerns")):
        if any(ratings[key] == level for key in DOMAINS):
            return label
    return "Low concern"


def extract(rows, sections):
    cells, scores, signals = {}, {}, {}
    for row in rows:
        page = row["page"]
        section = sections[page - 1] if sections else ""
        if re.match(r"references|bibliography|acknowledg", section, re.I):
            continue
        body = row["body"]
        spans = [0, *(m.end() for m in re.finditer(r"(?<=[.!?])\s+|\n+", body)), len(body)]
        for i, start in enumerate(spans[:-1]):
            sentence = body[start:spans[i + 1]].strip()
            if len(sentence) < 12 or len(sentence) > 650:
                continue
            if re.fullmatch(r"(?:limitations?[:. ]+)?(?:this|our|the) study has (?:\w+ )?limitations?[.:]?", sentence, re.I):
                if i + 2 >= len(spans):
                    continue
                sentence = body[start:spans[i + 2]].strip()
                if len(sentence) > 650:
                    continue
            evidence = {"quote": sentence, "page": page, "section": section, "chunk": row["ordinal"]}
            for name, marker in MARKERS.items():
                match = marker.search(sentence)
                if not match:
                    continue
                score = int(match.start() < 12) + int(bool(re.search(r"\b(we|our|this study)\b", sentence, re.I)))
                if i == 0 and row["ordinal"] > 1 and sentence[0].islower():
                    score -= 3
                if sentence[-1] not in ".!?":
                    score -= 2
                if re.search(r"\b(?:previous|other|several|prior) (?:studies|trials)|et al\.", sentence, re.I):
                    score -= 4
                if name == "Design" and re.search(r"retrospective|prospective|randomi[sz]ed|study design", sentence, re.I):
                    score += 3
                if name == "Sample size" and re.search(r"screened|screening|surveillance", sentence, re.I):
                    score -= 2
                if name in LEADS:
                    for topic, trigger in TOPICS.items():
                        if score >= 0 and trigger.search(sentence):
                            signals.setdefault(topic, evidence)
                    score += int("limitation" in section.lower())
                elif name in {"Findings", "Uncertainty"}:
                    score += 2 * int("result" in section.lower()) + int(bool(re.search(r"\d", sentence)))
                else:
                    score += 2 * int("method" in section.lower())
                if score >= 0 and score > scores.get(name, -1):
                    cells[name], scores[name] = evidence, score
    return {"fields": {name: cells.get(name) for name in FIELDS}, "signals": signals}


def compare(records):
    topics = {}
    missing = {}
    for paper in records:
        for name, cell in paper["fields"].items():
            if cell is None:
                missing.setdefault(name, []).append(paper["id"])
        for topic, evidence in paper.pop("signals").items():
            topics.setdefault(topic, []).append({"id": paper["id"], **evidence})
    gaps = [{"question": topic, "support": support} for topic, support in topics.items()]
    gaps.sort(key=lambda gap: -len(gap["support"]))
    return {"method": "MedIntel screening v1", "records": records, "gaps": gaps, "not_detected": missing,
            "caution": "English marker matches may describe other studies or miss context. Check original papers, overlapping cohorts, synonyms and wider databases. These leads do not establish a research gap."}
