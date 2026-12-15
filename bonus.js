"use strict";

// Cases « Lieu » et « Langue » du verso : réponses du point bonus.
// Lieu = unité territoriale la plus pertinente, avec le pays actuel en dessous.
function blocBonus(c) {
  const n = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt) e.append(txt); return e; };
  const drapeau = (code) => {
    if (!code) return "";
    const i = n("img", "drapeau"); i.src = `vendor/drapeaux/${code}.svg`; i.alt = ""; return i;
  };
  const ligne = (cls, code, txt) => { const s = n("span", cls); s.append(drapeau(code), txt); return s; };
  const lieu = n("div", "case-bonus");
  lieu.append(n("span", "etiquette", tr("Lieu", "Place")));
  if (c.lieu && c.pays && c.lieu !== c.pays) {
    lieu.append(ligne("valeur", c.drapeau_lieu, c.lieu), ligne("sous", c.drapeau_pays, c.pays));
  } else {
    lieu.append(ligne("valeur", c.lieu ? c.drapeau_lieu : c.drapeau_pays, c.lieu || c.pays || "—"));
  }
  const langue = n("div", "case-bonus");
  langue.append(n("span", "etiquette", tr("Langue", "Language")), n("span", "valeur", c.langue || "—"));
  const b = n("div", "bonus");
  b.append(lieu, langue);
  return b;
}

// Vrai quand la version entendue est bien postérieure à l'écriture (même règle que outils/cartes.py).
const deuxDates = (c) => c.annee_source === "composition" &&
  (c.version_tardive || Boolean(c.annee_version && c.annee_version !== c.annee));

// Interprète ; ou, pour une interprétation tardive, « Écrite en X · auteurs » puis « Interprétée en Y · artistes ».
// La fonction tr() vient de langue.js.
function blocPersonnes(c) {
  const d = document.createElement("div");
  if (!deuxDates(c)) { d.className = "artistes"; d.textContent = c.artistes; return d; }
  d.className = "deux-dates";
  const ligne = (ico, quand, qui) => {
    const l = document.createElement("div"); l.className = "ligne-date";
    const q = document.createElement("strong"); q.textContent = `${ico} ${quand}`;
    l.append(q, qui ? ` · ${qui}` : ""); d.append(l);
  };
  ligne("✍", tr(`Écrite en ${c.annee}`, `Written in ${c.annee}`), c.auteurs);
  ligne("🎤", c.annee_version ? tr(`Interprétée en ${c.annee_version}`, `Performed in ${c.annee_version}`) : tr("Interprétée plus tard", "Performed later"), c.artistes);
  return d;
}

// Causes comme au verso imprimé : pastille noire, pictogramme rouge (vendor/icones) et nom.
function blocCauses(c) {
  const d = document.createElement("div"); d.className = "causes";
  (c.causes || []).forEach((cause, i) => {
    const s = document.createElement("span"); s.className = "cause";
    const nom = (c.icones || [])[i];
    if (nom) {
      const p = document.createElement("span"); p.className = "picto"; p.setAttribute("aria-hidden", "true");
      p.style.setProperty("--icone", `url("vendor/icones/${nom}.svg")`);
      s.append(p);
    }
    s.append(cause);
    d.append(s);
  });
  return d;
}
