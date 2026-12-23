"""Import only positively identified open-access article prose from Europe PMC."""
import re
from xml.etree.ElementTree import ParseError

import httpx
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException


def fetch(pmcid):
    if not re.fullmatch(r"PMC[1-9][0-9]{0,11}", pmcid):
        raise ValueError("Enter a PMCID, for example PMC12345.")
    raw = bytearray()
    with httpx.stream("GET", f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML",
                      timeout=20) as response:
        response.raise_for_status()
        for block in response.iter_bytes():
            raw.extend(block)
            if len(raw) > 10 * 1024 * 1024:
                raise ValueError("Full text exceeds 10 MB.")
    return bytes(raw)


def prose(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def parse(raw, pmcid):
    try:
        root = ElementTree.fromstring(raw)
    except (ParseError, DefusedXmlException) as exc:
        raise ValueError("Invalid article XML.") from exc
    meta = root.find("./front/article-meta")
    if meta is None or root.get("article-type") in {"retraction", "correction", "partial-retraction"}:
        raise ValueError("Unsupported article or correction notice.")
    ids = {n.get("pub-id-type"): prose(n) for n in meta.findall("article-id")}
    if pmcid not in {ids.get("pmcid"), "PMC" + ids.get("pmc", "")}:
        raise ValueError("Article identifier mismatch.")
    if any("retract" in n.get("related-article-type", "") for n in meta.iter("related-article")):
        raise ValueError("Check the retraction notice before use.")
    licences = meta.findall("permissions/license")
    links = {n.get("{http://www.w3.org/1999/xlink}href", "") for licence in licences for n in licence.iter()}
    allowed = [link for link in links if re.fullmatch(
        r"https?://creativecommons\.org/(licenses/by/[234]\.0|publicdomain/zero/1\.0)/?", link
    )]
    if len(licences) != 1 or len(allowed) != 1:
        raise ValueError("No unambiguous supported CC BY or CC0 licence. Check the original.")
    title = prose(meta.find("title-group/article-title"))
    body = root.find("body")
    if not title or body is None or not body.findall(".//p"):
        raise ValueError("No usable article body.")
    credit = prose(meta.find("permissions/copyright-statement"))
    authors = [prose(n) for n in meta.findall(".//contrib/name/surname")]
    if not credit and not authors:
        raise ValueError("Missing author attribution.")
    metadata = {"title": title, "url": f"https://europepmc.org/articles/{pmcid}",
                "rights": (credit or ", ".join(authors)) + " · " + allowed[0],
                "doi": ids.get("doi", ""), "format": "JATS"}
    sections = []
    for part in [*meta.findall("abstract"), *list(body)]:
        if part.tag not in {"abstract", "sec", "p"}:
            continue
        label = "Abstract" if part.tag == "abstract" else prose(part.find("title")) or "Body"
        text = "\n".join(prose(n) for n in part.iter() if n.tag in {"title", "p"})
        if text.strip():
            sections.append((label, text))
    if not sections or all(label == "Abstract" for label, _ in sections):
        raise ValueError("No readable sections.")
    metadata["sections"] = [label for label, _ in sections]
    return metadata, [(i, text) for i, (_, text) in enumerate(sections, 1)]
