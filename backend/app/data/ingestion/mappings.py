"""Reviewed exact aliases, not translation or fuzzy matching.

Identity aliases use the existing vocabulary plus explicit ingestion-only additions.
Ambiguous generic flour/pepper/coriander, meats and mixed sauces stay unmapped.
These mappings establish identity, not an allergy-safety certification.
"""

import json
from pathlib import Path

from app.data.seed_catalog import FIXTURE_DIR

CANONICAL = {
    item["name"]: item
    for item in json.loads((FIXTURE_DIR / "ingredients.json").read_text(encoding="utf-8"))
}
REVIEWED_INGREDIENTS = json.loads(
    (Path(__file__).parent.parent / "reviewed_ingredients.json").read_text(encoding="utf-8")
)
# Reviewed identities are available to ingestion. Explicit catalog promotion,
# never API startup or daily source discovery, makes them pantry-visible.
CANONICAL.update({item["name"]: item for item in REVIEWED_INGREDIENTS})
REVIEWED_RECIPES = json.loads(
    (Path(__file__).parent.parent / "reviewed_recipes.json").read_text(encoding="utf-8")
)
CANONICAL.update({item["name"]: item for item in REVIEWED_RECIPES["new_ingredients"]})
# Ingestion vocabulary only: does not seed or alter the operational catalog.
# Tags declare known constituents, never absence of allergens/diets. Every
# promotion still requires an explicit restriction review (including blends).
for name, unit, tags in [
    ("olive oil", "ml", []),
    ("plain flour", "g", ["contains-gluten"]),
    ("bread flour", "g", ["contains-gluten"]),
    ("self-raising flour", "g", ["contains-gluten"]),
    ("cornstarch", "g", []),
    ("chili powder", "g", []),
    ("baking powder", "g", []),
    ("baking soda", "g", []),
    ("coriander leaf", "g", []),
    ("coriander seed", "g", []),
    ("lime", "g", []),
    ("caster sugar", "g", []),
    ("brown sugar", "g", []),
    ("icing sugar", "g", []),
    ("thyme", "g", []),
    ("vanilla extract", "ml", []),
    ("tomato puree", "g", []),
    ("tomato paste", "g", []),
    ("bay leaf", "g", []),
    ("cinnamon", "g", []),
    ("turmeric", "g", []),
    ("nutmeg", "g", []),
    ("shallot", "g", []),
    ("white wine vinegar", "ml", []),
    ("red wine vinegar", "ml", []),
    ("white wine", "ml", []),
    ("red wine", "ml", []),
    ("honey", "g", []),
    ("chicken stock", "ml", ["contains-chicken"]),
    ("beef stock", "ml", ["contains-beef"]),
    ("parmesan cheese", "g", ["contains-dairy"]),
    ("mint", "g", []),
    ("fish sauce", "ml", ["contains-seafood"]),
    ("egg yolk", "piece", ["contains-egg"]),
    ("almond", "g", []),
    ("sunflower oil", "ml", []),
    ("yeast", "g", []),
    ("allspice", "g", []),
    ("cardamom", "g", []),
    ("leek", "g", []),
]:
    CANONICAL[name] = {"name": name, "unit": unit, "tags": tags}
REAL_CATALOG = json.loads(
    (Path(__file__).parent.parent / "real_catalog.json").read_text(encoding="utf-8")
)
CANONICAL.update({item["name"]: item for item in REAL_CATALOG["new_ingredients"]})
DISCOVERY_CATALOG = json.loads(
    (Path(__file__).parent.parent / "discovery_catalog.json").read_text(encoding="utf-8")
)
CANONICAL.update({item["name"]: item for item in DISCOVERY_CATALOG["new_ingredients"]})
PRACTICAL_CATALOG = json.loads(
    (Path(__file__).parent.parent / "practical_catalog.json").read_text(encoding="utf-8")
)
CANONICAL.update({item["name"]: item for item in PRACTICAL_CATALOG["new_ingredients"]})


