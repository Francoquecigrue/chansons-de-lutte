#!/usr/bin/env python3
"""Génère les QR codes, les données du site et le PDF imprimable des cartes.

Entrée : data/chansons.csv
Sorties :
  qr/<id>.svg            QR codes vectoriels (utilisés par le site et le PDF)
  sortie/png/<id>.png    QR codes PNG 300 dpi
  cartes.json            données du site
  sortie/cartes.html     une carte par page (aperçu), imposée ensuite sur SRA3
  sortie/cartes.pdf      PDF recto verso, rendu par Chrome ou Chromium

Gabarit d'impression et de découpe (repris du modèle de production) :
  planche SRA3 320 x 450 mm, 3 colonnes x 4 rangées, un seul exemplaire par carte ;
  carte 94 x 94 mm avec 2 mm de fond perdu = 90 x 90 mm après découpe ;
  zone utile 84 x 84 mm (3 mm de marge de sécurité intérieure par rapport à la coupe) ;
  coin haut gauche des cartes (fond perdu compris) : x = 13, 113, 213 mm ;
  y = 23, 128, 233, 338 mm. Pages impaires = rectos, pages paires = versos.

Contenu des QR codes :
  par défaut https://open.spotify.com/track/<id> : stable, indépendant de
  l'adresse du site. La page jouer.html sait lire ces QR codes et lancer le
  titre sans l'afficher. Scanné avec l'appareil photo, il ouvre Spotify, qui
  affiche le titre.
  --base-url URL : encode URL/jouer.html#<id> à la place.

Usage : python3 outils/cartes.py [--base-url URL] [--sans-pdf] [--chrome CHEMIN]
"""
import argparse
import base64
import csv
import html
import json
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

import qrcode
import qrcode.image.svg

RACINE = Path(__file__).resolve().parent.parent
CSV = RACINE / "data" / "chansons.csv"
HISTOIRES = RACINE / "data" / "histoires.md"
DOSSIER_QR = RACINE / "qr"
DOSSIER_SORTIE = RACINE / "sortie"
# Textes fixes des cartes, par langue. Pour une autre langue : ajouter une entrée ici,
# puis des colonnes <champ>_<langue> dans chansons.csv (ex. contexte_en) ; à défaut, le français est repris.
# Le nom du jeu, « Charivari », reste en français dans toutes les langues.
TEXTES = {
    "fr": {"marque": "Charivari", "tardive": "Interprétation tardive", "num": "n°",
           "album": "date d'album, à vérifier", "ecrite": "Écrite en {a}", "interpretee": "Interprétée en {v}",
           "interpretee_tard": "Interprétée plus tard", "lieu": "Lieu", "langue": "Langue",
           "premiere": "Première partie", "guillemets": ("« ", " »"), "incertaine": " ?"},
    "en": {"marque": "Charivari", "tardive": "Later recording", "num": "No.",
           "album": "album date, to be checked", "ecrite": "Written in {a}", "interpretee": "Performed in {v}",
           "interpretee_tard": "Performed later", "lieu": "Place", "langue": "Language",
           "premiere": "First game", "guillemets": ("“", "”"), "incertaine": "?"},
}
CHAMPS_TRADUITS = ("titre_carte", "titre_traduit", "auteurs", "lieu", "pays", "langue", "cause", "contexte")
# Champs sans repli sur le français : une case vide veut dire « rien à afficher »
# (ex. pas de traduction anglaise du titre d'une chanson en anglais).
SANS_REPLI = ("titre_traduit",)
LANGUE = "fr"
T = TEXTES[LANGUE]
DOSSIER_DRAPEAUX = RACINE / "vendor" / "drapeaux"
# Nom de pays ou de région -> fichier vendor/drapeaux/<code>.svg (flag-icons, licence MIT).
DRAPEAUX = json.loads((RACINE / "outils" / "drapeaux.json").read_text(encoding="utf-8"))
# Cause -> pictogramme vendor/icones/<nom>.svg (Lucide, licence ISC ; anarchie.svg dessiné pour le projet).
DOSSIER_ICONES = RACINE / "vendor" / "icones"
# Direction graphique « affiche » : polices libres (SIL OFL) et CSS ajouté après le CSS de base.
DOSSIER_POLICES = RACINE / "vendor" / "polices"
POLICES = [("Anton", 400, "Anton-Regular.ttf"), ("Archivo Narrow", 400, "ArchivoNarrow-Regular.ttf"),
           ("Archivo Narrow", 700, "ArchivoNarrow-Bold.ttf")]
