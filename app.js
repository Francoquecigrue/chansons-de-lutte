"use strict";

const $ = (s) => document.querySelector(s);
const etat = { cartes: [], revelees: new Set() };

const langues = (l) => (l || "").split(",").map((x) => x.trim()).filter(Boolean);

function remplir(select, valeurs) {
  [...new Set(valeurs)].filter(Boolean).sort((a, b) => a.localeCompare(b, LANGUE))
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
    el("span", { class: "marque" }, "Charivari"),
    el("img", { src: `qr/${c.id}.svg`, alt: tr(`QR code de la carte ${c.num}`, `QR code for card ${c.num}`), loading: "lazy", width: "160", height: "160" }),
    c.version_tardive ? el("span", { class: "tardive", title: tr("Chanson écrite au moins 20 ans avant cet enregistrement", "Song written at least 20 years before this recording") }, tr("⌛ Interprétation tardive", "⌛ Later recording")) : null,
    el("span", { class: "num" }, (c.premiere_partie ? "★ " : "") + tr(`n° ${c.num}`, `No. ${c.num}`)));
  const verso = el("div", { class: "face verso" },
    el("div", { class: "annee" }, (c.annee || "?") + (c.annee_incertaine ? ANNEE_INCERTAINE : "")),
    c.annee_source === "composition" ? null : el("div", { class: "alerte" }, tr("date d'album, à vérifier", "album date, to be checked")),
    el("div", { class: "titre", lang: /[\u0370-\u03ff\u1f00-\u1fff]/.test(c.titre) ? "el" : "" }, c.titre, c.explicite ? el("span", { class: "explicite", title: tr("Paroles explicites", "Explicit lyrics") }, "E") : null),
    c.titre_translit || c.titre_traduit ? el("div", { class: "traduction" }, [c.titre_translit, c.titre_traduit && GUILLEMETS(c.titre_traduit)].filter(Boolean).join(" · ")) : null,
    blocPersonnes(c),
    blocBonus(c),
    c.contexte ? el("p", { class: "contexte" }, c.contexte) : null,
    c.histoire && c.histoire.length ? el("details", { class: "histoire" },
      el("summary", {}, tr("Pourquoi c'est une chanson de lutte", "Why it is a protest song")),
      c.histoire.map((t) => el("p", {}, t)),
      c.histoire_statut !== "vérifié" ? el("p", { class: "alerte-texte" }, tr("Texte provisoire, en cours de vérification.", "Provisional text, being checked.")) : null) : null,
    (() => { const b = blocCauses(c); b.append(el("span", { class: "num-carte" }, (c.premiere_partie ? "★ " : "") + tr(`n° ${c.num}`, `No. ${c.num}`))); return b; })());
  return el("article", { class: "carte" + (visible ? " revelee" : ""), "data-id": c.id },
    visible ? verso : recto,
    el("div", { class: "actions" },
      el("a", { href: `jouer.html#${c.id}`, class: "lien" }, tr("Écouter", "Listen")),
      el("button", { type: "button", onclick: () => basculer(c.id) }, visible ? tr("Masquer", "Hide") : tr("Révéler", "Reveal"))));
}

function basculer(id) {
  if (!$("#f-cacher").checked) { $("#f-cacher").checked = true; etat.revelees.clear(); }
  etat.revelees.has(id) ? etat.revelees.delete(id) : etat.revelees.add(id);
  afficher();
}

function afficher() {
  const p = $("#f-pays").value, ca = $("#f-cause").value, la = $("#f-langue").value;
  const premiere = $("#f-premiere").checked;
  const liste = etat.cartes.filter((c) => (!premiere || c.premiere_partie) &&
    (!p || c.pays === p) && (!ca || c.causes.includes(ca)) && (!la || langues(c.langue).includes(la)));
  $("#grille").replaceChildren(...liste.map(carte));
  $("#compte").textContent = tr(`${liste.length} carte${liste.length > 1 ? "s" : ""} sur ${etat.cartes.length}`,
    `${liste.length} card${liste.length === 1 ? "" : "s"} of ${etat.cartes.length}`);
}

async function demarrer() {
  try {
    const r = await fetch(FICHIER_CARTES);
    if (!r.ok) throw new Error(r.status);
    etat.cartes = await r.json();
  } catch (e) {
    $("#grille").textContent = tr(`Impossible de charger ${FICHIER_CARTES}. Ouvrez le site via un serveur web (voir README), pas en file://.`,
      `Could not load ${FICHIER_CARTES}. Open the site through a web server (see README), not via file://.`);
    return;
  }
  remplir($("#f-pays"), etat.cartes.map((c) => c.pays));
  remplir($("#f-cause"), etat.cartes.flatMap((c) => c.causes));
  remplir($("#f-langue"), etat.cartes.flatMap((c) => langues(c.langue)));
  ["#f-pays", "#f-cause", "#f-langue", "#f-premiere"].forEach((s) => $(s).addEventListener("change", afficher));
  $("#f-cacher").addEventListener("change", () => { etat.revelees.clear(); afficher(); });
  $("#tout-reveler").addEventListener("click", () => {
    $("#f-cacher").checked = true;
    etat.cartes.forEach((c) => etat.revelees.add(c.id));
    afficher();
  });
  afficher();
}

demarrer();