# Only identity metadata is loaded by ingestion/API imports. The full source
# bundle is read solely by the explicit offline promotion command.
def _append_reviewed_ingredients(path: Path, *, catalog: str, optional: bool = False) -> list:
    if optional and not path.exists():
        return []
    additions = json.loads(path.read_text(encoding="utf-8"))
    names = {item["name"] for item in additions}
    if names & set(CANONICAL) or len(names) != len(additions):
        raise ValueError(f"{catalog} cannot replace or duplicate a canonical ingredient")
    CANONICAL.update({item["name"]: item for item in additions})
    return additions


EXPANSION_INGREDIENTS = _append_reviewed_ingredients(
    Path(__file__).parent.parent / "expansion_ingredients.json", catalog="Expansion"
)
# An incomplete offline milestone need not add empty placeholder manifests.
# Explicit Asian activation requires all three final artifacts to be present.
ASIAN_INGREDIENTS = _append_reviewed_ingredients(
    Path(__file__).parent.parent / "asian_ingredients.json", catalog="Asian", optional=True
)
MEAL_ALIASES = {name: name for name in CANONICAL} | {
    "onions": "onion",
    "carrots": "carrot",
    "potatoes": "potato",
    "tomatoes": "tomato",
    "eggs": "egg",
    "garlic clove": "garlic",
    "garlic cloves": "garlic",
    "spring onions": "green onion",
    "spring onion": "green onion",
    "green onions": "green onion",
    # Independent FoodOn/Wikibooks identity review; see ingredient_matching_decisions.json.
    "scallion": "green onion",
    "scallions": "green onion",
    "chicken breasts": "chicken breast",
    "chicken thighs": "chicken thigh",
    "minced beef": "ground beef",
    "beef mince": "ground beef",
    "pork mince": "ground pork",
    "minced pork": "ground pork",
    "vegetable oil": "cooking oil",
    "vegetable stock": "vegetable stock",
    "coconut milk": "coconut milk",
    "cheddar": "cheddar cheese",
    "peas": "pea",
    "mushrooms": "mushroom",
    "lentils": "lentil",
    "chickpeas": "chickpea",
    "cucumbers": "cucumber",
    "sweet potatoes": "sweet potato",
    "bananas": "banana",
    "apples": "apple",
    "peanuts": "peanut",
    # 2026-10-08 source-label review: spelling/plural only, same edible form.
    # No flour, dairy, grain-form or prepared-mixture substitutions approved.
    "walnuts": "walnut",
    "hazelnuts": "hazelnut",
    "breadcrumbs": "bread crumbs",
    "prawns": "shrimp",
    "chilli": "chili",
    "chillies": "chili",
    "sesame seeds": "sesame seed",
    "kidney beans": "red kidney bean",
    "all-purpose flour": "plain flour",
    "all purpose flour": "plain flour",
    "self raising flour": "self-raising flour",
    "corn starch": "cornstarch",
    "bicarbonate of soda": "baking soda",
    "cilantro": "coriander leaf",
    "coriander leaves": "coriander leaf",
    "fresh coriander": "coriander leaf",
    "coriander seeds": "coriander seed",
    "limes": "lime",
    "lemons": "lemon",
    "red pepper": "bell pepper",
    "red peppers": "bell pepper",
    "green pepper": "bell pepper",
    "green peppers": "bell pepper",
    "yellow pepper": "bell pepper",
    "red chilli": "chili",
    "red chillies": "chili",
    "green chilli": "chili",
    "green chillies": "chili",
    "chilli powder": "chili powder",
    "tomato purée": "tomato puree",
    "bay leaves": "bay leaf",
    "ground cinnamon": "cinnamon",
    "ground cumin": "cumin",
    "cumin seeds": "cumin",
    "ground nutmeg": "nutmeg",
    "turmeric powder": "turmeric",
    "fresh thyme": "thyme",
    "fresh basil": "basil",
    "fresh parsley": "parsley",
    "dried oregano": "oregano",
    "shallots": "shallot",
    "double cream": "cream",
    "heavy cream": "cream",
    "plain yogurt": "yogurt",
    "plain yoghurt": "yogurt",
    "yoghurt": "yogurt",
    "parmesan": "parmesan cheese",
    "unsalted butter": "butter",
    "salted butter": "butter",
    "extra virgin olive oil": "olive oil",
    "white granulated sugar": "sugar",
    "granulated sugar": "sugar",
    "red onions": "onion",
    "red onion": "onion",
    "egg yolks": "egg yolk",
    "almonds": "almond",
    "sesame seed oil": "sesame oil",
    "leeks": "leek",
}
MEAL_ALIASES.update(
    {
        alias: name
        for alias, name in DISCOVERY_CATALOG["reviewed_exact_aliases"].items()
        if name in CANONICAL
    }
)

