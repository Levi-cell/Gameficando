"""Gera os filtros estáticos da Biblioteca de Aden a partir das duas bases locais."""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
RACES = [
    ("humanos", "Humanos"), ("elfos", "Elfos"), ("elfos-negros", "Elfos negros"),
    ("orcs", "Orcs"), ("anoes", "Anões"),
]
RACE_KEYS = dict(zip(("Human", "Elf", "Dark Elf", "Orc", "Dwarf"), RACES))
RACE_KEYS.update(dict(zip(("Humano", "Elfo", "Elfo Negro", "Orc", "Anão"), RACES)))
NPC_LEVELS = [(n, n + 9) for n in range(1, 90, 10)]
QUEST_LEVELS = [(1, 20), (21, 40), (41, 75), (76, 85)]
SLOTS = {"head": "elmos", "gloves": "luvas", "feet": "botas", "back": "capas"}
TORSO = {"chest": "peitoral", "legs": "pernas", "fullarmor": "corpo-inteiro"}
ARMOR = {"heavy": "pesada", "light": "leve", "magic": "robe"}
WEAPONS = {
    "sword": "espadas", "bigsword": "espadas", "blunt": "contundentes",
    "bigblunt": "contundentes", "dagger": "adagas", "pole": "lancas",
    "fist": "punhos", "dualfist": "punhos", "dual": "espadas-duplas",
    "bow": "arcos", "rod": "varas-de-pesca", "fishingrod": "varas-de-pesca",
}
JEWELS = {"neck": "colares", "rear": "brincos", "lear": "brincos",
          "rfinger": "aneis", "lfinger": "aneis", "lbracelet": "braceletes-esquerdos",
          "rbracelet": "braceletes-direitos", "deco1": "talismas", "face": "acessorios",
          "hair": "acessorios", "dhair": "acessorios", "hairall": "acessorios"}
MISC = {
    "material": "materiais", "quest": "itens-de-quest", "shot": "shots", "arrow": "flechas",
    "bolt": "flechas", "dye": "tintas", "lure": "iscas", "elixir": "elixires",
    "potion": "consumiveis", "herb": "consumiveis",
}


def group(key, label, entries=()):
    return {"id": key, "name": label, "children": [{"id": k, "name": v} for k, v in entries]}


def level_key(low, high):
    return f"{low:02d}-{high:02d}"


def levels(ranges):
    return [(level_key(a, b), f"Níveis {a}–{b}") for a, b in ranges]


