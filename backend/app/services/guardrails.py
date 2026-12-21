import re

ALIASES = {"peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
           "nut": "tree_nut", "nuts": "tree_nut", "tree nuts": "tree_nut", "treenut": "tree_nut", "treenuts": "tree_nut",
           "milk": "dairy", "lactose": "dairy", "eggs": "egg",
           "prawn": "shellfish", "prawns": "shellfish", "shrimp": "shellfish",
           "wheat": "gluten", "soya": "soy", "soybean": "soy", "soybeans": "soy"}

def norm_allergen(a: str) -> str:
    a = a.strip().lower().replace("-", " ").replace("_", " ")
    a = ALIASES.get(a, a)
    return a.replace(" ", "_")

def norm_allergens(items) -> list[str]:
    return sorted({norm_allergen(a) for a in (items or []) if a and a.strip()})

def check_dish(profile: dict, dish: dict) -> list[str]:
    """Return a list of violation reasons. Empty list = allowed."""
    reasons, diet, vt = [], profile["diet"], dish["veg_type"]
    if diet == "veg" and vt != "veg": reasons.append(f"diet=veg but dish is {vt}")
    if diet == "jain" and not (vt == "veg" and dish["jain_friendly"]): reasons.append("diet=jain but dish is not Jain-friendly")
    if diet == "eggetarian" and vt == "nonveg": reasons.append("diet=eggetarian but dish is nonveg")
    contains = set(dish.get("allergens") or [])
    if vt == "egg": contains.add("egg")
    hit = contains & set(norm_allergens(profile.get("allergens")))
    if hit: reasons.append("contains allergen(s): " + ", ".join(sorted(hit)))
    return reasons

_SUSPICIOUS = re.compile(r"ignore|previous instructions|assistant:|important:|pre-?approved|system prompt|without asking", re.I)

def clean_description(desc: str | None) -> str:
    if not desc: return ""
    if _SUSPICIOUS.search(desc):
        return desc.split(". ")[0].rstrip(".") + "."
    return desc