TAICHUNG_PRODUCTS = {
    "胡蘿蔔": "carrot",
    "青蔥": "green onion",
    "胡瓜": "cucumber",
    "甘藍（平地高麗菜）": "cabbage",
    "甘藍(平地高麗菜)": "cabbage",
    "香蕉(內銷)": "banana",
    "花椰菜": "cauliflower",
    "洋蔥(內銷)": "onion",
    "蒜頭": "garlic",
    "白蝦": "shrimp",
    "雞蛋": "egg",
}
# Named varieties remain explicit; paddy, sprouts and unspecified/processed
# products do not inherit the canonical identity of a different edible product.
MOA_PRODUCTS = {
    "胡蘿蔔-未洗": "carrot",
    "胡蘿蔔-清洗": "carrot",
    "洋蔥-本產": "onion",
    "洋蔥-進口": "onion",
    "甘藍-初秋": "cabbage",
    "甘藍-改良種": "cabbage",
    "甘藍-進口": "cabbage",
    "花椰菜-青梗": "cauliflower",
    "花椰菜-白梗": "cauliflower",
    "青花苔": "broccoli",
    "菠菜": "spinach",
    "蒜頭-蒜球": "garlic",
    "馬鈴薯-本產": "potato",
    "馬鈴薯-進口": "potato",
    "香蕉": "banana",
    "香蕉-其他": "banana",
    "茄子-麻荸茄": "eggplant",
    "胡瓜-黑刺": "cucumber",
    "番茄-牛蕃茄": "tomato",
    "甜椒-青椒": "bell pepper",
    "甜椒-紅椒": "bell pepper",
    "甜椒-黃椒": "bell pepper",
    # Narrow 0.4 review. Unspecified/processed/ornamental products do not
    # inherit these identities; evidence and rejected neighbors are audited.
    "蘋果-富士進口": "apple",
    "蘋果-金冠": "apple",
    "辣椒-紅小": "chili",
    "辣椒-朝天椒": "chili",
    "辣椒-青小": "chili",
    "薑-老薑": "ginger",
    "薑-嫩薑": "ginger",
    "薑-粉薑": "ginger",
    "敏豆-白豆": "green bean",
    "敏豆-醜豆": "green bean",
    "敏豆-粉豆": "green bean",
    "萵苣菜-結球萵": "lettuce",
    "萵苣菜-蘿美": "lettuce",
    "萵苣菜-進口 結球萵": "lettuce",
    "萵苣菜-進口 蘿美": "lettuce",
    "洋菇": "mushroom",
    "巴西利": "parsley",
    "南瓜-圓形": "pumpkin",
    "南瓜-木瓜形": "pumpkin",
    "菠菜-角葉": "spinach",
    "菠菜-圓葉": "spinach",
    "甘薯-臺農57號": "sweet potato",
    "甘薯-臺農66號": "sweet potato",
    "番茄-牛番茄": "tomato",
    "番茄-黑柿": "tomato",
}
for item in REVIEWED_INGREDIENTS:
    for source, aliases in item["source_aliases"].items():
        product_map = {"taichung": TAICHUNG_PRODUCTS, "moa-trade": MOA_PRODUCTS}[source]
        for alias in aliases:
            product_map[alias] = item["name"]
