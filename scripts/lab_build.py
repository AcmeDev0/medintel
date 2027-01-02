"""Stage only the public files for manual Vercel deployment."""

import base64
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "business.mjs",
    "industry.mjs",
    "scan-worker.js",
    "home.html",
    "home.css",
    "agency-status.json",
    "factory.mjs",
    "factory-core.mjs",
    "discovery.json",
    "pairs.json",
    "routes.mjs",
    "planner.mjs",
    "agent.mjs",
    "regulatory-core.mjs",
    "assessment.mjs",
    "pdf-dossier.mjs",
    "pdf.min.mjs",
    "pdf.worker.min.mjs",
    "cases.mjs",
    "evidence-policy.mjs",
    "core.json",
    "health.json",
    "body-terms.json",
    "guidance.json",
    "planner.css",
    "regional.json",
    "register.json",
    "registry.js",
    "regulatory.html",
    "privacy.html",
    "spotlight.js",
    "supplement.json",
    "mark.svg",
    "plate.js",
    "fonts.css",
    "library.html",
    "library.js",
    "library.css",
    "vercel.json",
    "lab.html",
    "lab.css",
    "lab.js",
    "source-review.mjs",
    "coordinate.mjs",
    "monitor.json",
    "lab-core.mjs",
    "lab-worker.js",
)


def fonts():
    root = ROOT / "beta" / "fonts"
    css = []
    for family, slug, styles in [
        ("DM Sans", "dm-sans", ("normal",)),
        ("Newsreader", "newsreader", ("normal", "italic")),
    ]:
        license_text = (root / f"{slug}-LICENSE.txt").read_text(encoding="utf8")
        css.append("/*" + license_text.replace("*/", "* /") + "*/")
        for style in styles:
            data = (root / f"{slug}-latin-wght-{style}.woff2").read_bytes()
            src = base64.b64encode(data).decode()
            css.append(
                f"@font-face{{font-family:'{family}';font-style:{style};"
                f"font-weight:200 800;font-display:swap;src:url(data:font/woff2;base64,{src}) format('woff2')}}"
            )
    return "\n".join(css)


def public_file(name):
    if name == "fonts.css":
        return fonts()
    if name == "core.json":
        terms = json.loads((ROOT / "beta/terms.json").read_text(encoding="utf8"))
        rows = []
        for phase in ("phase8", "phase9"):
            for line in (
                (ROOT / "corpus" / (phase + ".jsonl")).read_text(encoding="utf8").splitlines()
            ):
                r = json.loads(line)
                rows.append(
                    {
                        k: r[k]
                        for k in (
                            "id",
                            "title",
                            "doi",
                            "year",
                            "domain",
                            "pmid",
                            "license",
                            "regional_query",
                            "journal",
                        )
                    }
                    | {"terms": terms[r["id"]]}
                )
        return json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    pins = {
        "pdf.min.mjs": "3a88402882cfa3e7e72c2c9b5149f52f0f88baf1c5b62aa11a41abdbc2072440",
        "pdf.worker.min.mjs": "1e64c8240e54735ec5913b37acd5134747799cb8c6bb3777c70adbc01232d2aa",
    }
    if name in pins:
        data = (ROOT / "data/pdf-lib/node_modules/pdfjs-dist/build" / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != pins[name]:
            raise ValueError("Install pdfjs-dist@6.5.438 under data/pdf-lib")
        return data.decode("utf8")
    return (ROOT / "beta" / name).read_text(encoding="utf8")


def main():
    url = os.environ["LAB_URL"]
    public = os.environ["LAB_PUBLISHABLE_KEY"]
    if not re.fullmatch(r"https://[a-z0-9]+\.supabase\.co", url):
        raise ValueError("Expected an HTTPS Supabase origin")
    if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", public):
        raise ValueError("Only a publishable key may be used here")
    target = ROOT / "data" / "lab-public"
    target.mkdir(parents=True, exist_ok=True)
    if any(p.name not in FILES or p.is_symlink() or not p.is_file() for p in target.iterdir()):
        raise ValueError("Unexpected file in deployment folder")
    for name in FILES:
        text = public_file(name)
        if name in ("lab.js", "agent.mjs"):
            text = text.replace("SUPABASE_URL", url).replace("PUBLISHABLE_KEY", public)
            if os.environ.get("LAB_MAIL_READY") == "yes":
                text = text.replace("MAIL_ENABLED", "yes")
        if name == "vercel.json":
            headers = json.loads(text)["headers"][0]["headers"]
            if not any(
                h["key"] == "Content-Security-Policy" and url in h["value"] for h in headers
            ):
                raise ValueError("Update the workspace CSP for this origin")
        (target / name).write_text(text, encoding="utf8", newline="\n")
    print("Staged", len(FILES), "public files in", target)


if __name__ == "__main__":
    main()
