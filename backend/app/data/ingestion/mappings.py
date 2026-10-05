"""Reviewed exact aliases, not translation or fuzzy matching.

Identity aliases use the existing canonical vocabulary. Broader source products
(generic beef/chicken, mixed sauces, herbs, flour types) deliberately stay unmapped.
These mappings establish identity, not an allergy-safety certification.
"""

import json

from app.data.seed_catalog import FIXTURE_DIR

CANONICAL = {
    item["name"]: item
    for item in json.loads((FIXTURE_DIR / "ingredients.json").read_text(encoding="utf-8"))
}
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
    "prawns": "shrimp",
    "chilli": "chili",
    "chillies": "chili",
    "sesame seeds": "sesame seed",
    "kidney beans": "red kidney bean",
}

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
}
# Only japonica finished white rice is currently mapped. Indica, glutinous
# rice and paddy are reported separately, never folded into generic rice.
RICE_PRODUCTS = {
    "pt_1japt_price": ("rice", "稉種白米零售價格", "retail", "1", "kg"),
    "pt_2japt_price": ("rice", "稉種白米躉售價格", "wholesale", "100", "kg"),
}
