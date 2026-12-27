"""Conservative related phrases for retrieval only. Never rewrite cited text."""
import re

GROUPS = (
    ("light therapy", "phototherapy", "blue light treatment"),
    ("kangaroo mother care", "kangaroo care", "skin to skin", "kmc"),
    ("newborns", "newborn", "neonatal", "neonates", "neonate"),
    ("jaundice", "hyperbilirubinemia", "hyperbilirubinaemia"),
    ("bilirubin", "tsb", "serum bilirubin"),
    ("nigeria", "nigerian"),
    ("premature", "preterm", "pre term"),
    ("mammography", "mammographic", "mammograms", "mammogram"),
    ("two views", "two view", "dual view", "dual views", "both views"),
    ("chest radiograph", "chest radiographs", "chest x ray", "cxr"),
    ("magnetic resonance imaging", "mri"),
    ("computed tomography", "ct scan"),
    ("artificial intelligence", "ai"),
    ("electronic health records", "electronic medical records", "ehr", "ehrs", "emr"),
    ("mobile health", "mhealth"),
    ("pulse oximetry", "pulse oximeter", "oxygen saturation"),
    ("antenatal", "prenatal", "pre natal"),
    ("postpartum", "post partum", "postnatal"),
    ("breastfeeding", "breast feeding"),
    ("blood pressure", "bp"),
    ("randomised", "randomized"),
    ("haemorrhage", "hemorrhage"),
)
FILLER = set("which how who where when did can could would should have has had been between using among show does affect compared alongside improve reported two".split())


def normalized(text):
    return " " + " ".join(re.findall(r"[^\W_]+", text.casefold())) + " "


class Concepts:
    def __init__(self, query, keywords):
        text = normalized(query)
        # Allow a modality between the number and “views” in imaging queries.
        text = re.sub(r"\b(two|dual) (mammographic|radiographic|imaging) views?\b",
                      r"\2 \1 view", text)
        self.groups = []
        remaining = dict.fromkeys(w for w in keywords if w not in FILLER and len(w) > 1)
        for group in GROUPS:
            if any(f" {phrase} " in text for phrase in group):
                self.groups.append(group)
                for phrase in group:
                    for w in phrase.split():
                        remaining.pop(w, None)
        self.terms = list(dict.fromkeys([*remaining, *(word for g in self.groups for p in g for word in p.split()
                                                       if len(word) > 2)])) or keywords
        self.groups.extend((w,) for w in remaining)

    def coverage(self, text):
        tokens = normalized(text)
        return sum(any(f" {phrase} " in tokens for phrase in group)
                   for group in self.groups) / max(1, len(self.groups))

    def bonus(self, title, passage):
        title_coverage = self.coverage(title)
        specific = any(" " in phrase and f" {phrase} " in normalized(title)
                       for group in self.groups for phrase in group)
        return (0.32 * title_coverage + 0.22 * self.coverage(passage)
                + 0.15 * specific + 0.16 * (len(self.groups) >= 3 and title_coverage >= 0.8))
