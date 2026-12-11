"""Extract multisell offers exposed by named NPCs at the catalog's two pinned revisions."""
import argparse
import gzip
import json
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET


SOURCES = {
    "c4": ("512f97c0de2b15b285cd9eca88ddbb2473f865d5", "L2J_Mobius_C4_ScionsOfDestiny/dist/game/data"),
    "interlude": ("452cd109c3bce48416f74bba4daa8c3cf5dfc0a0", "aCis_datapack/data"),
}
NPC_PAGE = re.compile(r"^(\d{5})(?:[-_].*)?\.htm(?:l)?$", re.I)
OPEN_LIST = re.compile(rb'\baction=["\']bypass\s+(?:-h\s+)?npc_%objectid%_(?:exc_)?multisell\s+(\d+)(?:["\'\s])', re.I)
NEXT_PAGE = re.compile(rb'\baction=["\']bypass\s+(?:-h\s+)?npc_%objectid%_link\s+([\w./-]+\.htm)["\']', re.I)


def seven_signs_pages(data):
    code = data.parents[2] / "java/org/l2jmobius/gameserver/model/actor/Npc.java"
    source = code.read_text(encoding="utf-8")
    source = source[source.index("/* For use with Seven Signs implementation */"):]
    # Only top-level numeric switch arms in showChatWindow. Nested player
    # and faction switches refer to conditions, rather than to NPC IDs.
    groups = list(re.finditer(r"(?m)^(?:\t{3}case \d+:[^\n]*\n)+\t{3}\{", source))
    result = defaultdict(set)
    for idx, case in enumerate(groups):
        ids = set(map(int, re.findall(r"case (\d+):", case[0])))
        body = source[case.end():groups[idx + 1].start() if idx + 1 < len(groups) else len(source)]
        for name in re.findall(r'filename \+= "((?:dawn_priest|dusk_priest|mammblack|mammmerch)_[^"]+\.htm)"', body):
            result["seven_signs/" + name].update(ids)
    return result


def dialogs(data):
    html = data / "html"
    if shutil.which("rg"):
        result = subprocess.run(["rg", "-i", "-l", "--null", "--glob", "*.htm", "multisell|%objectid%_link", str(html)],
                                check=False, capture_output=True)
        if result.returncode not in (0, 1):
            raise ValueError(result.stderr.decode(errors="replace"))
        files = [Path(s.decode()) for s in result.stdout.split(b"\0") if s]
    else:
        files = list(html.rglob("*.htm"))
    owners = seven_signs_pages(data)
    actions = {}
    next_pages = {}
    for file in files:
        match = NPC_PAGE.fullmatch(file.name)
        if any(part.lower() in {"admin", "adminhelp", "custom", "mods"} for part in file.parts):
            continue
        page = file.relative_to(html).as_posix()
        if match:
            owners[page].add(int(match[1]))
        body = file.read_bytes()
        actions[page] = set(map(int, OPEN_LIST.findall(body)))
        next_pages[page] = {link.decode("ascii") for link in NEXT_PAGE.findall(body)}
    changed = True
    while changed:
        changed = False
        for page, children in next_pages.items():
            for child in children:
                if child in actions and not owners[page].issubset(owners[child]):
                    owners[child].update(owners[page])
                    changed = True
    links = defaultdict(lambda: defaultdict(set))
    for page, list_ids in actions.items():
        for list_id in list_ids:
            for npc in owners[page]:
                links[list_id][npc].add("html/" + page)
    return links


def extract(edition, checkout):
    revision, relative = SOURCES[edition]
    git = ["git", "-c", "safe.directory=" + checkout.as_posix(), "-C", str(checkout)]
    if subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != revision:
        raise ValueError(f"Wrong revision for {edition}")
    data = checkout / relative
    folder = data / ("multisell" if edition == "c4" else "xml/multisell")
    if not list(folder.glob("*.xml")):
        raise ValueError(f"Missing multisell checkout for {edition}")
    from_html = dialogs(data) if edition == "c4" else {}
    lists = {}
    for path in sorted(folder.glob("*.xml")):
        if not path.stem.isdecimal():
            continue
        list_id = int(path.stem)
        root = ET.parse(path).getroot()
        # In Interlude the list declares its allowed NPCs. In C4 an actual
        # numbered NPC dialog must invoke the list. A filename alone proves nothing.
        if edition == "interlude":
            vendors = {int(node.text) for node in root.findall("npcs/npc") if node.text}
        else:
            vendors = set(from_html.get(list_id, {}))
        if not vendors:
            continue
        offers = []
        for item in root.findall("item"):
            products = [[int(e.attrib["id"]), int(e.attrib["count"])] for e in item.findall("production")]
            ingredients = []
            tax_base = 0
            for entry in item.findall("ingredient"):
                currency, count = int(entry.attrib["id"]), int(entry.attrib["count"])
                if entry.get("isTaxIngredient", "").lower() == "true" and currency == 57:
                    if root.get("applyTaxes", "").lower() == "true":
                        tax_base += count
                else:
                    kept = (entry.get("maintainIngredient") or entry.get("mantainIngredient") or "").lower() == "true"
                    ingredients.append([currency, count, "keep"] if kept else [currency, count])
            if products:
                offers.append([products, ingredients, tax_base or None])
        lists[list_id] = {
            "npcs": sorted(vendors), "offers": offers,
            "file": path.relative_to(data).as_posix(),
            "dialogs": {npc: sorted(paths) for npc, paths in from_html.get(list_id, {}).items()},
        }
    return {"revision": revision, "lists": lists}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--c4", required=True, type=Path)
    parser.add_argument("--interlude", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("trocas-npcs.json.gz"))
    args = parser.parse_args()
    data = {edition: extract(edition, getattr(args, edition).resolve()) for edition in SOURCES}
    packed = json.dumps(data, separators=(",", ":"), sort_keys=True).encode()
    args.output.write_bytes(gzip.compress(packed, mtime=0))
    for edition, source in data.items():
        lists = source["lists"]
        print(edition, len(lists), "linked lists,", sum(len(s["offers"]) for s in lists.values()), "offers")
