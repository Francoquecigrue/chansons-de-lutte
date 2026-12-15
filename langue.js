"use strict";
// Langue du site : français par défaut, anglais avec ?lang=en (choix gardé dans le navigateur).
// Textes fixes des pages : attributs data-en (texte), data-en-html (texte avec balises),
// data-en-placeholder, data-en-aria et data-en-title ; le français reste écrit dans le HTML.
// Dans le code : tr("texte français", "English text").
// Cartes : cartes.json (français) ou cartes-en.json (python3 outils/cartes.py --langue en).
// Le nom du jeu, « Charivari », reste en français dans toutes les langues.

const LANGUE = (() => {
  const p = new URLSearchParams(location.search).get("lang");
  if (p === "fr" || p === "en") localStorage.setItem("cdl.langue", p);
  return localStorage.getItem("cdl.langue") === "en" ? "en" : "fr";
})();

const tr = (fr, en) => (LANGUE === "en" ? en : fr);
const FICHIER_CARTES = tr("cartes.json", "cartes-en.json");
const GUILLEMETS = (t) => tr(`« ${t} »`, `“${t}”`);
const ANNEE_INCERTAINE = tr(" ?", "?");

function traduirePage() {
  document.documentElement.lang = LANGUE;
  if (LANGUE !== "fr") {
    document.querySelectorAll("[data-en]").forEach((e) => { e.textContent = e.dataset.en; });
    document.querySelectorAll("[data-en-html]").forEach((e) => { e.innerHTML = e.dataset.enHtml; });
    document.querySelectorAll("[data-en-placeholder]").forEach((e) => { e.placeholder = e.dataset.enPlaceholder; });
    document.querySelectorAll("[data-en-aria]").forEach((e) => { e.setAttribute("aria-label", e.dataset.enAria); });
    document.querySelectorAll("[data-en-title]").forEach((e) => { e.title = e.dataset.enTitle; });
  }
  // Lien vers l'autre langue (sans recharger la carte en cours, gardée dans le hash).
  const lien = document.getElementById("autre-langue");
  if (lien) {
    lien.textContent = tr("English", "Français");
    lien.lang = tr("en", "fr");
    lien.href = `?lang=${tr("en", "fr")}${location.hash}`;
    lien.addEventListener("click", () => { lien.href = `?lang=${tr("en", "fr")}${location.hash}`; });
  }
}

traduirePage();