def menus():
    armor = [(f"{part}-{weight}", f"{label} · {title}") for part, label in
             (("peitoral", "Peitoral"), ("pernas", "Pernas"), ("corpo-inteiro", "Corpo inteiro"))
             for weight, title in (("pesada", "pesada"), ("leve", "leve"), ("robe", "robe"))]
    return {
        "item": [
            group("armas", "Armas", [
                ("espadas", "Espadas"), ("contundentes", "Armas contundentes"), ("adagas", "Adagas"),
                ("lancas", "Lanças e alabardas"), ("punhos", "Armas de punho"), ("espadas-duplas", "Espadas duplas"),
                ("arcos", "Arcos"), ("outras", "Outras armas"), ("varas-de-pesca", "Varas de pesca"),
                ("heroi", "Armas de herói")]),
            group("armaduras", "Armaduras", armor + [
                ("elmos", "Elmos"), ("luvas", "Luvas"), ("botas", "Botas"), ("escudos", "Escudos"),
                ("capas", "Capas"), ("outras", "Outras armaduras")]),
            group("joias", "Joias e acessórios", [
                ("colares", "Colares"), ("brincos", "Brincos"), ("aneis", "Anéis"), ("epicas", "Joias épicas"),
                ("acessorios", "Acessórios"), ("braceletes-esquerdos", "Braceletes esquerdos"),
                ("braceletes-direitos", "Braceletes direitos"), ("talismas", "Talismãs")]),
            group("receitas", "Receitas", [(str(i), f"Nível {i}") for i in range(1, 10)] +
                  [("sem-nivel", "Nível não informado")]),
            group("outros", "Outros itens", [
                ("materiais", "Materiais de fabricação"), ("encantamento", "Encantamento"), ("atributos", "Atributos"),
                ("runas-de-arma", "Runas de arma"), ("pedras-da-vida", "Pedras da vida"), ("buffs", "Pergaminhos de buff"),
                ("teleporte", "Pergaminhos de teleporte"), ("ressurreicao", "Pergaminhos de ressurreição"),
                ("transformacao", "Pergaminhos de transformação"), ("elixires", "Elixires"),
                ("consumiveis", "Outros consumíveis"), ("runas", "Runas"), ("flechas", "Flechas e virotes"),
                ("shots", "Shots"), ("tintas", "Tintas"), ("iscas", "Iscas"), ("itens-de-quest", "Itens de quest"),
                ("diversos", "Outros")]),
            group("conjuntos", "Conjuntos de armadura", [("sem-grau", "Sem grau")] +
                  [(g.lower(), f"Grau {g}") for g in "DCBAS"]),
        ],
        "npc": [group("nivel", "Por nível", levels(NPC_LEVELS)), group("raid", "Raid Bosses"),
                group("epicos", "Chefes épicos"), group("spawns", "Locais de aparição dos chefes")],
        "skill": [group("racas", "Por raça", RACES), group("cla", "Habilidades de clã")],
        "quest": [group("nivel", "Por nível", levels(QUEST_LEVELS)),
                  group("tipo", "Por tipo", [("repetivel", "Repetíveis"), ("unica", "Uma vez"), ("diaria", "Diárias"),
                                           ("grupo", "Em grupo"), ("solo", "Solo")]),
                  group("mudanca-de-classe", "Mudança de classe", [("1", "Primeira mudança"), ("2", "Segunda mudança"),
                                                                  ("3", "Terceira mudança")])],
        "class": [group("racas", "Por raça", RACES)],
    }


def c4_items(raw):
    for item in raw:
        attrs = {v["name"]: v.get("val") for k, v in item.get("children", []) if k == "set"}
        yield {
            "id": int(item["id"]), "type": item["type"].lower(), "name": item["name"],
            "grade": attrs.get("crystal_type", "none"), "bodypart": attrs.get("bodypart"),
            "weaponType": attrs.get("weapon_type"), "armorType": attrs.get("armor_type"),
            "etcItemType": attrs.get("item_type"), "sDef": attrs.get("shield_def"),
            "iconName": (attrs.get("icon") or "").removeprefix("icon."),
        }


def misc(item, subtype):
    name = item["name"].lower()
    handler = (item.get("handler") or "").lower()
    if subtype in {"quest", "recipe"}:
        return MISC.get(subtype, "diversos")
    if re.search(r"\blife stone\b", name):
        return "pedras-da-vida"
    if re.fullmatch(r"etc_(?:fire|water|wind)_rune_i\d+", item.get("iconName") or ""):
        return "runas"
    if "enchant" in subtype or handler == "enchantscrolls" or re.search(r"scroll.*enchant (weapon|armor)", name):
        return "encantamento"
    if handler == "scrollofresurrection" or ("resurrect" in name and ("scroll" in name or "effect" in name)):
        return "ressurreicao"
    if ("scroll" in name and ("escape" in name or "teleport" in name)) or "blessed escape effect" in name:
        return "teleporte"
    if subtype == "scroll" and re.search(r"scroll of (guidance|death whisper|focus|(?:greater )?acumen|haste|agility|(?:mystic )?empower|might|wind ?walk|shield|mana regeneration)", name):
        return "buffs"
    if "shot" in handler or (re.search(r"\b(soulshot|spiritshot|fish(?:ing)? shot|beast shot)s?\b", name)
                              and not any(word in name for word in ("recipe", "pack", "capsule", "chest"))):
        return "shots"
    if subtype in MISC:
        return MISC[subtype]
    if re.match(r"elixir (of|:)", name):
        return "elixires"
    if subtype == "scroll" and ("scroll" in name or "effect" in name):
        return "consumiveis"
    return "diversos"


