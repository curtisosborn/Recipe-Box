#!/usr/bin/env python3
"""Fetch a recipe page and turn schema.org Recipe JSON-LD into Recipe Box JSON.

Writes recipes/<slug>.json and updates recipes/index.json unless --print is set.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from html import unescape
from pathlib import Path

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
UNI = {"½": 0.5, "⅓": 1 / 3, "⅔": 2 / 3, "¼": 0.25, "¾": 0.75, "⅛": 0.125, "⅜": 0.375, "⅝": 0.625, "⅞": 0.875}
UNIT_MAP = {
    "tablespoon": "tbsp", "tablespoons": "tbsp", "tbsp": "tbsp", "tbs": "tbsp", "t": "tbsp",
    "teaspoon": "tsp", "teaspoons": "tsp", "tsp": "tsp",
    "cup": "cup", "cups": "cup", "c": "cup",
    "pound": "lb", "pounds": "lb", "lb": "lb", "lbs": "lb",
    "ounce": "oz", "ounces": "oz", "oz": "oz",
    "gram": "g", "grams": "g", "g": "g",
    "kilogram": "kg", "kg": "kg",
    "milliliter": "ml", "milliliters": "ml", "ml": "ml",
    "liter": "l", "liters": "l", "l": "l",
    "clove": "clove", "cloves": "clove",
    "pinch": "pinch", "pinches": "pinch",
    "dash": "dash", "dashes": "dash",
    "package": "package", "packages": "package", "pkg": "package",
    "packet": "packet", "packets": "packet",
    "can": "can", "cans": "can",
    "slice": "slice", "slices": "slice",
    "stick": "stick", "sticks": "stick",
    "sprig": "sprig", "sprigs": "sprig",
}
# Approximate grams for one cup, longest keys first.
PER_CUP = [
    ("brown sugar", 215), ("powdered sugar", 120), ("confectioners", 120),
    ("granulated sugar", 200), ("white sugar", 200), ("sugar", 200),
    ("all-purpose flour", 125), ("all purpose flour", 125), ("flour", 125),
    ("butter", 227), ("shortening", 205), ("oil", 218), ("honey", 340),
    ("maple syrup", 315), ("milk", 245), ("cream", 240), ("yogurt", 245),
    ("water", 237), ("broth", 240), ("stock", 240), ("oat", 90),
    ("cocoa", 85), ("chocolate chip", 170), ("rice", 185), ("nuts", 120),
    ("shredded cheese", 113), ("cheese", 113),
]
PER_TSP = {"salt": 6, "baking soda": 6, "baking powder": 4, "yeast": 3, "vanilla": 4}


class ImportError(Exception):
    pass


def fetch(url: str) -> str:
    if not re.match(r"https?://", url or "") or re.search(r"\s", url):
        raise ImportError("That doesn't look like a recipe link.")
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
    except Exception as e:
        raise ImportError(f"Couldn't open that page ({e.__class__.__name__}).") from e
    return raw.decode(charset, "replace")


def load_jsonld(html: str) -> list:
    blocks = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html, flags=re.I | re.S,
    )
    found = []
    for block in blocks:
        text = unescape(block).strip()
        if not text:
            continue
        try:
            found.append(json.loads(text))
        except json.JSONDecodeError:
            continue
    return found


def is_type(node, name: str) -> bool:
    if not isinstance(node, dict):
        return False
    t = node.get("@type")
    if t == name:
        return True
    return isinstance(t, list) and name in t


def find_recipe(data) -> dict | None:
    if isinstance(data, list):
        for item in data:
            found = find_recipe(item)
            if found:
                return found
        return None
    if not isinstance(data, dict):
        return None
    if is_type(data, "Recipe"):
        return data
    graph = data.get("@graph")
    if isinstance(graph, list):
        for node in graph:
            found = find_recipe(node)
            if found:
                return found
    for value in data.values():
        if isinstance(value, (dict, list)):
            found = find_recipe(value)
            if found:
                return found
    return None


def clean_text(value) -> str:
    if value is None:
        return ""
    text = unescape(str(value))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def iso_minutes(value) -> int | None:
    if not isinstance(value, str):
        return None
    m = re.fullmatch(
        r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?",
        value.strip(),
    )
    if not m or not any(m.groups()):
        return None
    days, hours, mins, secs = m.groups()
    total = int(days or 0) * 24 * 60 + int(hours or 0) * 60 + int(mins or 0) + float(secs or 0) / 60
    return int(round(total)) if total else None


def human_minutes(mins: int | None) -> str:
    if not mins:
        return ""
    if mins % 60 == 0 and mins >= 60:
        hours = mins // 60
        return f"{hours} hr" if hours == 1 else f"{hours} hr"
    if mins > 60:
        return f"{mins // 60} hr {mins % 60} min"
    return f"{mins} min"


def parse_yield(value) -> int:
    if isinstance(value, list):
        for item in value:
            if re.search(r"serv", str(item), re.I):
                return parse_yield(item)
        return parse_yield(value[0]) if value else 4
    if isinstance(value, bool):
        return 4
    if isinstance(value, (int, float)):
        return max(1, int(value))
    m = re.search(r"(\d+)", str(value or ""))
    return max(1, int(m.group(1))) if m else 4


def image_url(value) -> str:
    if isinstance(value, str) and value.startswith("http"):
        return value
    if isinstance(value, list):
        for item in value:
            url = image_url(item)
            if url:
                return url
        return ""
    if isinstance(value, dict):
        return image_url(value.get("url") or value.get("contentUrl") or "")
    return ""


def collect_steps(value, steps: list[str], tips: list[str]) -> None:
    if value is None:
        return
    if isinstance(value, str):
        for line in re.split(r"\n+", value):
            line = clean_text(line)
            line = re.sub(r"^\d+[.)]\s*", "", line)
            if line:
                steps.append(line)
        return
    if isinstance(value, list):
        for item in value:
            collect_steps(item, steps, tips)
        return
    if not isinstance(value, dict):
        return
    if is_type(value, "HowToSection"):
        collect_steps(value.get("itemListElement") or value.get("steps"), steps, tips)
        return
    if is_type(value, "HowToTip"):
        tip = clean_text(value.get("text") or value.get("name"))
        if tip:
            tips.append(tip)
        return
    text = clean_text(value.get("text") or "")
    if not text and is_type(value, "HowToStep"):
        text = clean_text(value.get("name") or "")
    if text:
        steps.append(re.sub(r"^\d+[.)]\s*", "", text))
    elif value.get("itemListElement"):
        collect_steps(value.get("itemListElement"), steps, tips)


def parse_qty(text: str):
    m = re.match(r"^(\d+)\s+(\d+)\s*/\s*(\d+)", text)
    if m:
        return float(m.group(1)) + float(m.group(2)) / float(m.group(3)), m.end()
    m = re.match(r"^(\d*)\s*([½⅓⅔¼¾⅛⅜⅝⅞])", text)
    if m and (m.group(1) or m.group(2)):
        return (float(m.group(1) or 0) + UNI[m.group(2)]), m.end()
    m = re.match(r"^(\d+)\s*/\s*(\d+)", text)
    if m:
        return float(m.group(1)) / float(m.group(2)), m.end()
    m = re.match(r"^(\d+(?:\.\d+)?)", text)
    if m:
        return float(m.group(1)), m.end()
    return None, 0


def pull_explicit_grams(text: str):
    grams = None

    def take_g(m):
        nonlocal grams
        if grams is None:
            grams = float(m.group(1))
        return " "

    def take_oz(m):
        nonlocal grams
        if grams is None:
            grams = float(m.group(1)) * 28.3495
        return " "

    text = re.sub(r"\(\s*(\d+(?:\.\d+)?)\s*g\s*\)", take_g, text, flags=re.I)
    text = re.sub(r"\(\s*(?:about\s*)?(\d+(?:\.\d+)?)\s*(?:ounces|ounce|oz)\b[^)]*\)", take_oz, text, flags=re.I)
    text = re.sub(r"\(\s*\)", " ", text)
    return re.sub(r"\s+", " ", text).strip(" -,"), grams


def estimate_grams(qty, unit, item):
    if qty is None:
        return None
    name = item.lower()
    if unit == "g":
        return qty
    if unit == "kg":
        return qty * 1000
    if unit == "lb":
        return qty * 453.592
    if unit == "oz":
        return qty * 28.3495
    if unit == "ml":
        return qty
    if unit == "l":
        return qty * 1000
    if unit == "tsp":
        for key, grams in PER_TSP.items():
            if key in name:
                return qty * grams
        return None
    factor = {"cup": 1, "tbsp": 1 / 16, "tsp": 1 / 48}.get(unit)
    if factor is None:
        return None
    for key, grams in PER_CUP:
        if key in name:
            return qty * grams * factor
    if unit == "cup" and any(w in name for w in ("water", "juice", "broth", "stock", "milk")):
        return qty * 237
    return None


def round_grams(value):
    if value is None:
        return None
    if value < 10:
        rounded = round(value * 10) / 10
        return int(rounded) if float(rounded).is_integer() else rounded
    return int(round(value))


def parse_ingredient(line: str) -> dict | None:
    text = re.sub(r"\s+", " ", clean_text(line)).strip("•-– ")
    if not text:
        return None
    text, grams = pull_explicit_grams(text)
    qty, end = parse_qty(text)
    rest = text[end:].strip()
    unit = ""
    if qty is not None and rest:
        token = rest.split(" ", 1)[0]
        key = token.lower().rstrip(".")
        if key in UNIT_MAP and not (key in {"t", "c"} and token != token.lower() and len(token) == 1 and token.isalpha() and token != "T"):
            # Accept mapped units. Single-letter t/T/c only when they are the whole token.
            if len(key) > 1 or key in {"t", "c"}:
                unit = UNIT_MAP[key]
                rest = rest[len(token):].strip(" ,.")
    item = rest.strip(" ,.")
    if not item and qty is None:
        return None
    if grams is None:
        grams = estimate_grams(qty, unit, item)
    grams = round_grams(grams)
    if isinstance(qty, float):
        qty = round(qty, 3)
        if qty == int(qty):
            qty = int(qty)
    return {"grams": grams, "item": item or text, "qty": qty, "unit": unit}


PREFERRED = {
    "dinner", "breakfast", "brunch", "dessert", "cocktail", "snack", "appetizer", "side",
    "lunch", "pasta", "beef", "chicken", "pork", "fish", "shrimp", "vegetarian", "vegan",
    "soup", "salad", "bread", "cookies", "cookie", "cake", "pie", "chocolate", "banana",
    "apple", "rice", "potato", "cheese", "sandwich", "pizza", "stew", "chili", "taco",
    "holiday", "halloween", "egg",
}
ALIAS = {
    "main course": "dinner", "main dish": "dinner", "entree": "dinner", "entrée": "dinner",
    "supper": "dinner", "dinner": "dinner",
    "breakfast": "breakfast", "brunch": "breakfast",
    "dessert": "dessert", "desserts": "dessert",
    "cocktail": "cocktail", "cocktails": "cocktail", "drink": "cocktail", "drinks": "cocktail",
    "snack": "snack", "snacks": "snack", "appetizer": "appetizer", "appetizers": "appetizer",
    "side dish": "side", "side": "side", "cookies": "cookies", "cookie": "cookies",
}


def collect_tags(recipe: dict) -> list[str]:
    bits = []
    for key in ("recipeCategory", "keywords"):
        value = recipe.get(key)
        if isinstance(value, str):
            bits.extend(re.split(r"[,;/|]", value))
        elif isinstance(value, list):
            for item in value:
                bits.extend(re.split(r"[,;/|]", str(item)))
    tags = []

    def add(tag):
        if tag and tag not in tags and len(tags) < 8:
            tags.append(tag)

    for bit in bits:
        low = bit.strip().lower()
        if not low or re.search(r"\d", low):
            continue
        mapped = ALIAS.get(low)
        if mapped:
            add(mapped)
            continue
        for word in sorted(PREFERRED, key=len, reverse=True):
            if re.search(rf"\b{re.escape(word)}\b", low):
                add("cookies" if word == "cookie" else word)
                break
    return tags


def slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].strip("-")
    return slug or "recipe"


def unique_slug(title: str, root: Path) -> str:
    base = slugify(title)
    recipes = root / "recipes"
    taken = set()
    index_path = recipes / "index.json"
    if index_path.exists():
        try:
            data = json.loads(index_path.read_text(encoding="utf-8"))
            ids = data if isinstance(data, list) else data.get("recipes", [])
            taken.update(str(x) for x in ids)
        except json.JSONDecodeError:
            pass
    if recipes.exists():
        taken.update(p.stem for p in recipes.glob("*.json") if p.name != "index.json")
    slug = base
    n = 2
    while slug in taken:
        slug = f"{base}-{n}"
        n += 1
    return slug


def to_recipe(raw: dict, source_url: str) -> dict:
    title = clean_text(raw.get("name")) or "Imported recipe"
    steps, tips = [], []
    collect_steps(raw.get("recipeInstructions"), steps, tips)
    ingredients = []
    for line in raw.get("recipeIngredient") or []:
        parsed = parse_ingredient(line if isinstance(line, str) else clean_text(line))
        if parsed:
            ingredients.append(parsed)
    if not title or (not ingredients and not steps):
        raise ImportError("Couldn't read a recipe from that page.")
    prep = iso_minutes(raw.get("prepTime"))
    cook = iso_minutes(raw.get("cookTime"))
    total = iso_minutes(raw.get("totalTime"))
    if total is None and (prep or cook):
        total = (prep or 0) + (cook or 0)
    notes = []
    time_bits = []
    if prep:
        time_bits.append(f"Prep {human_minutes(prep)}")
    if cook:
        time_bits.append(f"Cook {human_minutes(cook)}")
    if time_bits:
        notes.append(". ".join(time_bits) + ".")
    for tip in tips[:2]:
        notes.append(tip[:160].rstrip())
    now = int(time.time() * 1000)
    recipe = {
        "created": now,
        "ingredients": ingredients,
        "notes": "\n".join(notes),
        "servings": parse_yield(raw.get("recipeYield")),
        "source": source_url,
        "steps": steps,
        "tags": collect_tags(raw),
        "title": title[:140],
        "updated": now,
    }
    image = image_url(raw.get("image"))
    if image:
        recipe["image"] = image
    if prep:
        recipe["prepMinutes"] = prep
    if cook:
        recipe["cookMinutes"] = cook
    if total:
        recipe["totalMinutes"] = total
    return recipe


def write_recipe(root: Path, slug: str, recipe: dict) -> None:
    recipes = root / "recipes"
    recipes.mkdir(parents=True, exist_ok=True)
    (recipes / f"{slug}.json").write_text(
        json.dumps(recipe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    index_path = recipes / "index.json"
    ids = []
    if index_path.exists():
        data = json.loads(index_path.read_text(encoding="utf-8"))
        ids = data if isinstance(data, list) else list(data.get("recipes") or [])
    if slug not in ids:
        ids.append(slug)
    ids = sorted(set(ids), key=str)
    index_path.write_text(json.dumps({"recipes": ids}, indent=2) + "\n", encoding="utf-8")


def parse_html(html: str, source_url: str) -> dict:
    recipe = None
    for block in load_jsonld(html):
        recipe = find_recipe(block)
        if recipe:
            break
    if not recipe:
        raise ImportError("Couldn't read a recipe from that page.")
    return to_recipe(recipe, source_url)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Import a schema.org Recipe into Recipe Box JSON.")
    parser.add_argument("url", nargs="?", help="Recipe page URL")
    parser.add_argument("--html", help="Parse a local HTML file instead of fetching")
    parser.add_argument("--print", action="store_true", dest="print_only", help="Print JSON, do not write files")
    parser.add_argument("--root", help="Repo root (defaults to the parent of scripts/)")
    args = parser.parse_args(argv)
    source = args.url or ""
    try:
        if args.html:
            html = Path(args.html).read_text(encoding="utf-8")
            if not source:
                source = "https://example.com/recipe"
        elif source:
            html = fetch(source)
        else:
            parser.error("Pass a URL or --html")
            return 2
        recipe = parse_html(html, source)
    except ImportError as e:
        print(str(e), file=sys.stderr)
        return 2
    root = Path(args.root) if args.root else Path(__file__).resolve().parents[1]
    if args.print_only:
        json.dump(recipe, sys.stdout, indent=2, ensure_ascii=False)
        print()
        print("imported", slugify(recipe["title"]))
        print("title", recipe["title"])
        return 0
    slug = unique_slug(recipe["title"], root)
    write_recipe(root, slug, recipe)
    meta = root / "import-meta.json"
    meta.write_text(json.dumps({"slug": slug, "title": recipe["title"]}, ensure_ascii=False), encoding="utf-8")
    print("imported", slug)
    print("title", recipe["title"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