# Anton et Archivo Narrow contiennent quelques lettres grecques isolées (Σ, Δ, Ω, π, μ) :
# on leur retire le grec pour qu'un titre grec soit entièrement composé dans la police grecque.
PLAGE_LATIN = "U+0000-036F, U+0400-10FFFF"
# Autres écritures : polices fabriquées par outils/polices.py, déclarées sous les mêmes noms
# de famille (Anton pour le rôle « titre », Archivo Narrow pour le texte) avec un unicode-range.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from polices import ECRITURES, non_couverts  # noqa: E402
ROLES_POLICES = [("Anton", 400, "titre"), ("Archivo Narrow", 400, "texte-400"), ("Archivo Narrow", 700, "texte-700")]
STYLE_CARTES = RACINE / "outils" / "style-cartes.css"
ICONES_CAUSES = json.loads((RACINE / "outils" / "causes.json").read_text(encoding="utf-8"))

PAGE_L, PAGE_H = 320, 450  # SRA3, mm
POS_X = [13, 113, 213]  # coin haut gauche, fond perdu compris
POS_Y = [23, 128, 233, 338]
COLS, RANGS = len(POS_X), len(POS_Y)
FOND_PERDU = 2
CARTE = 90 + 2 * FOND_PERDU  # 94 mm avant découpe
SECURITE = 3  # marge intérieure depuis la coupe : zone utile 84 x 84 mm
QR_MM = 54
ECART_TARDIF = 20  # ans entre écriture et enregistrement au-delà desquels on prévient le joueur
# Sablier : symbole « interprétation tardive », au recto et pendant l'écoute.
SABLIER = ('<svg class="sablier" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
           'stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h12M6 21h12M7 3c0 5 5 6 5 9s-5 4-5 9'
           'M17 3c0 5-5 6-5 9s5 4 5 9"/></svg>')
# Étoile : carte de la sélection « première partie » (colonne premiere_partie), au recto et au verso.
ETOILE = ('<svg class="etoile" viewBox="0 0 24 24" fill="currentColor"><path d="M12 1.5l3.1 6.9 7.4.7-5.6 5 1.6 7.4'
          'L12 17.7l-6.5 3.8 1.6-7.4-5.6-5 7.4-.7z"/></svg>')
# Chrome arrondit la mise en page au pixel CSS (0,26 mm) : on rend les cartes
# à l'échelle RENDU puis l'imposition les ramène exactement à 94 mm.
RENDU = 4
DPI = 300


def lire_histoires():
    """Lit data/histoires.md : une section « ## <id> · Titre — Artiste » par chanson.

    Lignes reconnues : « statut: brouillon|vérifié », « sources: … » et « note: … »
    (remarque interne, non publiée).
    Le reste forme les paragraphes (séparés par une ligne vide).
    """
    # Hors français : data/histoires-<langue>.md ; tant qu'il n'existe pas, le site n'affiche pas d'histoire.
    chemin = HISTOIRES if LANGUE == "fr" else HISTOIRES.with_name(f"histoires-{LANGUE}.md")
    if not chemin.exists():
        return {}
    histoires, courant = {}, None
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        if ligne.startswith("## "):
            courant = {"lignes": [], "statut": "brouillon", "sources": []}
            histoires[ligne[3:].split()[0]] = courant
        elif courant is None or ligne.startswith("<!--"):
            continue
        elif ligne.startswith("note:"):
            courant.setdefault("notes", []).append(ligne.split(":", 1)[1].strip())
        elif ligne.startswith("statut:"):
            courant["statut"] = ligne.split(":", 1)[1].strip()
        elif ligne.startswith("sources:"):
            courant["sources"] = [x.strip() for x in ligne.split(":", 1)[1].split(" ; ") if x.strip()]
        else:
            courant["lignes"].append(ligne)
    for h in histoires.values():
        paras = "\n".join(h.pop("lignes")).strip().split("\n\n")
        h.pop("notes", None)
        h["paragraphes"] = [" ".join(p.split()) for p in paras if p.strip()]
    return histoires


