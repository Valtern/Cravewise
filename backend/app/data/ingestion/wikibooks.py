"""Bounded official MediaWiki revision adapter; text only, no rendered HTML/images."""

import html
import re
from datetime import datetime
from urllib.parse import quote, urlencode

from app.data.ingestion.normalize import NUMBER, ingredient_alias, normalize_measure, quantity_text
from app.data.ingestion.parsers import digest, recipe_report

DEFAULT_TITLES = (
    "Cookbook:Adobo Chicken (Philippine)",
    "Cookbook:Adobo Sauce",
    "Cookbook:Adult Macaroni and Cheese",
    "Cookbook:Afghan Bread",
    "Cookbook:Agar Jelly",
    "Cookbook:Agedashi Tofu",
    "Cookbook:Agnolotti Pasta Soup (Agnolotti in Brodo)",
    "Cookbook:Ají de Gallina (Peruvian Chili Chicken)",
    "Cookbook:Albanian Stewed Fig Pudding",
    "Cookbook:Albanian Vegetable Pie",
    "Cookbook:Ale, Mustard and Winter Vegetable Pie",
    "Cookbook:Alfredo Sauce",
)
API = "https://en.wikibooks.org/w/api.php"


def revision_url(titles: tuple[str, ...]) -> str:
    if not 1 <= len(titles) <= 20 or any(
        not title.startswith("Cookbook:") or len(title) > 180 or "|" in title for title in titles
    ):
        raise ValueError("Choose 1–20 explicit Cookbook page titles")
    return (
        API
        + "?"
        + urlencode(
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "prop": "revisions|info",
                "inprop": "url",
                "rvprop": "ids|timestamp|content",
                "rvslots": "main",
                "meta": "siteinfo",
                "siprop": "rightsinfo",
                "titles": "|".join(titles),
            }
        )
    )


def plain(text: str) -> str:
    # Only presentation markup; unknown templates remain visible and unresolved.
    text = re.sub(
        r"\[\[([^\[\]]+)\]\]", lambda m: m[1].split("|")[-1].removeprefix("Cookbook:"), text
    )
    text = re.sub(r"\{\{cb\|([^{}|]+)\}\}", lambda m: m[1], text, flags=re.I)
    text = re.sub(
        rf"\{{\{{convert\|({NUMBER})\|(g|kg|ml|l)\|(?:oz|lb|cups?)\}}\}}",
        r"\1 \2",
        text,
        flags=re.I,
    )
    return html.unescape(text.replace("'''", "").replace("''", "")).strip()


def ingredient_line(line: str) -> dict:
    text = quantity_text(plain(line.lstrip("* ")))
    # Authored SI alternative, never a density conversion performed by us.
    alternative = re.match(rf"^.+?\(({NUMBER})\s*(g|kg|ml|l)\)\s+(.+)$", text, re.I)
    if alternative:
        quantity, unit, name = alternative.groups()
        text = f"{quantity} {unit} {name}"
    match = re.match(
        rf"^({NUMBER})\s*(?:(metric (?:teaspoons?|tablespoons?|cups?)|us cups?|"
        r"kilograms?|grams?|kg|g|millilit(?:er|re)s?|ml|lit(?:er|re)s?|l|"
        r"ounces?|oz|pounds?|lbs?|pieces?|cloves?|teaspoons?|tsp|tablespoons?|tbsp|tbs|cups?)\b\s*)?(.*)$",
        text,
        re.I,
    )
    if match:
        amount, unit, original = match.groups()
        measure = amount + (" " + unit if unit else "")
    else:
        original, measure = text, ""
    # A comma followed solely by a reviewed prep term is presentation, not identity.
    name = re.sub(
        r",\s*(?:finely |roughly )?(?:chopped|sliced|diced|minced|peeled|grated|crushed)$",
        "",
        original,
        flags=re.I,
    )
    canonical = ingredient_alias(name)
    item = {"original": original, "measure": measure, "original_line": line, "canonical": canonical}
    item["measure_rule"] = "source-explicit-SI-alternative" if alternative else "explicit-prefix"
    try:
        amount, unit = normalize_measure(measure, canonical)
        item.update(quantity=str(amount), unit=unit)
    except ValueError:
        pass
    return item


