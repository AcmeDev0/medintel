"""Build the static Vercel UI and route API requests to one explicit HTTPS origin."""
import json
import os
import re
import shutil
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined


def build(origin, output):
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+\.[a-zA-Z]{2,}", origin):
        raise ValueError("Set BACKEND_ORIGIN to a trusted HTTPS host without a path")
    env = Environment(loader=FileSystemLoader("templates"), autoescape=True, undefined=StrictUndefined)
    site = output / "static"
    site.mkdir(parents=True, exist_ok=True)
    shutil.copytree("static", site / "static", dirs_exist_ok=True)
    routes = [
        {"src": "/(.*)", "headers": {"X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff",
         "Referrer-Policy": "no-referrer", "Permissions-Policy": "camera=(), microphone=(), geolocation=()"},
         "continue": True},
        {"src": "/api/(.*)", "dest": origin + "/api/$1"},
    ]
    for page in ("index", "research", "workbench", "chat", "classify", "checklists", "about"):
        name = page + ".html"
        (site / name).write_text(env.get_template(name).render(), encoding="utf8")
        route = {"src": "/" if page == "index" else "/" + page + "/?", "dest": "/" + name}
        if page in {"workbench", "research"}:
            route["headers"] = {"Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}
        routes.append(route)
    routes.append({"handle": "filesystem"})
    (output / "config.json").write_text(json.dumps({"version": 3, "routes": routes}), encoding="utf8")


if __name__ == "__main__":
    build(os.environ["BACKEND_ORIGIN"], Path(".vercel/output"))