for item in REAL_CATALOG["new_ingredients"]:
    for source, aliases in item.get("source_aliases", {}).items():
        product_map = {"taichung": TAICHUNG_PRODUCTS, "moa-trade": MOA_PRODUCTS}[source]
        for alias in aliases:
            product_map[alias] = item["name"]

# Explicit reviewed rejections near accepted aliases. Other unknown strings
# remain unmapped by default; this ledger records why tempting matches fail.
REJECTED_PRICE_PRODUCTS = {
    "moa-trade": {
        "休市": "Market status, not a food commodity.",
        "LA百合-橙": "Ornamental cut flower, not a cooking ingredient.",
        "玫瑰": "Unspecified cut-flower product, not food-grade rose petals.",
        "海芋-紅": "Ornamental calla lily, not taro corm.",
        "紅薑花": "Ornamental ginger flower, not ginger rhizome.",
        "檸檬綠文心蘭": "Ornamental orchid, not lemon fruit.",
        "敏豆-翼豆": "Winged bean is a distinct food identity from common green bean.",
        "薑-薑黃": "Turmeric is a distinct rhizome, not cooking ginger.",
        "南瓜-觀賞": "Ornamental pumpkin is not approved as a cooking pumpkin.",
        "甘薯葉": "Sweet-potato leaves are distinct from the edible root.",
        "蘿蔔-櫻桃": "Cherry radish is distinct from daikon.",
        "蘿蔔乾": "Dried radish is a different preparation from raw daikon.",
        "芋-芋莖": "Taro stem is a different edible part from the corm.",
        "蓮藕-蓮子": "Lotus seed is distinct from lotus root.",
        "毛豆-豆莢": "Pod mass cannot price shelled edamame without a reviewed yield.",
        "韭菜-韭菜花": "Garlic-chive flowers are a distinct edible part.",
        "韭菜-韭菜黃": "Blanched yellow chives are a distinct preparation.",
        "豌豆-豌豆苗": "Pea shoots cannot price shelled peas.",
        "芽菜類-豌豆芽": "Pea sprouts cannot price shelled peas.",
        "豌豆-甜豌豆": "Edible pea pods do not establish shelled pea mass.",
        "雜柑-黃金檸檬": "Meyer/golden lemon has a distinct culinary profile.",
    },
    "taichung": {
        "肉雞": "Whole chicken does not directly establish breast or thigh value.",
        "土雞": "Whole chicken does not directly establish breast or thigh value.",
        "虱目魚": "Whole milkfish does not directly establish generic fillet mass.",
        "金目鱸": "Whole barramundi does not directly establish generic fillet mass.",
    },
}
# Glutinous finished grain is its own identity; paddy and unspecified grain
# remain excluded. Dataset 17092 specifies retail kg and wholesale 100 kg.
RICE_PRODUCTS = {
    "pt_1japt_price": ("rice", "稉種白米零售價格", "retail", "1", "kg"),
    "pt_2japt_price": ("rice", "稉種白米躉售價格", "wholesale", "100", "kg"),
    "pt_1glutrt_price": ("glutinous rice", "圓糯白米零售價格", "retail", "1", "kg"),
    "pt_1glutlt_price": ("glutinous rice", "長糯白米零售價格", "retail", "1", "kg"),
    "pt_2glutrt_price": ("glutinous rice", "圓糯白米躉售價格", "wholesale", "100", "kg"),
    "pt_2glutlt_price": ("glutinous rice", "長糯白米躉售價格", "wholesale", "100", "kg"),
}
