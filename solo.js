"use strict";
// Mode solo : placer 10 chansons sur sa ligne du temps avec le moins d'erreurs possible.
// Utilise l'état et le lecteur de jouer.js (etat, lire, pause, appareilCible, ficheCarte, log).

const OBJECTIF = 10;
const CLE_RECORD = "cdl.solo.record";
const solo = { pioche: [], ligne: [], courante: null, places: 0, erreurs: 0, phase: "attente" };

const anneeNum = (c) => parseInt(c.annee, 10);

function melanger(liste) {
  const a = liste.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function nouvellePartie() {
  // Seules les chansons dont l'année d'écriture est connue sont jouables en solo.
  const jouables = etat.cartes.filter((c) => c.annee_source === "composition" && Number.isFinite(anneeNum(c)));
  if (jouables.length < OBJECTIF + 1) { log(tr("Pas assez de cartes avec une année d'écriture pour jouer en solo.", "Not enough cards with a writing year to play solo."), "erreur"); return; }
  log(tr(`Solo : ${jouables.length} chansons jouables (année d'écriture connue).`, `Solo: ${jouables.length} playable songs (writing year known).`));
  solo.pioche = melanger(jouables);
  solo.ligne = [solo.pioche.pop()]; // carte de départ, révélée
  solo.places = 0;
  solo.erreurs = 0;
  solo.dernier = null;
  solo.nouveauRecord = false;
  solo.refus = 0;
  $("#solo-jeu").hidden = false;
  log(tr("Solo : nouvelle partie.", "Solo: new game."));
  suivante();
}

async function suivante() {
  if (!solo.pioche.length) { fin(tr("Plus de cartes dans la pioche.", "No more cards in the draw pile.")); return; }
  solo.courante = solo.pioche.pop();
  solo.phase = "ecoute";
  etat.idCourant = solo.courante.id;
  etat.joue = false; disques(false);
  afficherSolo();
  if (appareilCible()) await lancerSolo(); // le clic sur le bouton vaut geste utilisateur
}

// Si Spotify refuse ce titre, on le retire de la partie sans le compter comme erreur.
// Au-delà de 3 refus d'affilée, le problème vient du lecteur, pas des titres : on s'arrête.
async function lancerSolo() {
  const res = await lire();
  if (res !== "titre") { if (res === true) solo.refus = 0; return; }
  const c = solo.courante;
  solo.refus = (solo.refus || 0) + 1;
  if (solo.refus >= 3) {
    afficherMessage(tr("Spotify refuse plusieurs titres d'affilée : vérifiez le lecteur dans les Réglages, puis touchez « Lire ».",
      "Spotify refuses several tracks in a row: check the player in Settings, then tap \"Play\"."));
    return;
  }
  await suivante();
  // Après suivante() : une lecture réussie efface le message.
  afficherMessage(tr(`La carte n° ${c.num} ne peut pas être lue sur Spotify : elle est mise de côté, sans pénalité.`,
    `Card No. ${c.num} cannot be played on Spotify: it is set aside, with no penalty.`));
}

// Position correcte : toute place où l'année est comprise entre ses voisines (égalités acceptées).
function placeCorrecte(i, annee) {
  const avant = i > 0 ? anneeNum(solo.ligne[i - 1]) : -Infinity;
  const apres = i < solo.ligne.length ? anneeNum(solo.ligne[i]) : Infinity;
  return avant <= annee && annee <= apres;
}

function placer(i) {
  if (solo.phase !== "ecoute") return;
  const c = solo.courante;
  const y = anneeNum(c);
  const juste = placeCorrecte(i, y);
  if (juste) {
    solo.ligne.splice(i, 0, c);
    solo.places++;
  } else {
    solo.erreurs++;
  }
  log(tr(`Solo : carte n° ${c.num} ${juste ? "bien placée" : "mal placée"} (${solo.places}/${OBJECTIF}, ${solo.erreurs} erreur(s)).`,
    `Solo: card No. ${c.num} ${juste ? "right place" : "wrong place"} (${solo.places}/${OBJECTIF}, ${solo.erreurs} mistake(s)).`));
  solo.phase = "resultat";
  solo.dernier = { juste, carte: c };
  if (solo.places >= OBJECTIF) fin();
  else afficherSolo();
}

function fin(raison) {
  solo.phase = "fini";
  const record = parseInt(localStorage.getItem(CLE_RECORD) || "", 10);
  solo.nouveauRecord = solo.places >= OBJECTIF && (!Number.isFinite(record) || solo.erreurs < record);
  if (solo.nouveauRecord) localStorage.setItem(CLE_RECORD, String(solo.erreurs));
  solo.raison = raison;
  afficherSolo();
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

function afficherSolo() {
  const record = localStorage.getItem(CLE_RECORD);
  const case_ = (valeur, nom) => el("div", {}, el("b", {}, String(valeur)), el("span", {}, nom));
  $("#solo-score").replaceChildren(...(solo.phase === "attente"
    ? (record !== null ? [case_(record, tr("erreurs (record)", "mistakes (record)"))] : [])
    : [case_(`${solo.places}/${OBJECTIF}`, tr("placées", "placed")),
       case_(solo.erreurs, tr(solo.erreurs > 1 ? "erreurs" : "erreur", solo.erreurs === 1 ? "mistake" : "mistakes")),
       ...(record !== null ? [case_(record, "record")] : [])]));
  $("#solo-nouvelle").textContent = solo.phase === "attente" ? tr("Nouvelle partie", "New game") : tr("Recommencer", "Start again");

  const ecoute = solo.phase === "ecoute";
  $("#solo-mystere").hidden = !ecoute;
  $("#solo-tardive").hidden = !(ecoute && solo.courante?.version_tardive);
  $("#solo-aide").textContent = appareilCible()
    ? tr("Touchez « Placer ici » à l'endroit où cette chanson se situe dans le temps.", "Tap \"Place here\" where this song belongs in time.")
    : tr("Ouvrez les Réglages pour vous connecter et choisir où jouer le son.", "Open Settings to log in and choose where to play the sound.");

  // Résultat de la dernière carte, avec son histoire.
  const res = $("#solo-resultat");
  res.replaceChildren();
  if ((solo.phase === "resultat" || solo.phase === "fini") && solo.dernier) {
    const { juste, carte } = solo.dernier;
    res.append(el("div", { class: juste ? "verdict juste" : "verdict faux" },
      juste ? tr("Bien placée !", "Right place!") : tr(`Raté : elle date de ${carte.annee}.`, `Missed: it dates from ${carte.annee}.`)));
    if (!juste) res.append(el("p", { class: "etat" }, tr("La carte est défaussée.", "The card is discarded.")));
    res.append(ficheCarte(carte));
  }
  if (solo.phase === "fini") {
    const gagne = solo.places >= OBJECTIF;
    res.prepend(el("div", { class: "verdict fin" },
      gagne ? tr(`Partie terminée : 10 chansons classées avec ${solo.erreurs} erreur${solo.erreurs > 1 ? "s" : ""}.`, `Game over: 10 songs placed with ${solo.erreurs} mistake${solo.erreurs === 1 ? "" : "s"}.`)
        : solo.raison || tr("Partie terminée.", "Game over."),
      solo.nouveauRecord ? el("div", {}, tr("Nouveau record !", "New record!")) : null));
  }
  res.hidden = !res.childNodes.length;
  $("#solo-suivante").hidden = solo.phase !== "resultat";

  // Ligne du temps, du plus ancien au plus récent, avec les emplacements possibles.
  const ol = $("#solo-ligne");
  ol.replaceChildren();
  const fente = (i) => el("li", { class: "fente" },
    el("button", { type: "button", class: "secondaire", onclick: () => placer(i) }, tr("Placer ici", "Place here")));
  solo.ligne.forEach((c, i) => {
    if (ecoute) ol.append(fente(i));
    const nouveau = solo.dernier?.juste && solo.dernier.carte === c && solo.phase !== "ecoute";
    ol.append(el("li", { class: "jalon" + (nouveau ? " nouveau" : "") },
      el("span", { class: "annee-jalon" }, c.annee),
      el("span", { class: "titre-jalon" }, `${c.titre} — ${c.artistes}`)));
  });
  if (ecoute) ol.append(fente(solo.ligne.length));
  soloMajBoutons();
}

function soloMajBoutons() {
  const pret = !!appareilCible() && solo.phase === "ecoute";
  $("#solo-lecture").disabled = !pret;
}

$("#solo-nouvelle").addEventListener("click", nouvellePartie);
$("#solo-suivante").addEventListener("click", suivante);
$("#solo-lecture").addEventListener("click", async () => {
  await synchroniserEtat();
  if (etat.joue) pause(); else lancerSolo();
});
afficherSolo();
