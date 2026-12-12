"use strict";

const $ = (s) => document.querySelector(s);
const etat = { cartes: [], revelees: new Set() };

// « France (Corse) » est filtré sous « France ».
const paysBase = (p) => (p || "").replace(/\s*\(.*\)$/, "");
// Lieu à deux niveaux : unité territoriale / pays actuel (un seul si identiques).
const lieuCarte = (c) => [...new Set([c.lieu, c.pays].filter(Boolean))].join(" / ");
const anneeCarte = (c) => (c.annee || "?") + (c.annee_incertaine ? " ?" : "");
const langues = (l) => (l || "").split(",").map((x) => x.trim()).filter(Boolean);

function remplir(select, valeurs) {
  [...new Set(valeurs)].filter(Boolean).sort((a, b) => a.localeCompare(b, "fr"))
    .forEach((v) => select.add(new Option(v, v)));
}

function el(tag, attrs = {}, ...enfants) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v);
  }
  enfants.flat().forEach((e) => e != null && n.append(e));
  return n;
}

function carte(c) {
  const visible = !$("#f-cacher").checked || etat.revelees.has(c.id);
  const recto = el("div", { class: "face recto" },
    el("img", { src: `qr/${c.id}.svg`, alt: `QR code de la carte ${c.num}`, loading: "lazy", width: "160", height: "160" }),
    c.version_tardive ? el("span", { class: "tardive", title: "Chanson écrite au moins 20 ans avant cet enregistrement" }, "⌛ Version tardive") : null,
    el("span", { class: "num" }, `n° ${c.num}`));
  const lieu = [lieuCarte(c), c.langue].filter(Boolean).join(" · ");
  const sousTitre = [c.titre_translit, c.titre_fr && `« ${c.titre_fr} »`].filter(Boolean).join(" · ");
  const verso = el("div", { class: "face verso" },
    el("div", { class: "lieu" }, lieu),
    el("div", { class: "annee" }, anneeCarte(c)),
    c.annee_source === "composition" ? null : el("div", { class: "alerte" }, "date d'album, à vérifier"),
    el("div", { class: "titre" }, c.titre, c.explicite ? el("span", { class: "explicite", title: "Paroles explicites" }, "E") : null),
    sousTitre ? el("div", { class: "sous-titre" }, sousTitre) : null,
    el("div", { class: "artistes" }, c.artistes),
    c.auteur_texte && c.auteur_texte !== c.artistes ? el("div", { class: "auteur" }, `texte : ${c.auteur_texte}`) : null,
    c.contexte ? el("p", { class: "contexte" }, c.contexte) : null,
    c.histoire && c.histoire.length ? el("details", { class: "histoire" },
      el("summary", {}, "Pourquoi c'est une chanson de lutte"),
      c.histoire.map((t) => el("p", {}, t)),
      c.histoire_statut !== "vérifié" ? el("p", { class: "alerte-texte" }, "Texte provisoire, en cours de vérification.") : null) : null,
    el("div", { class: "causes" }, c.causes.join(" · ")));
  return el("article", { class: "carte" + (visible ? " revelee" : ""), "data-id": c.id },
    visible ? verso : recto,
    el("div", { class: "actions" },
      el("a", { href: `jouer.html#${c.id}`, class: "lien" }, "Écouter"),
      el("button", { type: "button", onclick: () => basculer(c.id) }, visible ? "Masquer" : "Révéler")));
}

function basculer(id) {
  if (!$("#f-cacher").checked) { $("#f-cacher").checked = true; etat.revelees.clear(); }
  etat.revelees.has(id) ? etat.revelees.delete(id) : etat.revelees.add(id);
  afficher();
}

function afficher() {
  const p = $("#f-pays").value, ca = $("#f-cause").value, la = $("#f-langue").value;
  const liste = etat.cartes.filter((c) =>
    (!p || paysBase(c.pays) === p) && (!ca || c.causes.includes(ca)) && (!la || langues(c.langue).includes(la)));
  $("#grille").replaceChildren(...liste.map(carte));
  $("#compte").textContent = `${liste.length} carte${liste.length > 1 ? "s" : ""} sur ${etat.cartes.length}`;
}

async function demarrer() {
  try {
    const r = await fetch("cartes.json");
    if (!r.ok) throw new Error(r.status);
    etat.cartes = await r.json();
  } catch (e) {
    $("#grille").textContent = "Impossible de charger cartes.json. Ouvrez le site via un serveur web (voir README), pas en file://.";
    return;
  }
  remplir($("#f-pays"), etat.cartes.map((c) => paysBase(c.pays)));
  remplir($("#f-cause"), etat.cartes.flatMap((c) => c.causes));
  remplir($("#f-langue"), etat.cartes.flatMap((c) => langues(c.langue)));
  ["#f-pays", "#f-cause", "#f-langue"].forEach((s) => $(s).addEventListener("change", afficher));
  $("#f-cacher").addEventListener("change", () => { etat.revelees.clear(); afficher(); });
  $("#tout-reveler").addEventListener("click", () => {
    $("#f-cacher").checked = true;
    etat.cartes.forEach((c) => etat.revelees.add(c.id));
    afficher();
  });
  afficher();
}

demarrer();