def lire_chansons():
    with CSV.open(encoding="utf-8", newline="") as f:
        lignes = list(csv.DictReader(f))
    lignes.sort(key=lambda r: int(r["ligne_source"]))
    if LANGUE != "fr":
        # Sans les colonnes traduites, les cartes sortiraient avec les libellés traduits mais les textes en français.
        traduits = sum(1 for r in lignes if (r.get(f"contexte_{LANGUE}") or "").strip())
        if not traduits:
            sys.exit(f"{CSV.name} n'a pas de colonne contexte_{LANGUE} remplie : textes non traduits. "
                     "Mettre le dépôt à jour (git pull) ; si le CSV a été enregistré avec Excel, "
                     "les colonnes ajoutées ont pu être perdues.")
        print(f"{traduits}/{len(lignes)} contextes traduits ({LANGUE}) ; les autres restent en français.")
    histoires = lire_histoires()
    inconnues = set(histoires) - {r["id"] for r in lignes}
    if inconnues:
        sys.exit(f"histoires.md : identifiants absents de chansons.csv : {', '.join(sorted(inconnues))}")
    cartes = []
    for num, r in enumerate(lignes, 1):
        fr = dict(r)
        if LANGUE != "fr":
            for k in CHAMPS_TRADUITS:
                if (r.get(f"{k}_{LANGUE}") or "").strip() or (k in SANS_REPLI and f"{k}_{LANGUE}" in r):
                    r[k] = r[f"{k}_{LANGUE}"]
        compo = r["annee_composition"].strip()
        enreg = r.get("annee_enregistrement", "").strip()
        force = r.get("version_tardive", "").strip().lower()
        if force in ("oui", "non"):
            tardive = force == "oui"
        else:
            tardive = bool(compo and enreg) and int(enreg) - int(compo) >= ECART_TARDIF
        cartes.append({
            "num": num,
            "id": r["id"],
            "titre": r["titre_carte"],
            "titre_traduit": "" if r.get("titre_traduit", "").strip().lower() == r["titre_carte"].strip().lower()
                             else r.get("titre_traduit", "").strip(),
            "titre_translit": r.get("titre_translit", "").strip(),
            "artistes": r["artistes"],
            "auteurs": r.get("auteurs", "").strip(),
            "annee": compo or r["annee_album"],
            "annee_source": "composition" if compo else "album",
            "annee_incertaine": r.get("annee_incertaine", "").strip().lower() == "oui",
            "annee_album": r["annee_album"],
            "annee_version": enreg,
            "version_tardive": tardive,
            "premiere_partie": r.get("premiere_partie", "").strip().lower() == "oui",
            "lieu": r.get("lieu", "").strip(),
            "pays": r["pays"],
            "drapeau_lieu": DRAPEAUX.get(fr.get("lieu", "").strip(), ""),
            "drapeau_pays": DRAPEAUX.get(fr["pays"], ""),
            "langue": r["langue"],
            "causes": [c for c in r["cause"].split("|") if c],
            "icones": [ICONES_CAUSES.get(c, "") for c in fr["cause"].split("|") if c],
            "contexte": r["contexte"],
            "explicite": r["explicite"] == "oui",
            "histoire": histoires.get(r["id"], {}).get("paragraphes", []),
            "histoire_statut": histoires.get(r["id"], {}).get("statut", ""),
            "sources": histoires.get(r["id"], {}).get("sources", []),
        })
    return cartes


def contenu_qr(carte, base_url):
    if base_url:
        return f"{base_url.rstrip('/')}/jouer.html#{carte['id']}"
    return f"https://open.spotify.com/track/{carte['id']}"


def faire_qr(donnees):
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, border=4)
    qr.add_data(donnees)
    qr.make(fit=True)
    return qr


def ecrire_qr(cartes, base_url):
    DOSSIER_QR.mkdir(exist_ok=True)
    png_dir = DOSSIER_SORTIE / "png"
    png_dir.mkdir(parents=True, exist_ok=True)
    svgs = {}
    for c in cartes:
        donnees = contenu_qr(c, base_url)
        qr = faire_qr(donnees)
        modules = qr.modules_count + 2 * qr.border
        # SVG : un seul chemin, dimensions en mm.
        img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
        chemin_svg = DOSSIER_QR / f"{c['id']}.svg"
        img.save(str(chemin_svg))
        svgs[c["id"]] = chemin_svg.read_text(encoding="utf-8")
        # PNG : taille d'un module choisie pour approcher QR_MM à 300 dpi.
        box = max(1, round(QR_MM / 25.4 * DPI / modules))
        qr.box_size = box
        png = qr.make_image(fill_color="black", back_color="white")
        png.save(str(png_dir / f"{c['id']}.png"), dpi=(DPI, DPI))
        c["qr_version"] = qr.version
    return svgs


def taille_titre(titre):
    n = len(titre)
    if n <= 32:
        return 5.4
    if n <= 50:
        return 4.4
    return 3.8


def taille_artistes(texte):
    return 3.2 if len(texte) <= 40 else (2.7 if len(texte) <= 90 else 2.3)


