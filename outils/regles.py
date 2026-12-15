#!/usr/bin/env python3
"""Génère les cartes règles de Charivari, au format des cartes du jeu.

Entrée : data/regles.md (une section « ## » par face ; les faces vont par deux, recto puis verso).
Sorties :
  sortie/regles.html   une face par page (aperçu)
  sortie/regles.pdf    planche SRA3 recto verso, même gabarit et même imposition que sortie/cartes.pdf

Format : 90 x 90 mm après coupe, fond perdu 2 mm, tout le texte dans la zone utile de 84 x 84 mm.
Seul l'aplat rouge du bandeau déborde jusqu'au bord du fond perdu.

Usage : python3 outils/regles.py [--site URL] [--reperes] [--sans-miroir] [--sans-pdf] [--chrome CHEMIN] [--langue en]
Pour une autre langue : data/regles-<langue>.md (à défaut, le français est repris).
"""
import argparse
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cartes as C  # noqa: E402

TEXTES = {
    "fr": {"regles": "Règles", "decider": "À décider", "jouer": "Page Jouer"},
    "en": {"regles": "Rules", "decider": "To be decided", "jouer": "Play page"},
}
# Adresse du site publié (GitHub Pages) : le QR code {qr} des règles mène à sa page Jouer.
SITE = "https://francoquecigrue.github.io/chansons-de-lutte/"

CSS_REGLES = """
.regle { display: flex; flex-direction: column; color: #111; }
.regle .bandeau { display: flex; justify-content: space-between; align-items: baseline;
  background: #c8102e; color: #fff; font-family: Anton, sans-serif; font-size: 5mm; letter-spacing: .6mm;
  text-transform: uppercase; line-height: 1;
  margin: calc(-1 * var(--marge)) calc(-1 * var(--marge)) 0; padding: calc(var(--marge) + .6mm) var(--marge) 1.4mm; }
.regle .bandeau .page { font-size: 3.6mm; letter-spacing: .3mm; }
.regle h2 { font-family: Anton, sans-serif; font-weight: 400; font-size: 8.4mm; line-height: 1; text-transform: uppercase;
  letter-spacing: .2mm; margin: 2.6mm 0 2mm; }
.regle .corps { flex: 1; font-size: 3.75mm; line-height: 1.24; display: flex; flex-direction: column; gap: 1.6mm; }
.regle p, .regle ul { margin: 0; }
.regle ul { padding: 0; list-style: none; display: flex; flex-direction: column; gap: .8mm; }
.regle li { padding-left: 3.4mm; position: relative; }
.regle li::before { content: ""; position: absolute; left: .3mm; top: 1.35mm; width: 1.7mm; height: 1.7mm; background: #c8102e; }
.regle strong { color: #c8102e; font-weight: 700; }
.regle .decider { border: .35mm dashed #111; padding: .8mm 1.4mm 1mm; font-size: 3.1mm; background: #fff; line-height: 1.2; color: #444; }
.regle .decider b { display: inline-block; background: #111; color: #fff; font-family: Anton, sans-serif; font-weight: 400;
  font-size: 2.4mm; letter-spacing: .3mm; text-transform: uppercase; padding: .2mm 1.2mm; margin-right: 1.2mm; }
.regle .sablier, .regle .etoile { width: 3.6mm; height: 3.6mm; vertical-align: -.6mm; color: #c8102e; margin-right: .6mm; }
.regle .etoile { color: #c8102e; }
.regle .lien { display: flex; align-items: center; gap: 2.4mm; margin-top: .6mm; }
.regle .lien svg { width: 22mm; height: 22mm; flex: none; background: #fff; }
.regle .lien span { font-size: 3mm; line-height: 1.2; overflow-wrap: anywhere; }
.regle .lien b { display: block; font-family: Anton, sans-serif; font-weight: 400; font-size: 4mm; letter-spacing: .3mm;
  text-transform: uppercase; color: #c8102e; }
.regle .tampon { align-self: flex-end; font-family: Anton, sans-serif; font-size: 4.2mm; letter-spacing: .4mm; line-height: 1;
  background: #c8102e; color: #fff; padding: .6mm 2mm .9mm; transform: rotate(-3deg); box-shadow: .7mm .7mm 0 #111; }
"""


def fond():
    """Trame de points du côté QR, resserrée dans le coin bas droit, sans flamme : le texte peut descendre jusque-là."""
    return f".regle {{ background: #fff url({C.fond_qr(portee=42, coin=False, avec_flamme=False)}) 0 0/100% 100% no-repeat; }}\n"


def lire_regles(langue):
    chemin = C.RACINE / "data" / (f"regles-{langue}.md" if langue != "fr" else "regles.md")
    if not chemin.exists():
        chemin = C.RACINE / "data" / "regles.md"
    texte = re.sub(r"<!--.*?-->", "", chemin.read_text(encoding="utf-8"), flags=re.S)
    faces = []
    for bloc in texte.split("\n## ")[1:]:
        titre, *lignes = bloc.strip().splitlines()
        faces.append({"titre": titre.strip(), "lignes": lignes})
    if len(faces) % 2:
        sys.exit(f"{chemin.name} : nombre de faces impair ({len(faces)}), il faut un recto et un verso par carte.")
    return faces


