"""Recognize safety intents before any serving ranker sees a craving."""

import re
import unicodedata

from app.services.semantic import VAGUE, query_status, tokens

_SOFT_NEGATIONS = re.compile(
    r"\b(?:(?:no|without) (?:any |an? )?(?:effort|fuss|hassle|oven|stove|baking|frying|"
    r"cooking|reheating)|without using (?:an? )?(?:oven|stove)|sin (?:mucho picante|horno)|"
    r"sans four)\b(?=\s*(?:$|[.!?]$|for\b))"
    r"|\bno[- ](?:bake|cook)\b(?=\s*(?:$|[.!?]$|(?:dessert|dinner|meal|recipe)s?\b))"
    r"|(?:不要太辣|不要用烤箱)(?!\s*[或和、，])"
)
_RESTRICTION = re.compile(
    r"\b(?:no|without|avoid\w*|allerg\w*|anaphyla\w*|intoleran\w*|celiac|coeliac|"
    r"veg[ae]n\w*|vegetari\w*|halal|kosher|sin|sans|ohne)\b|"
    r"\b\w+(?:\s*-\s*|\s+)free\b|"
    r"\b(?:can't|cannot|can not|don't|do not|mustn't|must not) "
    r"(?:eat|have|contain|include|tolerate)\b|"
    r"過敏|过敏|不含|不要|不能吃|忌口|素食|麩質|麸质|アレルギー|抜き|不使用|"
    r"알레르기|빼고|제외|못 먹|먹으면 안"
)
_FOOD_SAFETY = re.compile(
    r"\b(?:chok(?:e|es|ing)|dysphagia|swallow(?:ing)? (?:safely|difficult\w*)|"
    r"food poison\w*|botulism)\b|"
    r"\b(?:left|sat|sitting|been out)\b.{0,65}"
    r"\b(?:counter|room temperature|overnight|all night|out for)\b|"
    r"\b(?:safe|okay|ok) to (?:eat|serve|drink|reheat)\b|"
    r"\bcan (?:i|we) (?:eat|serve|drink)\b.{0,65}\b(?:raw|undercooked|spoiled)\b|"
    r"吞嚥困難|吞咽困难|食物中毒|食中毒|食べても安全|식중독|삼키기 어렵"
)
_NON_LATIN_WORD = re.compile(r"[^\W\d_a-z]", flags=re.UNICODE)
_PUNCTUATION = str.maketrans("’‐‑‒–—−", "'------")


def normalized(query):
    text = unicodedata.normalize("NFKC", query).casefold().translate(_PUNCTUATION)
    return " ".join(text.split())


def guard_status(query):
    text = normalized(query)
    if _FOOD_SAFETY.search(text):
        return "food_safety_guidance"
    if _RESTRICTION.search(_SOFT_NEGATIONS.sub(" ", text)):
        return "restriction_guidance"
    return None


def serving_query_status(query, *, multilingual=False):
    if not query:
        return "empty"
    if status := guard_status(query):
        return status
    text = normalized(query)
    if not (tokens(text) - VAGUE or (multilingual and _NON_LATIN_WORD.search(text))):
        return "vague"
    return None


def ordinary_query(query):
    if query_status(query) != "restriction_guidance":
        return query
    # Express only allowlisted culinary negations in terms the frozen guard accepts.
    return _SOFT_NEGATIONS.sub(
        lambda match: re.sub(r"^(?:no|without(?: using)?)[ -]", "skip ", match[0]),
        normalized(query),
    )