def svg_inline(svg):
    # Retire la déclaration XML et force la taille au cadre de la carte.
    i = svg.find("<svg")
    svg = svg[i:]
    return svg.replace("<svg", '<svg class="qr"', 1)


def etoile(c):
    if not c["premiere_partie"]:
        return ""
    return f'<div class="premiere" title="{T["premiere"]}">{ETOILE}</div>'


def recto(c, svg):
    return f"""<div class="carte recto">
  {etoile(c)}<div class="marque">{T['marque']}</div>
  {svg_inline(svg)}
  <div class="bas">{'<span class="tardive">' + SABLIER + T['tardive'] + '</span>' if c['version_tardive'] else ''}</div>
</div>"""


ICONE_LIEU = ('<svg class="icone" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a7 7 0 0 0-7 7c0 5.2 7 13 7 13s7-7.8 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z"/></svg>')
ICONE_LANGUE = ('<svg class="icone" viewBox="0 0 24 24" fill="currentColor"><path d="M4 3h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 4v-4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/></svg>')
_cache_drapeaux = {}


def drapeau(code):
    if not code:
        return ""
    if code not in _cache_drapeaux:
        svg = (DOSSIER_DRAPEAUX / f"{code}.svg").read_bytes()
        _cache_drapeaux[code] = "data:image/svg+xml;base64," + base64.b64encode(svg).decode()
    return f'<img class="drapeau" src="{_cache_drapeaux[code]}" alt="">'


ICONE_PLUME = ('<svg class="icone" viewBox="0 0 24 24" fill="currentColor"><path d="M20.7 3.3c-4.6-.6-9.6 1.6-12.4 5.6L5 17.6 3 21h1.6l2-2.6c2.2 0 4.6-.9 6.8-2.8l-2.9-.4 4.3-1.7c1-1 1.9-2.3 2.6-3.6l-2.6-.4 3.9-1.6c.8-1.5 1.5-3.2 2-4.6z"/></svg>')
ICONE_MICRO = ('<svg class="icone" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zm-7 9h2a5 5 0 0 0 10 0h2a7 7 0 0 1-6 6.9V21h3v2H8v-2h3v-3.1A7 7 0 0 1 5 11z"/></svg>')


def picto(nom, titre):
    if not nom:
        return ""
    svg = (DOSSIER_ICONES / f"{nom}.svg").read_text(encoding="utf-8")
    svg = svg[svg.find("<svg"):]
    svg = re.sub(r'\sclass="[^"]*"', "", svg, count=1)
    svg = svg.replace("<svg", '<svg class="picto" aria-hidden="true"', 1)
    # Pictogramme + nom de la cause en toutes lettres, pour qu'elle soit lisible sans légende.
    return f'<span class="cause">{svg}{html.escape(titre)}</span>'


def deux_dates(c):
    """Vrai quand la version entendue est bien postérieure à l'écriture : la carte donne alors les deux dates."""
    if c["annee_source"] != "composition":
        return False
    return c["version_tardive"] or bool(c["annee_version"] and c["annee_version"] != c["annee"])


def typo(texte):
    """Espaces insécables de la typographie française : « » : ; ! ? ne se retrouvent jamais seuls en début de ligne."""
    if LANGUE != "fr":
        return texte
    texte = re.sub(r" ([:;!?»])", "\u202f\\1", texte)
    return re.sub(r"« ", "«\u202f", texte)


def lang_titre(c):
    """Attribut lang du titre : en grec, la mise en capitales (text-transform) doit retirer les accents ;
    en bengali et en télougou, les signes souscrits demandent plus d'interligne (style-cartes.css)."""
    for motif, code in (("[\u0370-\u03ff\u1f00-\u1fff]", "el"), ("[\u0980-\u09ff]", "bn"), ("[\u0c00-\u0c7f]", "te")):
        if re.search(motif, c["titre"]):
            return f' lang="{code}"'
    return ""


