"""Constrói o atlas de raças e habilidades por nível a partir das tabelas de cada crônica."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
RACAS = {
    1: "morto-vivo", 2: "criatura mágica", 3: "fera", 4: "animal",
    5: "planta", 6: "humanoide", 7: "espírito", 8: "anjo", 9: "demônio",
    10: "dragão", 11: "gigante", 12: "inseto", 13: "fada", 14: "humano",
    15: "elfo", 16: "elfo sombrio", 17: "orc", 18: "anão", 19: "outras criaturas",
    20: "ser inanimado", 21: "arma de cerco", 22: "exército defensor",
    23: "mercenário", 24: "criatura desconhecida"
}
# Apenas os seis NPCs cujo registro aCis não traz 4416. Fontes em ORIGEM-DOS-ICONES.md.
RACAS_COMPLEMENTARES_C6 = {"21277": 4, "21281": 4, "21285": 4, "21289": 4, "21293": 4, "31624": 14}
CHEFE, GUARDA_DE_CERCO = 101, 102
ROLES = {
    CHEFE: ("Chefe de raid", "skillraid.png"),
    GUARDA_DE_CERCO: ("Guarda de cerco", "skill4416_castleguard.png")
}


def tabela(archive, name):
    return json.loads(archive.read(name + ".json"))


def emblema_npc(skills, npc_type):
    racas = {level for skill, level in skills if skill == 4416 and level in RACAS}
    if len(racas) > 1:
        # Nível 24 significa raça desconhecida. Ele não contradiz uma raça específica.
        racas.discard(24)
    if not racas:
        # Passivas raciais individuais de C4 (ex. 4299 de Antharas).
        racas.update(skill - 4289 for skill, _ in skills if 4290 <= skill <= 4302)
    if len(racas) == 1:
        return racas.pop()
    if npc_type in {"RaidBoss", "GrandBoss"}:
        return CHEFE
    if npc_type == "SiegeGuard":
        return GUARDA_DE_CERCO
    return None


def npc_por_edicao():
    editions = {"c4": {}, "interlude": {}}
    with ZipFile(ROOT / "acervo/tabelas-c4.zip") as archive:
        skills = defaultdict(list)
        for npc, skill, level in tabela(archive, "habilidades-por-npc")["linhas"]:
            skills[npc].append((int(skill), int(level)))
        for record in tabela(archive, "npc"):
            npc = record["id"]
            badge = emblema_npc(skills[npc], record.get("type"))
            if badge is not None:
                editions["c4"][npc] = badge
    with ZipFile(ROOT / "acervo/interlude-dados-complementares.zip") as archive:
        for record in tabela(archive, "npcs"):
            skills = [(s["id"], s["level"]) for s in record.get("skills", [])]
            badge = emblema_npc(skills, record.get("npcType"))
            for npc in record["mergedIds"]:
                key = str(npc)
                result = badge if badge is not None else RACAS_COMPLEMENTARES_C6.get(key)
                if result is not None:
                    editions["interlude"][key] = result
    return editions


def gerar_folha(source, images):
    tile = 32
    side = 8
    assert len(images) <= side * side, "Divida o atlas de emblemas em mais folhas."
    sheet = Image.new("RGBA", (side * tile, side * tile))
    for i, name in enumerate(images):
        with Image.open(source / "public/icons" / name) as image:
            if image.size != (tile, tile):
                raise ValueError(f"Dimensões inesperadas para {name}: {image.size}")
            sheet.paste(image.convert("RGBA"), ((i % side) * tile, (i // side) * tile))
    from io import BytesIO
    out = BytesIO()
    sheet.save(out, format="WEBP", lossless=True, method=4)
    content = out.getvalue()
    filename = f"emblemas-{sha256(content).hexdigest()[:12]}.webp"
    (ROOT / "assets/icones" / filename).write_bytes(content)
    return filename, side


def adicionar_emblemas(source):
    raw = json.loads(Path(__file__).with_name("icones-habilidades-niveis.json").read_text(encoding="utf-8"))
    used = set(image for _, image in ROLES.values())
    for values in raw.values():
        used.update(row["file"] for row in values["levels"].values() if row["file"])
    names = sorted(used)
    positions = {name: i for i, name in enumerate(names)}
    filename, side = gerar_folha(source, names)
    races = raw["4416"]["levels"]
    badges = {i: ["raca", "Raça: " + name, races[str(i)]["name"], positions[races[str(i)]["file"]]] for i, name in RACAS.items()}
    for i, (name, file) in ROLES.items():
        badges[i] = ["papel", "Função: " + name, name, positions[file]]
    variants = {skill: {level: [data["name"], positions.get(data["file"])] for level, data in row["levels"].items()} for skill, row in raw.items()}
    editions = npc_por_edicao()
    bundle = {"file": filename, "side": side, "badges": badges, "npcs": editions, "variants": variants}
    with (ROOT / "data/icones.js").open("a", encoding="utf-8", newline="\n") as out:
        out.write("\n/* Emblemas raciais por edição e habilidades por nível. */\n(() => {\n  const data = ")
        json.dump(bundle, out, ensure_ascii=False, separators=(",", ":"))
        out.write(";\n")
        out.write(Path(__file__).with_name("icones-emblemas-runtime.js").read_text(encoding="utf-8"))
    print(filename, len(names), "texturas;", {k:len(v) for k,v in editions.items()}, "NPCs")