def parse_wikibooks(payload: object, fetched_at: datetime, api_url: str) -> tuple[list, dict]:
    if (
        not isinstance(payload, dict)
        or "error" in payload
        or not isinstance(payload.get("query"), dict)
    ):
        raise ValueError("Invalid Wikibooks query response")
    pages = payload["query"].get("pages")
    if not isinstance(pages, list) or len(pages) > 20:
        raise ValueError("Expected at most 20 Wikibooks revision pages")
    rights = payload["query"].get("rightsinfo", {})
    result, missing = {}, []
    malformed = duplicates = 0
    for page in pages:
        if not isinstance(page, dict):
            malformed += 1
            continue
        if page.get("missing") or "pageid" not in page:
            missing.append(page.get("title", "unknown"))
            continue
        try:
            title = page["title"]
            revision = page["revisions"][0]
            slot = revision["slots"]["main"]
            content = slot["content"]
            if (
                not isinstance(title, str)
                or not title.startswith("Cookbook:")
                or not isinstance(content, str)
                or slot.get("contentmodel") != "wikitext"
            ):
                raise ValueError("Not a Cookbook wikitext page")
            if (
                len(content) > 200_000
                or not str(page["pageid"]).isdigit()
                or not str(revision["revid"]).isdigit()
            ):
                raise ValueError("Invalid or oversized revision")
        except (KeyError, IndexError, TypeError, ValueError):
            malformed += 1
            continue
        ingredients, issues, steps = [], [], []
        section = None
        for line in content.splitlines():
            heading = re.fullmatch(r"(={2,})\s*(.*?)\s*\1", line.strip())
            if heading:
                if len(heading[1]) == 2:
                    section = heading[2].lower().strip()
                continue
            if section == "ingredients" and line.strip():
                if not re.match(r"^\s*\*[^*]", line):
                    issues.append("unparsed ingredient content: " + line)
                    continue
                item = ingredient_line(line.strip())
                ingredients.append(item)
                if not item["canonical"]:
                    issues.append("unmapped ingredient: " + item["original"])
                if not item.get("quantity"):
                    issues.append("unsupported measure: " + item["measure"])
            elif (
                section in {"procedure", "preparation", "directions", "instructions", "method"}
                and line.strip()
            ):
                steps.append(plain(line.lstrip("# ")))
        if not ingredients:
            issues.append("no parsed ingredients")
        if not steps:
            issues.append("missing instructions")
        source_url = "https://en.wikibooks.org/wiki/" + quote(title.replace(" ", "_"), safe=":")
        data = {
            "source": "wikibooks",
            "external_id": str(page["pageid"]),
            "page_title": title,
            "revision_id": str(revision["revid"]),
            "revision_timestamp": revision.get("timestamp"),
            "revision_url": f"https://en.wikibooks.org/w/index.php?oldid={revision['revid']}",
            "name": title.removeprefix("Cookbook:"),
            "instructions": "\n".join(steps),
            "ingredients": ingredients,
            "issues": issues,
            "original_wikitext": content,
            "license": {
                "status": "pending-rights-review",
                "site_rights": rights,
                "policy_url": "https://en.wikibooks.org/wiki/Wikibooks:Copyrights",
                "attribution_url": source_url,
                "history_url": source_url + "?action=history",
                "obligations": "Review license, attribution/share-alike and separate image rights.",
                "images_copied": False,
            },
            "normalization_policy": "exact-aliases-units-v2",
        }
        data["content_hash"] = digest(data)
        data.update(source_url=source_url, api_url=api_url, fetched_at=fetched_at.isoformat())
        if data["external_id"] in result:
            duplicates += 1
            if result[data["external_id"]]["content_hash"] != data["content_hash"]:
                raise ValueError("Conflicting duplicate Wikibooks page ID")
        else:
            result[data["external_id"]] = data
    recipes = sorted(result.values(), key=lambda r: r["external_id"])
    report = recipe_report(recipes, len(pages) - len(missing), malformed, duplicates)
    report["requested_pages"] = len(pages)
    report["missing_pages"] = missing
    report["bounded_candidate_set"] = True
    return recipes, report