def verso(c):
    e = html.escape
    annee_note = f'<div class="alerte">{T["album"]}</div>' if c["annee_source"] != "composition" else ""
    taille = taille_artistes(c["artistes"])
    annee = c["annee"] + (T["incertaine"] if c["annee_incertaine"] else "")
    ouvre, ferme = T["guillemets"]
    sous_titre = " · ".join(x for x in (c["titre_translit"], c["titre_traduit"] and f"{ouvre}{c['titre_traduit']}{ferme}") if x)
    traduction = f'<div class="traduction">{e(sous_titre)}</div>' if sous_titre else ""
    if deux_dates(c):
        # Chanson écrite bien avant cet enregistrement : écriture (auteurs) puis interprétation (artistes).
        quand_v = T["interpretee"].format(v=e(c["annee_version"])) if c["annee_version"] else T["interpretee_tard"]
        lignes = [(ICONE_PLUME, T["ecrite"].format(a=e(annee)), c["auteurs"]),
                  (ICONE_MICRO, quand_v, c["artistes"])]
        personnes = '<div class="deux-dates">' + "".join(
            f'<div class="ligne-date" style="font-size:{min(taille, 3.2)}mm">{ico}<span class="quand">{quand}</span>'
            + (f'<span class="qui">{e(qui)}</span>' if qui else "") + "</div>"
            for ico, quand, qui in lignes) + "</div>"
    else:
        personnes = f'<div class="artistes" style="font-size:{taille}mm">{e(c["artistes"])}</div>'
    causes = "".join(picto(i, t) for i, t in zip(c["icones"], c["causes"]))
    explicite = '<span class="explicite">E</span>' if c["explicite"] else ""
    # Lieu et langue : réponses du point bonus, mises en évidence.
    # Lieu = unité territoriale la plus pertinente, avec le pays actuel en dessous.
    lieu, pays = c["lieu"], c["pays"]
    if lieu and pays and lieu != pays:
        val_lieu = (f'<span class="valeur">{drapeau(c["drapeau_lieu"])}{e(lieu)}</span>'
                    f'<span class="sous">{drapeau(c["drapeau_pays"])}{e(pays)}</span>')
    elif lieu or pays:
        code = c["drapeau_lieu"] if lieu else c["drapeau_pays"]
        val_lieu = f'<span class="valeur">{drapeau(code)}{e(lieu or pays)}</span>'
    else:
        val_lieu = '<span class="valeur">—</span>'
    bonus = (f'<div class="case-bonus"><span class="etiquette">{ICONE_LIEU}{T["lieu"]}</span>{val_lieu}</div>'
             f'<div class="case-bonus"><span class="etiquette">{ICONE_LANGUE}{T["langue"]}</span>'
             f'<span class="valeur">{e(c["langue"]) or "—"}</span></div>')
    return f"""<div class="carte verso">
  <div class="annee">{e(annee)}</div>{annee_note}
  <div class="titre"{lang_titre(c)} style="font-size:{taille_titre(c['titre'])}mm">{e(c['titre'])}{explicite}</div>{traduction}
  {personnes}
  <div class="bonus">{bonus}</div>
  <div class="contexte">{e(typo(c['contexte']))}</div>
  <div class="pied"><span class="pictos">{causes}</span><span class="num">{etoile(c)}{T['num']} {c['num']}</span></div>
</div>"""


def fond_qr(portee=72, coin=True, avec_flamme=True):
    """Fond du côté QR : trame de points rouges (taille décroissante depuis le coin bas droit),
    flamme et coin noirs. Tout en vectoriel : un masque ou un dégradé serait rastérisé dans le PDF.
    portee : rayon de la trame en mm ; coin : triangle noir en haut à gauche ; avec_flamme : flamme noire en bas à droite (cartes règles : ni l'un ni l'autre)."""
    pas, rmax = 2.2, 0.62
    points = []
    for i in range(int(CARTE / pas) + 1):
        for j in range(int(CARTE / pas) + 1):
            x, y = i * pas + pas / 2, j * pas + pas / 2
            r = rmax * (1 - ((CARTE - x) ** 2 + (CARTE - y) ** 2) ** 0.5 / portee)
            if r > 0.08:
                points.append(f"M{x - r:.2f} {y:.2f}a{r:.2f} {r:.2f} 0 1 0 {2 * r:.2f} 0a{r:.2f} {r:.2f} 0 1 0 {-2 * r:.2f} 0")
    flamme = "M12 1c1 4 7 7 7 13a7 7 0 0 1-14 0c0-3 2-5 3-6 0 2 1 3 2 3 0-4 0-7 2-10z"
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {CARTE} {CARTE}'>"
           f"<path fill='#c8102e' d='{''.join(points)}'/>"
           + (f"<path fill='#111' transform='translate(69 63) scale(1.15) rotate(8 12 12)' d='{flamme}'/>" if avec_flamme else "")
           + ("<path fill='#111' d='M0 0h30L0 22z'/>" if coin else "") + "</svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def css_affiche():
    """Polices intégrées en base64 (le HTML reste autonome) + style de la direction graphique."""
    def face(fam, poids, chemin, plage):
        donnees = base64.b64encode(chemin.read_bytes()).decode()
        return (f"@font-face {{ font-family: '{fam}'; font-weight: {poids}; "
                f"src: url(data:font/ttf;base64,{donnees}) format('truetype'); unicode-range: {plage}; }}\n")
    faces = "".join(face(fam, poids, DOSSIER_POLICES / f, PLAGE_LATIN) for fam, poids, f in POLICES)
    faces += "".join(face(fam, poids, DOSSIER_POLICES / "ecritures" / f"{ecriture}-{role}.ttf", plage)
                     for ecriture, plage in ECRITURES.items() for fam, poids, role in ROLES_POLICES)
    fond = f".recto {{ background: #fff url({fond_qr()}) 0 0/100% 100% no-repeat; }}\n"
    return "\n" + faces + fond + STYLE_CARTES.read_text(encoding="utf-8")


