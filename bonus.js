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
  lieu.append(n("span", "etiquette", "📍 Lieu"));
  if (c.lieu && c.pays && c.lieu !== c.pays) {
    lieu.append(ligne("valeur", c.drapeau_lieu, c.lieu), ligne("sous", c.drapeau_pays, c.pays));
  } else {
    lieu.append(ligne("valeur", c.lieu ? c.drapeau_lieu : c.drapeau_pays, c.lieu || c.pays || "—"));
  }
  const langue = n("div", "case-bonus");
  langue.append(n("span", "etiquette", "💬 Langue"), n("span", "valeur", c.langue || "—"));
  const b = n("div", "bonus");
  b.append(lieu, langue);
  return b;
}
