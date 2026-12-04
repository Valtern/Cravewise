"""Public, USB-loopback Phase 1/2 recommendation replay. No customer DB or .env."""

import argparse
import json
import re
import ssl
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import ValidationError

from app.core.config import BACKEND_DIR
from app.schemas.constraints import MealSearchConstraints
from app.services.search import recommend_from_candidates
from research.phase1.snapshot import candidates, load

SNAPSHOT = BACKEND_DIR / "research/everyday_sources/source-reviewed-catalog.json.gz"
DEFAULT = {
    "budget": 150,
    "available_ingredients": ["potato", "salt"],
    "restrictions": ["vegetarian"],
    "craving": "crispy potatoes",
}
PORT = 18763


def amount(line):
    return line.source_measure or (
        f"{line.quantity.normalize():f} {line.unit}"
        if line.quantity is not None
        else "amount unknown"
    )


def card(meal, request):
    # Keep source notices and attribution intact in the detail. Only the culinary
    # section is eligible for model citations.
    method = re.split(
        r"(?im)^\s*(?:adapted from wikibooks contributors:|source:|source publication:|"
        r"license:|changes:|ingredient composition varies;|copyright |©)",
        meal.instructions,
        maxsplit=1,
    )[0]
    # Keep the source's step boundaries. Adjacent sentences in a step often carry
    # dependent instructions such as removing a cover after the preceding timer.
    steps = [line.strip() for line in method.splitlines() if line.strip()]
    covered, missing = meal.covered_ingredients, meal.missing_ingredients
    cost = meal.estimated_additional_cost
    budget = f"NT${request.budget:f}" if request.budget is not None else "no limit"
    estimate = (
        "Additional portion cost is unknown"
        if cost is None
        else f"Estimated additional portion cost NT${cost:f}"
    )
    prices = []
    for line in missing:
        p = line.pricing
        if line.estimated_cost is None or not p:
            prices.append(f"{line.name}: {line.cost_unavailable_reason or 'unpriced'}")
        else:
            reference = f"ref {p.price_id}" if p.price_id is not None else "reference unavailable"
            prices.append(
                f"{line.name}: NT$" + f"{line.estimated_cost:f} "
                f"({p.evidence_class}, {p.basis}, {reference})"
            )
    ingredients = [f"{line.name} ({amount(line)})" for line in [*covered, *missing]]
    facts = {
        "B": f"{estimate}. Budget: {budget}. Pack prices at checkout may differ."
        + (" Price evidence: " + "; ".join(prices) + "." if prices else ""),
        "P": "On hand: "
        + (", ".join(i.name for i in covered) or "none of the required ingredients")
        + ". Still needed: "
        + (", ".join(i.name for i in missing) or "none")
        + ". Pantry quantities are unverified.",
        "D": "Recipe passed the selected catalog filters: "
        + ", ".join(
            r if r in {"vegetarian", "vegan"} else f"exclude {r}" for r in request.restrictions
        )
        + ". Product labels and cross-contact are unverified."
        if request.restrictions
        else "No dietary filters selected. Dietary suitability is unverified.",
        "I": "Required ingredients: " + "; ".join(ingredients) + ".",
    }
    if request.cook_now:
        facts["P"] += " Cook Now requires every listed ingredient to be on hand."
    if request.excluded_ingredients:
        facts["D"] += " Excluded ingredients: " + ", ".join(request.excluded_ingredients) + "."
    return {
        "id": meal.id,
        "name": meal.name,
        "evidence": {
            **facts,
            **{f"S{i}": step for i, step in enumerate(steps, 1)},
            **{f"I{i}": item for i, item in enumerate(ingredients[:99], 1)},
        },
        "instructions": meal.instructions,
        "attribution": meal.attribution.model_dump(mode="json") if meal.attribution else None,
    }


class Catalog:
    def __init__(self):
        data, self.digest = load(SNAPSHOT)
        self.recipes = candidates(data)
        self.as_of = datetime.fromisoformat(data["captured_at"])

    def search(self, body):
        request = MealSearchConstraints.model_validate(
            {**body, "recipe_scope": "all", "search_mode": "ordinary", "limit": 5, "offset": 0}
        )
        clock = self.as_of

        class PriceClock(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock.astimezone(tz)

        local = SimpleNamespace(
            semantic_enabled=True,
            semantic_verifier_enabled=False,
            semantic_model_dir=str(BACKEND_DIR / ".semantic-model"),
        )
        with (
            patch("app.services.recommendations.datetime", PriceClock),
            patch("app.services.semantic.get_settings", return_value=local),
        ):
            response = recommend_from_candidates(self.recipes, request)
        return {
            "request": request.model_dump(mode="json"),
            "as_of": clock.date().isoformat(),
            "catalog": self.digest,
            "revision": response.catalog_revision,
            "price_revision": response.confirmed_price_revision,
            "status": response.craving_status,
            "total": response.total_feasible,
            "recipes": [card(meal, request) for meal in response.recommendations],
        }


def serve(catalog, pairing_dir):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/recipes":
                return self.send_error(404)
            try:
                self.connection.settimeout(5)
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 8192:
                    return self.send_error(413)
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    return self.send_error(400)
                result = json.dumps(catalog.search(body), ensure_ascii=False).encode()
            except (ValueError, ValidationError, TimeoutError):
                return self.send_error(400)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(result)))
            self.end_headers()
            self.wfile.write(result)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", PORT), Handler) as server:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(pairing_dir / "catalog-cert.pem", pairing_dir / "catalog-key.pem")
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        print(f"Public recipe replay ready on loopback port {PORT}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pairing-dir", type=Path, help="APK build directory containing the TLS pair"
    )
    parser.add_argument(
        "--bundle", type=Path, help="Write the exact default request for offline use."
    )
    args = parser.parse_args()
    catalog = Catalog()
    if args.bundle:
        args.bundle.write_text(
            json.dumps(catalog.search(DEFAULT), ensure_ascii=False), encoding="utf-8"
        )
    else:
        if not args.pairing_dir:
            parser.error("--pairing-dir is required to serve the USB catalog")
        serve(catalog, args.pairing_dir)