CSS = f"""
@page {{ size: {CARTE}mm {CARTE}mm; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; }}
body {{ font-family: "Noto Sans", "Noto Sans CJK SC", "Noto Sans Arabic", "Noto Sans Hebrew", "DejaVu Sans", sans-serif; color: #111;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.carte {{ --marge: {FOND_PERDU + SECURITE}mm; position: relative; width: {CARTE}mm; height: {CARTE}mm; overflow: hidden; break-after: page;
  padding: {FOND_PERDU + SECURITE}mm; background: #fff; }}
.carte:last-child {{ break-after: auto; }}
.recto {{ display: flex; flex-direction: column; align-items: center; justify-content: space-between; background: #fff; color: #c8102e; }}
.recto .marque {{ font-size: 4mm; letter-spacing: 0.5mm; text-transform: uppercase; font-weight: 700; }}
.recto .qr {{ width: {QR_MM}mm; height: {QR_MM}mm; }}
.recto .bas {{ display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 1mm; font-size: 3mm; min-height: 9mm; }}
.recto .tardive {{ display: inline-flex; align-items: center; gap: 1mm; font-weight: 700; background: #fff; color: #c8102e; border: 0.3mm solid #c8102e;
  border-radius: 3mm; padding: 0.6mm 2.2mm; font-size: 3mm; }}
.sablier {{ width: 3.6mm; height: 3.6mm; }}
.verso .version {{ font-size: 2.6mm; color: #555; }}
.verso {{ display: flex; flex-direction: column; align-items: center; text-align: center; }}
.verso .annee {{ font-size: 16mm; font-weight: 800; line-height: 1; margin: 1mm 0 1mm; color: #c8102e; }}
.verso .alerte {{ font-size: 2.4mm; color: #c8102e; border: 0.2mm solid #c8102e; padding: 0 1mm; }}
.verso .titre {{ font-weight: 700; margin-top: 3mm; line-height: 1.15; overflow-wrap: anywhere; }}
.verso .traduction {{ font-size: 2.8mm; font-style: italic; color: #555; margin-top: 0.5mm; line-height: 1.15; }}
.verso .deux-dates {{ margin-top: 1.5mm; display: flex; flex-direction: column; gap: 0.6mm; align-items: center; }}
.verso .ligne-date {{ line-height: 1.2; color: #333; }}
.verso .ligne-date .icone {{ color: #c8102e; width: 2.8mm; height: 2.8mm; margin-right: 0.8mm; }}
.verso .ligne-date .quand {{ font-weight: 700; color: #111; }}
.verso .ligne-date .qui::before {{ content: " · "; }}
.verso .artistes {{ margin-top: 1.5mm; color: #333; line-height: 1.2; overflow-wrap: anywhere; }}
.verso .bonus {{ width: 100%; display: flex; gap: 1.5mm; margin-top: 2.5mm; }}
.verso .case-bonus {{ flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; gap: 0.3mm;
  border: 0.3mm solid #c8102e; border-radius: 1.5mm; padding: 0.8mm 1mm; background: #fbeceb; }}
.verso .etiquette {{ font-size: 2.1mm; text-transform: uppercase; letter-spacing: 0.3mm; color: #c8102e; font-weight: 700; }}
.verso .valeur {{ font-size: 3.2mm; font-weight: 700; line-height: 1.15; overflow-wrap: anywhere; }}
.verso .drapeau {{ width: 4.4mm; height: 3.3mm; object-fit: cover; object-position: left center; margin-right: 1mm; vertical-align: -0.4mm; outline: 0.1mm solid #0003; }}
.verso .sous .drapeau {{ width: 3.2mm; height: 2.4mm; margin-right: 0.7mm; vertical-align: -0.2mm; }}
.verso .icone {{ width: 2.3mm; height: 2.3mm; margin-right: 0.5mm; vertical-align: -0.3mm; }}
.verso .sous {{ font-size: 2.4mm; color: #555; line-height: 1.1; }}
.verso .contexte {{ font-size: 3.1mm; margin-top: 2.5mm; color: #333; line-height: 1.3; flex: 1; overflow: hidden; text-align: left; width: 100%; }}
.verso .pied {{ width: 100%; display: flex; justify-content: space-between; font-size: 2.3mm; color: #777; gap: 2mm; text-align: left; }}
.verso .pictos {{ display: flex; gap: 1.2mm; color: #c8102e; align-items: flex-end; }}
.verso .picto {{ width: 4.6mm; height: 4.6mm; }}
.explicite {{ display: inline-block; font-size: 2.2mm; border: 0.2mm solid #111; padding: 0 0.6mm; margin-left: 1mm; vertical-align: middle; }}
.repere {{ outline: 0.1mm solid #0a0; outline-offset: -{FOND_PERDU}mm; }}
.repere::after {{ content: ""; position: absolute; inset: {FOND_PERDU + SECURITE}mm; outline: 0.1mm dashed #08f; }}
"""