def item_paths(item, recipes):
    uid = int(item["id"])
    slot = re.split("[,;]", item.get("bodypart") or "")[0].lower()
    weapon = (item.get("weaponType") or "").lower()
    armor = (item.get("armorType") or "").lower()
    subtype = (item.get("etcItemType") or "").lower()
    if uid in recipes:
        return ["receitas/" + str(recipes[uid])]
    if subtype == "recipe":
        return ["receitas/sem-nivel"]
    if item["type"] == "etcitem":
        return ["outros/" + misc(item, subtype)]
    if item["type"] == "armor" and re.fullmatch(r"armor_back\d+", item.get("iconName") or "", re.IGNORECASE):
        return ["armaduras/capas"]
    if slot == "lhand" and (item["type"] == "armor" or weapon in ("none", "")):
        return ["armaduras/escudos"]
    if slot in JEWELS:
        paths = ["joias/" + JEWELS[slot]]
        if 6656 <= uid <= 6662 or uid == 8191:
            paths.append("joias/epicas")
        return paths
    if item["type"] == "weapon":
        paths = ["armas/" + WEAPONS.get(weapon, "outras")]
        if 6611 <= uid <= 6621 and item["name"].startswith("Infinity "):
            paths.append("armas/heroi")
        return paths
    if slot in TORSO and armor in ARMOR:
        return ["armaduras/" + TORSO[slot] + "-" + ARMOR[armor]]
    return ["armaduras/" + SLOTS.get(slot, "outras")]


def set_links(edition, sets, records, grades):
    """Um resultado por conjunto aponta ao peitoral. Todas as peças apontam de volta."""
    by_piece = defaultdict(list)
    for raw in sets:
        main = str(raw["pieces"]["chest"])
        if main not in records["item"]:
            continue
        pieces = []
        skills = []
        def append_link(target, kind, uid, role):
            uid = str(uid).split("-")[0]
            if uid in records[kind]:
                target.append({"id": uid, "name": records[kind][uid]["name"], "role": role})
        for slot, iid in raw["pieces"].items():
            append_link(pieces, "item", iid, slot)
        shield = raw.get("shield", {})
        if shield:
            append_link(pieces, "item", shield["itemId"], "shield")
            append_link(skills, "skill", shield.get("bonusSkill"), "shield")
        append_link(skills, "skill", raw.get("bonusSkill"), "base")
        append_link(skills, "skill", raw.get("enchant6BonusSkill"), "enchant6")
        info = {"name": raw["name"], "pieces": pieces, "skills": skills, "chest": main}
        for piece in pieces:
            by_piece[piece["id"]].append(info)
        grade = grades[main]
        if grade in ("none", "d", "c", "b", "a", "s"):
            path = "conjuntos/" + ("sem-grau" if grade == "none" else grade)
            if path not in edition["item"][main]:
                edition["item"][main].append(path)
    edition["sets"] = by_piece


def add_level(tags, level, levels_list):
    if level:
        for low, high in levels_list:
            if low <= int(level) <= high:
                tags.append("nivel/" + level_key(low, high))
                return


