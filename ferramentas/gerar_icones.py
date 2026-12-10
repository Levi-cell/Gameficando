"""Gera os atlas offline a partir das relações de ícones das crônicas C4 e C6.

Uso: python ferramentas/gerar_icones.py <checkout de cuteshaun/lineage2-api>
"""

import argparse
import json
import math
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from gerar_emblemas import adicionar_emblemas


ROOT = Path(__file__).resolve().parents[1]
TILE = 32
SIDE = 16
PER_SHEET = SIDE * SIDE


def read_table(archive, name):
    return json.loads(archive.read(name + ".json"))


def texture(value):
    if not value:
        return None
    stem = value.lower().removeprefix("icon.").removesuffix(".png")
    return stem + ".png"


def collect():
    with ZipFile(ROOT / "acervo/interlude-dados-complementares.zip") as archive:
        items = read_table(archive, "items")
        skills = read_table(archive, "skills")
    with ZipFile(ROOT / "acervo/tabelas-c4.zip") as archive:
        c4_items = read_table(archive, "item")
        c4_skills = read_table(archive, "skill")

    editions = {version: {"item": {}, "skill": {}} for version in ("c4", "interlude")}
    interlude = editions["interlude"]
    c4 = editions["c4"]
    supplemental = json.loads((Path(__file__).with_name("icones-interlude-complemento.json")).read_text(encoding="utf-8"))
    for row in items:
        item_id = str(row["id"])
        name = texture(row.get("iconFile") or supplemental.get(item_id))
        if name:
            interlude["item"][item_id] = name

    for row in c4_items:
        icon = next((values.get("val") for tag, values, *_ in row["children"]
                     if tag == "set" and values.get("name") == "icon"), None)
        if icon:
            c4["item"][str(row["id"])] = texture(icon)

    skill_names = {}
    for row in skills:
        skill_id = str(row["id"])
        if row.get("iconFile") and skill_id not in interlude["skill"]:
            interlude["skill"][skill_id] = texture(row["iconFile"])
            skill_names[skill_id] = row["name"].strip().casefold()
    for row in c4_skills:
        skill_id = row["id"]
        if skill_names.get(skill_id) == row["name"].strip().casefold():
            c4["skill"][skill_id] = interlude["skill"][skill_id]
    return editions


def render(source):
    editions = collect()
    textures = {file.name.lower(): file for file in (source / "public/icons").glob("*.png")}
    if not textures:
        raise ValueError("A pasta public/icons do checkout está vazia.")
    used = sorted({name for tables in editions.values() for rows in tables.values() for name in rows.values()})
    missing = set(used).difference(textures)
    if missing:
        raise ValueError("Texturas ausentes no checkout: " + ", ".join(sorted(missing)))
    index = {name: position for position, name in enumerate(used)}
    folder = ROOT / "assets/icones"
    folder.mkdir(parents=True, exist_ok=True)
    for start in range(0, len(used), PER_SHEET):
        sheet = Image.new("RGBA", (SIDE * TILE, SIDE * TILE))
        for offset, name in enumerate(used[start:start + PER_SHEET]):
            with Image.open(textures[name]) as image:
                tile = image.convert("RGBA")
                if tile.size != (TILE, TILE):
                    tile.thumbnail((TILE, TILE), Image.Resampling.LANCZOS)
                left = (offset % SIDE) * TILE + (TILE - tile.width) // 2
                top = (offset // SIDE) * TILE + (TILE - tile.height) // 2
                sheet.paste(tile, (left, top))
        sheet.save(folder / f"atlas-{start // PER_SHEET}.webp", lossless=True, method=4)

    tables = {}
    for version, kinds in editions.items():
        tables[version] = {}
        for kind, records in kinds.items():
            tables[version][kind] = {key: index[name] for key, name in records.items()}
            print(version, kind, len(records))
    with (ROOT / "data/icones.js").open("w", encoding="utf-8", newline="\n") as target:
        target.write("/* Gerado com ferramentas/gerar_icones.py. */\n(() => {\n  const records = ")
        json.dump(tables, target, separators=(",", ":"))
        target.write(f";\n  const side = {SIDE};\n")
        target.write("""
  const base = new URL("../assets/icones/", document.currentScript.src);
  function apply(element, version, kind, id) {
    const table = records[version]?.[kind];
    if (!element || !table || !Object.hasOwn(table, id)) return false;
    const slot = table[id];
    const sheet = Math.floor(slot / (side * side));
    const x = slot % side;
    const y = Math.floor(slot / side) % side;
    const style = element.style;
    style.backgroundImage = `url("${new URL(`atlas-${sheet}.webp`, base)}")`;
    style.backgroundSize = `${side * 100}% ${side * 100}%`;
    style.backgroundPosition = `${x * 100 / (side - 1)}% ${y * 100 / (side - 1)}%`;
    style.backgroundRepeat = "no-repeat";
    element.classList.add("icone-do-jogo");
    return true;
  }
  function has(version, kind, id) {
    return Object.hasOwn(records[version]?.[kind] || {}, id);
  }
  window.AdenIcons = Object.freeze({apply, has});
})();
""")
    adicionar_emblemas(source)
    print(len(used), "texturas em", math.ceil(len(used) / PER_SHEET), "atlas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="checkout que contém public/icons da revisão documentada")
    render(parser.parse_args().checkout)