def ordre_impression(cartes, miroir=True):
    """Liste (carte, face, x_mm, y_mm, page) dans l'ordre des pages du PDF de cartes."""
    par_page = COLS * RANGS
    places = []
    for n, debut in enumerate(range(0, len(cartes), par_page)):
        lot = cartes[debut:debut + par_page]
        for k, c in enumerate(lot):
            rang, col = divmod(k, COLS)
            places.append((c, "recto", POS_X[col], POS_Y[rang], 2 * n))
        for k, c in enumerate(lot):
            rang, col = divmod(k, COLS)
            # Recto verso retourné sur le bord long : la colonne est inversée au verso.
            places.append((c, "verso", POS_X[COLS - 1 - col if miroir else col], POS_Y[rang], 2 * n + 1))
    return places


def html_cartes(places, svgs, reperes=False):
    """Une carte de 94 x 94 mm par page ; l'imposition sur SRA3 est faite ensuite."""
    morceaux = [recto(c, svgs[c["id"]]) if face == "recto" else verso(c) for c, face, *_ in places]
    doc = (f'<!DOCTYPE html><html lang="{LANGUE}"><head><meta charset="utf-8">'
           f'<title>{T["marque"]}</title><style>{CSS}{css_affiche()}</style></head>'
           f'<body>{"".join(morceaux)}</body></html>')
    if reperes:
        doc = doc.replace('class="carte ', 'class="carte repere ')
    return doc


def agrandir(doc, facteur):
    # Les données base64 (polices, drapeaux) sont laissées intactes : elles peuvent contenir « 3mm ».
    # Les valeurs sans zéro initial (« .3mm ») sont prises en entier, sinon « .3mm » deviendrait « .12mm ».
    return re.sub(r"(data:[^)\"']*)|(\d*\.?\d+)mm",
                  lambda m: m.group(1) or f"{float(m.group(2)) * facteur:g}mm", doc)


def imposer(pdf_cartes, places, pdf_sortie):
    """Place chaque carte sur des planches SRA3 aux coordonnées exactes du gabarit."""
    from pypdf import PdfReader, PdfWriter, Transformation
    pt = 72 / 25.4
    lecteur = PdfReader(str(pdf_cartes))
    if len(lecteur.pages) != len(places):
        sys.exit(f"Le rendu a produit {len(lecteur.pages)} pages au lieu de {len(places)} : une carte déborde.")
    ecrivain = PdfWriter()
    nb_planches = max(p[4] for p in places) + 1
    planches = [ecrivain.add_blank_page(PAGE_L * pt, PAGE_H * pt) for _ in range(nb_planches)]
    cote = CARTE * pt
    for page_carte, (_, _, x, y, n) in zip(lecteur.pages, places):
        b = page_carte.mediabox
        # Mise à l'échelle exacte : la page carte devient un carré de 94 mm.
        t = (Transformation()
             .translate(-float(b.left), -float(b.bottom))
             .scale(cote / float(b.width), cote / float(b.height))
             .translate(x * pt, PAGE_H * pt - y * pt - cote))
        planches[n].merge_transformed_page(page_carte, t)
    for pl in planches:
        for boite in ("trimbox", "bleedbox", "cropbox"):
            setattr(pl, boite, pl.mediabox)
        # Sans compression, chaque planche pèse plusieurs dizaines de Mo (trame de points vectorielle).
        pl.compress_content_streams(level=9)
    ecrivain.compress_identical_objects()
    with open(pdf_sortie, "wb") as f:
        ecrivain.write(f)
    return nb_planches


