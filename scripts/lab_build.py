"""Stage only the public files for manual Vercel deployment."""

import base64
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
        text = fonts() if name == "fonts.css" else (ROOT / "beta" / name).read_text(encoding="utf8")
        if name == "lab.js":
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