def build(root):
    supplements = json.loads((root / "ferramentas" / "taxonomia-fontes.json").read_text(encoding="utf8"))
    menu = menus()
    allowed = {kind: {entry["id"] + "/" + child["id"] for entry in groups for child in entry["children"]}
               | {entry["id"] for entry in groups if not entry["children"]} for kind, groups in menu.items()}
    editions = {}
    for edition_id in ("c4", "interlude"):
        c4 = edition_id == "c4"
        with ZipFile(root / "ferramentas" / "bases-c4-interlude.zip") as base:
            records = {k: {} for k in menu}
            for r in json.loads(base.read(edition_id + ".json"))["records"]:
                records[r["kind"]][r["id"]] = r
        archive = "tabelas-c4.zip" if c4 else "interlude-dados-complementares.zip"
        with ZipFile(root / "acervo" / archive) as z:
            def read(table): return json.loads(z.read(table + ".json"))
            if c4:
                items = list(c4_items(read("item")))
                recipes = {int(v["id"]): int(v["level"]) for r in read("receitas") for k, v in r["children"] if k == "recipe"}
                sets = supplements["c4"]["sets"]
            else:
                items = read("items")
                recipes = {r["recipeItemId"]: r["level"] for r in read("recipes")}
                sets = read("armor-sets")
        edition = {k: {} for k in menu}
        grades = {}
        for i in items:
            uid = str(i["id"])
            edition["item"][uid] = item_paths(i, recipes)
            grades[uid] = (i.get("grade") or "none").lower()
        edition["grades"] = {uid: grades[uid] for uid, tags in edition["item"].items()
                            if any(t.startswith(("armas/", "armaduras/", "joias/")) for t in tags)}
        unexpected_grades = set(edition["grades"].values()) - {"none", "d", "c", "b", "a", "s"}
        if unexpected_grades:
            raise ValueError((edition_id, "graus de equipamento", unexpected_grades))
        set_links(edition, sets, records, grades)
        for uid, r in records["npc"].items():
            paths = []
            add_level(paths, r.get("level"), NPC_LEVELS)
            npc_type = r["facts"].get("Tipo", "").lower().replace(" ", "")
            if npc_type in ("raidboss", "grandboss", "grandechefe"):
                paths.append("raid" if npc_type == "raidboss" else "epicos")
                if r.get("coords"):
                    paths.append("spawns")
            if paths: edition["npc"][uid] = paths
        for uid, r in records["class"].items():
            race = RACE_KEYS[r["facts"]["Raça"]][0]
            edition["class"][uid] = ["racas/" + race]
        for uid, r in records["skill"].items():
            paths = sorted({p for link in r.get("links", []) if link["kind"] == "class"
                            for p in edition["class"].get(link["id"], [])})
            if uid in supplements[edition_id]["clanSkills"]:
                paths.append("cla")
            if paths: edition["skill"][uid] = paths
        edition["questFacts"] = {uid: values for uid, values in supplements[edition_id]["quests"].items()
                                if uid in records["quest"]}
        for uid, r in records["quest"].items():
            paths = []
            facts = r.get("facts", {})
            qdata = edition["questFacts"].get(uid, {})
            add_level(paths, qdata.get("level") or r.get("level"), QUEST_LEVELS)
            repeat = qdata.get("repeatable", facts.get("Repetível"))
            if repeat is not None:
                paths.append("tipo/repetivel" if repeat in (True, "Sim") else "tipo/unica")
            if qdata.get("party") is not None:
                paths.append("tipo/grupo" if qdata["party"] else "tipo/solo")
            if 401 <= int(uid) <= 418:
                paths.append("mudanca-de-classe/1")
            elif 211 <= int(uid) <= 233:
                paths.append("mudanca-de-classe/2")
            elif r["name"].lower().startswith("saga of "):
                paths.append("mudanca-de-classe/3")
            if paths: edition["quest"][uid] = paths
        for kind in menu:
            invalid = {p for tags in edition[kind].values() for p in tags} - allowed[kind]
            if invalid: raise ValueError((edition_id, kind, invalid))
        if set(edition["item"]) != set(records["item"]):
            raise ValueError("Divergência entre itens indexados e catálogo " + edition_id)
        editions[edition_id] = edition
    return {"menus": menu, "editions": editions, "sources": supplements["sources"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raiz", type=Path, default=ROOT)
    args = parser.parse_args()
    data = build(args.raiz)
    compact = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    (args.raiz / "data" / "taxonomia.js").write_text("window.ADEN_TAXONOMY=" + compact + ";\n", encoding="utf8")