def en_ligne(texte):
    t = html.escape(C.typo(texte))
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return t.replace("{sablier}", C.SABLIER).replace("{etoile}", C.ETOILE)


def bloc_qr(site, T, langue="fr"):
    # Hors français, le QR code ouvre la page Jouer dans la langue des règles (?lang=en).
    url = site.rstrip("/") + "/jouer.html" + ("" if langue == "fr" else f"?lang={langue}")
    qr = C.faire_qr(url)
    svg = qr.make_image(image_factory=C.qrcode.image.svg.SvgPathImage).to_string(encoding="unicode")
    svg = svg[svg.find("<svg"):]
    return f'<div class="lien">{svg}<span><b>{T["jouer"]}</b>{html.escape(url.split("://", 1)[1])}</span></div>'


def corps(lignes, T, site):
    morceaux, puces = [], []

    def vider():
        if puces:
            morceaux.append("<ul>" + "".join(f"<li>{p}</li>" for p in puces) + "</ul>")
            puces.clear()
    for ligne in lignes:
        ligne = ligne.strip()
        if ligne.startswith("- "):
            puces.append(en_ligne(ligne[2:]))
            continue
        vider()
        if ligne.startswith("? "):
            morceaux.append(f'<div class="decider"><b>{T["decider"]}</b>{en_ligne(ligne[2:])}</div>')
        elif ligne == "{qr}":
            morceaux.append(bloc_qr(site, T, C.LANGUE))
        elif ligne:
            morceaux.append(f"<p>{en_ligne(ligne)}</p>")
    vider()
    return "".join(morceaux)


def face(f, n, total, T, site):
    return f"""<div class="carte regle">
  <div class="bandeau"><span>{T['regles']}</span><span class="page">{n}/{total}</span></div>
  <h2>{en_ligne(f['titre'])}</h2>
  <div class="corps">{corps(f['lignes'], T, site)}</div>
  <div class="tampon">{C.T['marque']}</div>
</div>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sans-pdf", action="store_true")
    ap.add_argument("--chrome")
    ap.add_argument("--sans-miroir", action="store_true")
    ap.add_argument("--reperes", action="store_true", help="épreuve : coupe en vert, zone utile en bleu")
    ap.add_argument("--langue", choices=sorted(TEXTES), default="fr")
    ap.add_argument("--site", default=SITE, help=f"adresse du site pour le QR code des règles (défaut {SITE})")
    args = ap.parse_args()
    C.LANGUE, C.T = args.langue, C.TEXTES[args.langue]
    T = TEXTES[args.langue]
    suffixe = "" if args.langue == "fr" else f"-{args.langue}"

    faces = lire_regles(args.langue)
    a_decider = sum(1 for f in faces for l in f["lignes"] if l.strip().startswith("? "))
    # Chaque carte règle = deux faces ; imposition identique aux cartes (versos en miroir par colonne).
    cartes = [{"recto": faces[i], "verso": faces[i + 1], "n": i + 1} for i in range(0, len(faces), 2)]
    places = C.ordre_impression(cartes, miroir=not args.sans_miroir)
    morceaux = [face(c[f], c["n"] + (f == "verso"), len(faces), T, args.site) for c, f, *_ in places]
    doc = (f'<!DOCTYPE html><html lang="{args.langue}"><head><meta charset="utf-8">'
           f'<title>{C.T["marque"]} : {T["regles"]}</title><style>{C.CSS}{C.css_affiche()}{CSS_REGLES}{fond()}</style></head>'
           f'<body>{"".join(morceaux)}</body></html>')
    if args.reperes:
        doc = doc.replace('class="carte ', 'class="carte repere ')
    C.DOSSIER_SORTIE.mkdir(exist_ok=True)
    html_path = C.DOSSIER_SORTIE / f"regles{suffixe}.html"
    html_path.write_text(doc, encoding="utf-8")
    print(f"{len(cartes)} cartes règles ({len(faces)} faces), {html_path.relative_to(C.RACINE)}")
    if a_decider:
        print(f"Attention : {a_decider} règle(s) encore « à décider » dans data/regles.md, ne pas imprimer en l'état.")
    if args.sans_pdf:
        return
    chrome = C.trouver_chrome(args.chrome)
    if not chrome:
        sys.exit("Chrome/Chromium introuvable : passer --chrome CHEMIN.")
    rendu = C.DOSSIER_SORTIE / f"regles{suffixe}-rendu.html"
    rendu.write_text(C.agrandir(doc, C.RENDU), encoding="utf-8")
    brut = C.DOSSIER_SORTIE / "regles-unitaires.pdf"
    C.faire_pdf(rendu, brut, chrome)
    rendu.unlink()
    pdf = C.DOSSIER_SORTIE / (f"regles{suffixe}-epreuve.pdf" if args.reperes else f"regles{suffixe}.pdf")
    n = C.imposer(brut, places, pdf)
    brut.unlink(missing_ok=True)
    print(f"PDF : {pdf.relative_to(C.RACINE)} ({n} pages SRA3)")


if __name__ == "__main__":
    main()
