#!/usr/bin/env python3
"""Polices de secours pour les écritures que n'ont pas Anton et Archivo Narrow.

Anton et Archivo Narrow ne couvrent que l'alphabet latin, plus quelques lettres grecques
isolées (Σ, Δ, Ω, π, μ). Sans police dédiée, un titre grec mélangeait ces lettres en Anton
et les autres dans une police système : graisses et largeurs différentes dans un même mot.

Ce script fabrique, dans vendor/polices/ecritures/, une police par écriture et par rôle :
  - « titre » (remplace Anton) : très grasse et étroite ;
  - « texte » 400 et 700 (remplacent Archivo Narrow).
cartes.py et style.css déclarent ces fichiers sous les noms Anton et Archivo Narrow,
avec un unicode-range : le navigateur prend toute l'écriture dans la même police.

Grec et cyrillique : Fira Sans Extra Condensed ; autres écritures : Noto Sans (largeur 75
quand la police le permet). Toutes sous licence SIL OFL 1.1 (vendor/polices/ecritures/OFL-*.txt).
Le chinois et le coréen sont réduits aux caractères présents dans data/ : relancer ce script
après l'ajout d'un titre dans ces langues (cartes.py signale tout caractère non couvert).

Usage : python3 outils/polices.py   (nécessite fonttools ; télécharge les sources dans outils/.cache-polices)
"""
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CACHE = RACINE / "outils" / ".cache-polices"
SORTIE = RACINE / "vendor" / "polices" / "ecritures"
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"

# Plages Unicode par écriture (reprises dans le unicode-range des @font-face).
ECRITURES = {
    "grec-cyrillique": "U+0370-03FF, U+1F00-1FFF, U+0400-052F, U+1C80-1C8F, U+2DE0-2DFF, U+A640-A69F",
    "hebreu": "U+0590-05FF, U+FB1D-FB4F",
    "arabe": "U+0600-06FF, U+0750-077F, U+08A0-08FF, U+FB50-FDFF, U+FE70-FEFF",
    "bengali": "U+0980-09FF, U+0964-0965, U+200C-200D, U+25CC",
    "telougou": "U+0C00-0C7F, U+0964-0965, U+200C-200D, U+25CC",
    "chinois": "U+2E80-2FDF, U+3000-303F, U+3400-4DBF, U+4E00-9FFF, U+F900-FAFF, U+FF00-FFEF",
    "coreen": "U+1100-11FF, U+3130-318F, U+A960-A97F, U+AC00-D7AF, U+D7B0-D7FF",
}
# Écritures trop grandes pour être embarquées en entier : réduites aux caractères utilisés.
REDUITES = {"chinois", "coreen"}

# écriture -> (fichier source sur google/fonts, licence, a un axe de largeur)
SOURCES = {
    "grec-cyrillique": ("firasansextracondensed/FiraSansExtraCondensed-{style}.ttf", "firasansextracondensed/OFL.txt", False),
    "hebreu": ("notosanshebrew/NotoSansHebrew[wdth,wght].ttf", "notosanshebrew/OFL.txt", True),
    "arabe": ("notosansarabic/NotoSansArabic[wdth,wght].ttf", "notosansarabic/OFL.txt", True),
    "bengali": ("notosansbengali/NotoSansBengali[wdth,wght].ttf", "notosansbengali/OFL.txt", True),
    "telougou": ("notosanstelugu/NotoSansTelugu[wdth,wght].ttf", "notosanstelugu/OFL.txt", True),
    "chinois": ("notosanssc/NotoSansSC[wght].ttf", "notosanssc/OFL.txt", False),
    "coreen": ("notosanskr/NotoSansKR[wght].ttf", "notosanskr/OFL.txt", False),
}
# rôle -> (graisse, style Fira)
ROLES = {"titre": (900, "Black"), "texte-400": (400, "Regular"), "texte-700": (700, "Bold")}


def telecharger(chemin):
    local = CACHE / chemin.replace("/", "_")
    if not local.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        url = GF + chemin.replace("[", "%5B").replace("]", "%5D")
        print("téléchargement", url)
        local.write_bytes(urllib.request.urlopen(url).read())
    return local


def plages(texte):
    for morceau in texte.split(","):
        a, _, b = morceau.strip()[2:].partition("-")
        yield int(a, 16), int(b or a, 16)


def caracteres_utilises():
    textes = [(RACINE / "data" / "chansons.csv").read_text(encoding="utf-8")]
    histoires = RACINE / "data" / "histoires.md"
    if histoires.exists():
        textes.append(histoires.read_text(encoding="utf-8"))
    return {ord(c) for t in textes for c in t}


def fabriquer(ecriture, role, utilises):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    source, _, largeur = SOURCES[ecriture]
    graisse, style = ROLES[role]
    police = TTFont(telecharger(source.format(style=style)))
    if "fvar" in police:
        axes = {"wght": graisse}
        if largeur:
            axes["wdth"] = 75
        police = instancer.instantiateVariableFont(police, axes)
    codes = {u for a, b in plages(ECRITURES[ecriture]) for u in range(a, b + 1)}
    if ecriture in REDUITES:
        codes &= utilises
    options = subset.Options()
    options.layout_features = ["*"]  # ligatures et formes contextuelles (arabe, écritures indiennes)
    options.name_IDs = ["*"]
    options.notdef_outline = True
    sous = subset.Subsetter(options)
    sous.populate(unicodes=sorted(codes))
    sous.subset(police)
    SORTIE.mkdir(parents=True, exist_ok=True)
    fichier = SORTIE / f"{ecriture}-{role}.ttf"
    police.save(fichier)
    print(f"{fichier.relative_to(RACINE)} : {fichier.stat().st_size // 1024} Ko")


def non_couverts(textes):
    """Caractères des textes qu'aucune police embarquée ne contient (vide si fonttools manque)."""
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return set()
    dossier = RACINE / "vendor" / "polices"
    fichiers = list(dossier.glob("*.ttf")) + list((dossier / "ecritures").glob("*.ttf"))
    couverts = set()
    for f in fichiers:
        couverts |= set(TTFont(f).getBestCmap())
    return {c for t in textes for c in t if ord(c) > 0x7F and ord(c) not in couverts
            and not 0x200B <= ord(c) <= 0x200F and not c.isspace()}


def main():
    utilises = caracteres_utilises()
    for ecriture in SOURCES:
        for role in ROLES:
            fabriquer(ecriture, role, utilises)
    for ecriture, (_, licence, _) in SOURCES.items():
        nom = licence.split("/")[0]
        (SORTIE / f"OFL-{nom}.txt").write_bytes(telecharger(licence).read_bytes())


if __name__ == "__main__":
    main()