def trouver_chrome(explicite):
    candidats = [explicite, os.environ.get("CHROME")]
    candidats += [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge")]
    candidats += [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/opt/pw-browsers/chromium",
    ]
    for c in candidats:
        if c and Path(c).is_file():
            return c
    return None


def faire_pdf(html_path, pdf_path, chrome):
    cmd = [chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
           f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", help="encoder URL/jouer.html#id au lieu du lien Spotify")
    ap.add_argument("--sans-pdf", action="store_true")
    ap.add_argument("--chrome", help="chemin de Chrome ou Chromium pour le PDF")
    ap.add_argument("--sans-miroir", action="store_true",
                    help="versos aux mêmes colonnes que les rectos (retournement bord court ou imprimeur qui gère l'imposition)")
    ap.add_argument("--reperes", action="store_true",
                    help="épreuve de contrôle : trait de coupe (vert) et zone utile (bleu) dessinés, NE PAS envoyer à l'impression")
    ap.add_argument("--langue", choices=sorted(TEXTES), default="fr",
                    help="langue des cartes ; hors français, produit cartes-<langue>.json et sortie/cartes-<langue>.pdf")
    ap.add_argument("--etoilees", action="store_true",
                    help="n'imprimer que les cartes « première partie » (étoile) : sortie/cartes[-<langue>]-etoilees.pdf ; "
                         "le JSON du site garde toutes les cartes")
    args = ap.parse_args()
    global LANGUE, T
    LANGUE, T = args.langue, TEXTES[args.langue]
    suffixe = "" if LANGUE == "fr" else f"-{LANGUE}"
    suffixe_pdf = suffixe + ("-etoilees" if args.etoilees else "")

    cartes = lire_chansons()
    svgs = ecrire_qr(cartes, args.base_url)
    (RACINE / f"cartes{suffixe}.json").write_text(json.dumps(cartes, ensure_ascii=False, indent=1), encoding="utf-8")

    DOSSIER_SORTIE.mkdir(exist_ok=True)
    a_imprimer = [c for c in cartes if c["premiere_partie"]] if args.etoilees else cartes
    html_path = DOSSIER_SORTIE / f"cartes{suffixe_pdf}.html"
    places = ordre_impression(a_imprimer, miroir=not args.sans_miroir)
    doc = html_cartes(places, svgs, reperes=args.reperes)
    html_path.write_text(doc, encoding="utf-8")
    rendu_path = DOSSIER_SORTIE / f"cartes{suffixe_pdf}-rendu.html"
    rendu_path.write_text(agrandir(doc, RENDU), encoding="utf-8")
    print(f"{len(cartes)} cartes, {len(svgs)} QR codes (niveau H), {html_path.relative_to(RACINE)}"
          + (f" ({len(a_imprimer)} cartes étoilées à imprimer)" if args.etoilees else ""))

    sans_compo = sum(1 for c in cartes if c["annee_source"] != "composition")
    if sans_compo:
        print(f"Attention : {sans_compo} cartes sans année de composition (année d'album affichée, exclues du mode solo).")
    manquants = non_couverts([json.dumps(cartes, ensure_ascii=False)])
    if manquants:
        print(f"Attention : caractères sans police embarquée ({''.join(sorted(manquants))}) : "
              "relancer outils/polices.py.")
    print(f"{sum(1 for c in cartes if c['premiere_partie'])} cartes marquées « première partie » (étoile).")
    print(f"{sum(1 for c in cartes if c['version_tardive'])} cartes marquées « interprétation tardive » (écart ≥ {ECART_TARDIF} ans).")

    if args.sans_pdf:
        return
    chrome = trouver_chrome(args.chrome)
    if not chrome:
        sys.exit("Chrome/Chromium introuvable : passer --chrome CHEMIN.")
    pdf = DOSSIER_SORTIE / (f"cartes{suffixe_pdf}-epreuve.pdf" if args.reperes else f"cartes{suffixe_pdf}.pdf")
    brut = DOSSIER_SORTIE / "cartes-unitaires.pdf"
    faire_pdf(rendu_path, brut, chrome)
    rendu_path.unlink()
    n = imposer(brut, places, pdf)
    brut.unlink(missing_ok=True)
    print(f"PDF : {pdf.relative_to(RACINE)} ({n} pages SRA3 {PAGE_L} x {PAGE_H} mm = {n // 2} planches recto verso)")


if __name__ == "__main__":
    main()
