#!/usr/bin/env python3
"""Complète data/chansons.csv avec les métadonnées de l'API Spotify.

Les nouveaux titres sont ajoutés à la main dans le CSV (id Spotify + champs
éditoriaux) ; ce script remplit ensuite les champs techniques laissés vides :
isrc, titre_spotify, album, date_album, annee_album, explicite, duree_s, label.

Il ne dépend d'aucune playlist : il interroge /v1/tracks et /v1/albums.

Identifiants : jamais dans le dépôt. Les passer par l'environnement :
  export SPOTIFY_CLIENT_ID=...
  export SPOTIFY_CLIENT_SECRET=...
  python3 outils/spotify.py            # lignes dont l'isrc est vide
  python3 outils/spotify.py --tout     # toutes les lignes
  python3 outils/spotify.py --essai    # affiche sans écrire

Puis : python3 outils/cartes.py
"""
import argparse
import base64
import csv
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

CSV = Path(__file__).resolve().parent.parent / "data" / "chansons.csv"
CHAMPS = ("isrc", "titre_spotify", "album", "date_album", "annee_album", "explicite", "duree_s", "label")
NOTE = "métadonnées Spotify à compléter"


def jeton():
    cid, secret = os.environ.get("SPOTIFY_CLIENT_ID"), os.environ.get("SPOTIFY_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit("Définir SPOTIFY_CLIENT_ID et SPOTIFY_CLIENT_SECRET dans l'environnement.")
    auth = base64.b64encode(f"{cid}:{secret}".encode()).decode()
    req = urllib.request.Request(
        "https://accounts.spotify.com/api/token",
        data=urllib.parse.urlencode({"grant_type": "client_credentials"}).encode(),
        headers={"Authorization": f"Basic {auth}"},
    )
    with urllib.request.urlopen(req) as r:
        return json.load(r)["access_token"]


def api(chemin, tok):
    req = urllib.request.Request(f"https://api.spotify.com/v1/{chemin}", headers={"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def par_lots(ids, n):
    for i in range(0, len(ids), n):
        yield ids[i:i + n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tout", action="store_true", help="rafraîchir toutes les lignes")
    ap.add_argument("--essai", action="store_true", help="afficher sans écrire")
    args = ap.parse_args()

    with CSV.open(encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        colonnes, lignes = lecteur.fieldnames, list(lecteur)
    cibles = [r for r in lignes if args.tout or not r["isrc"].strip()]
    if not cibles:
        print("Rien à compléter.")
        return
    tok = jeton()
    pistes = {}
    for lot in par_lots([r["id"] for r in cibles], 50):
        for t in api("tracks?ids=" + ",".join(lot), tok)["tracks"]:
            if t:
                pistes[t["id"]] = t
    albums = {}
    for lot in par_lots(sorted({t["album"]["id"] for t in pistes.values()}), 20):
        for a in api("albums?ids=" + ",".join(lot), tok)["albums"]:
            if a:
                albums[a["id"]] = a

    absents = []
    for r in cibles:
        t = pistes.get(r["id"])
        if not t:
            absents.append(r["id"])
            continue
        a = albums.get(t["album"]["id"], t["album"])
        date = a.get("release_date", "")
        valeurs = {
            "isrc": t.get("external_ids", {}).get("isrc", ""),
            "titre_spotify": t["name"],
            "album": a.get("name", ""),
            "date_album": date,
            "annee_album": date[:4],
            "explicite": "oui" if t.get("explicit") else "non",
            "duree_s": str(round(t.get("duration_ms", 0) / 1000)),
            "label": a.get("label", ""),
        }
        if not r.get("artistes"):
            r["artistes"] = ", ".join(x["name"] for x in t["artists"])
        r.update(valeurs)
        notes = [n for n in r.get("a_verifier", "").split(" ; ") if n and not n.startswith(NOTE)]
        r["a_verifier"] = " ; ".join(notes)
        print(f"{r['id']}  {t['name']} — {r['artistes']} ({date})")

    if absents:
        print("Introuvables sur Spotify (id à corriger) :", ", ".join(absents), file=sys.stderr)
    if args.essai:
        return
    with CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colonnes)
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(cibles) - len(absents)} lignes complétées dans {CSV.name}.")


if __name__ == "__main__":
    main()
