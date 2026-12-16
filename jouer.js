"use strict";
// Lecture à l'aveugle via Spotify : flux PKCE (aucun secret), Web Playback SDK
// ou contrôle d'un appareil Spotify Connect. Le titre joué n'est jamais
// affiché ni journalisé tant que l'on n'a pas cliqué sur « Révéler ».

const $ = (s) => document.querySelector(s);
const SCOPES = "streaming user-read-email user-read-private user-read-playback-state user-modify-playback-state";
const REDIRECT_URI = location.origin + location.pathname;
const API = "https://api.spotify.com/v1";
// Origine d'un choix de carte (codes internes) et libellés du journal.
const ORIGINES = { lien: tr("lien", "link"), hasard: tr("hasard", "random"), saisie: tr("saisie", "typed"), "QR code": "QR code" };
const CLE = { client: "cdl.client_id", jeton: "cdl.jeton", verif: "cdl.pkce", carte: "cdl.carte_en_attente" };

const etat = { cartes: [], idCourant: null, player: null, deviceSdk: null, flux: null, joue: false, connecte: false };

// ---------- Journal ----------
// Le journal détaillé n'est affiché qu'avec ?debug (mémorisé ; ?debug=0 le masque).
// Les erreurs apparaissent toujours dans un message visible en haut de la page.
(() => {
  const p = new URLSearchParams(location.search);
  if (p.has("debug")) {
    if (p.get("debug") === "0") localStorage.removeItem("cdl.debug"); else localStorage.setItem("cdl.debug", "1");
  }
  const bloc = $("#bloc-journal");
  if (bloc) bloc.hidden = localStorage.getItem("cdl.debug") !== "1";
})();

function log(msg, niveau = "info") {
  const t = new Date().toLocaleTimeString(tr("fr-FR", "en-GB"));
  const j = $("#journal");
  j.textContent += `[${t}] ${niveau === "erreur" ? tr("ERREUR ", "ERROR ") : ""}${msg}\n`;
  j.scrollTop = j.scrollHeight;
  (niveau === "erreur" ? console.error : console.log)(msg);
  if (niveau === "erreur") afficherMessage(msg);
}

function afficherMessage(texte) {
  if (!$("#message")) return; // ancienne page encore en cache
  $("#message-texte").textContent = texte;
  $("#message").hidden = !texte;
}

// ---------- PKCE ----------
const b64url = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
function aleatoire(n) {
  const a = new Uint8Array(n); crypto.getRandomValues(a);
  return Array.from(a, (x) => "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"[x % 62]).join("");
}
const clientId = () => (window.SPOTIFY_CLIENT_ID || localStorage.getItem(CLE.client) || "").trim();

async function connexion() {
  const id = window.SPOTIFY_CLIENT_ID || $("#client-id").value.trim();
  if (!/^[0-9a-f]{32}$/i.test(id)) { log(tr("Client ID invalide (32 caractères hexadécimaux attendus).", "Invalid Client ID (32 hexadecimal characters expected)."), "erreur"); return; }
  localStorage.setItem(CLE.client, id);
  const verif = aleatoire(64);
  const defi = b64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verif)));
  const st = aleatoire(16);
  sessionStorage.setItem(CLE.verif, JSON.stringify({ verif, st }));
  if (etat.idCourant) sessionStorage.setItem(CLE.carte, etat.idCourant);
  const p = new URLSearchParams({
    response_type: "code", client_id: id, scope: SCOPES, redirect_uri: REDIRECT_URI,
    code_challenge_method: "S256", code_challenge: defi, state: st,
  });
  location.assign("https://accounts.spotify.com/authorize?" + p);
}

async function demanderJeton(corps) {
  const r = await fetch("https://accounts.spotify.com/api/token", {
    method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ client_id: clientId(), ...corps }),
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`${tr("jeton refusé", "token refused")} (${r.status}) ${d.error || ""} ${d.error_description || ""}`);
  const ancien = JSON.parse(localStorage.getItem(CLE.jeton) || "{}");
  const j = { acces: d.access_token, rafraichir: d.refresh_token || ancien.rafraichir, expire: Date.now() + (d.expires_in - 60) * 1000 };
  localStorage.setItem(CLE.jeton, JSON.stringify(j));
  return j;
}

async function retourAutorisation() {
  const p = new URLSearchParams(location.search);
  if (!p.has("code") && !p.has("error")) return;
  const attendu = JSON.parse(sessionStorage.getItem(CLE.verif) || "{}");
  history.replaceState(null, "", location.pathname + location.hash);
  if (p.has("error")) { log(tr(`Autorisation refusée par Spotify : ${p.get("error")}`, `Authorisation refused by Spotify: ${p.get("error")}`), "erreur"); return; }
  if (p.get("state") !== attendu.st) { log(tr("Paramètre state incohérent : connexion ignorée.", "Inconsistent state parameter: login ignored."), "erreur"); return; }
  try {
    await demanderJeton({ grant_type: "authorization_code", code: p.get("code"), redirect_uri: REDIRECT_URI, code_verifier: attendu.verif });
    log(tr("Connexion réussie (jeton PKCE obtenu).", "Login successful (PKCE token obtained)."));
  } catch (e) { log(e.message, "erreur"); }
  sessionStorage.removeItem(CLE.verif);
}

async function jeton() {
  const j = JSON.parse(localStorage.getItem(CLE.jeton) || "null");
  if (!j) return null;
  if (Date.now() < j.expire) return j.acces;
  if (!j.rafraichir) return null;
  try { return (await demanderJeton({ grant_type: "refresh_token", refresh_token: j.rafraichir })).acces; }
  catch (e) { log(e.message, "erreur"); localStorage.removeItem(CLE.jeton); return null; }
}

async function api(methode, chemin, corps) {
  const t = await jeton();
  if (!t) throw new Error(tr("non connecté", "not connected"));
  const r = await fetch(API + chemin, {
    method: methode,
    headers: { Authorization: "Bearer " + t, ...(corps ? { "Content-Type": "application/json" } : {}) },
    body: corps ? JSON.stringify(corps) : undefined,
  });
  if (r.status === 204) return null;
  const d = await r.json().catch(() => null);
  if (!r.ok) {
    const e = new Error(`${methode} ${chemin.split("?")[0]} → ${r.status} ${d?.error?.message || ""} ${d?.error?.reason || ""}`.trim());
    e.statut = r.status; e.raison = d?.error?.reason || ""; e.detail = d?.error?.message || ""; throw e;
  }
  return d;
}

// ---------- Lecteur ----------
const mode = () => document.querySelector("input[name=mode]:checked").value;
const mobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

function chargerSdk() {
  if (etat.player || document.getElementById("sdk-spotify")) return;
  if (mobile) log(tr("Navigateur mobile : Spotify ne prend pas en charge le Web Playback SDK sur mobile. Utiliser le mode « appareil Spotify ».",
    "Mobile browser: Spotify does not support the Web Playback SDK on mobile. Use the \"Spotify device\" mode."));
  window.onSpotifyWebPlaybackSDKReady = () => {
    log(tr("SDK chargé, création du lecteur…", "SDK loaded, creating the player…"));
    const player = new Spotify.Player({ name: "Charivari (test)", getOAuthToken: (cb) => jeton().then(cb), volume: 0.8 });
    etat.player = player;
    player.addListener("ready", ({ device_id }) => {
      // Le SDK se reconnecte à chaque renouvellement du jeton (toutes les heures) :
      // on ne journalise que le premier « prêt » ou un changement d'appareil.
      if (etat.deviceSdk !== device_id) log(tr(`Lecteur prêt (appareil ${device_id.slice(0, 6)}…).`, `Player ready (device ${device_id.slice(0, 6)}…).`));
      etat.deviceSdk = device_id;
      $("#etat-lecteur").textContent = tr("Lecteur du navigateur prêt.", "Browser player ready.");
      majBoutons();
    });
    player.addListener("not_ready", () => { etat.deviceSdk = null; log(tr("Lecteur hors ligne.", "Player offline."), "erreur"); majBoutons(); });
    player.addListener("initialization_error", ({ message }) => log(tr(`initialization_error : ${message} (navigateur non pris en charge ?)`, `initialization_error: ${message} (unsupported browser?)`), "erreur"));
    player.addListener("authentication_error", ({ message }) => log(tr(`authentication_error : ${message} (jeton ou portée « streaming » refusés ; en mode développement, le compte doit être ajouté à la liste des utilisateurs de l'application)`,
      `authentication_error: ${message} (token or "streaming" scope refused; in development mode, the account must be added to the app's user list)`), "erreur"));
    player.addListener("account_error", ({ message }) => log(tr(`account_error : ${message} (compte non Premium ?)`, `account_error: ${message} (not a Premium account?)`), "erreur"));
    player.addListener("playback_error", ({ message }) => log(tr(`playback_error : ${message}`, `playback_error: ${message}`), "erreur"));
    player.addListener("autoplay_failed", () => log(tr("Lecture automatique bloquée par le navigateur : recliquer sur « Lire ».", "Autoplay blocked by the browser: click \"Play\" again."), "erreur"));
    player.addListener("player_state_changed", (s) => {
      if (!s) return;
      // Volontairement aucune métadonnée du titre ici.
      etat.joue = !s.paused;
      disques(etat.joue);
      masquerMediaSession();
    });
    player.connect().then((ok) => log(ok ? tr("Connexion du lecteur demandée.", "Player connection requested.") : tr("player.connect() a échoué.", "player.connect() failed."), ok ? "info" : "erreur"));
  };
  const s = document.createElement("script");
  s.id = "sdk-spotify"; s.src = "https://sdk.scdn.co/spotify-player.js";
  s.onerror = () => log(tr("Impossible de charger sdk.scdn.co (réseau ou bloqueur).", "Could not load sdk.scdn.co (network or blocker)."), "erreur");
  document.head.append(s);
}

// Les contrôles multimédias du système (écran verrouillé, notification)
// peuvent afficher le titre : on remplace les métadonnées et on le signale.
function masquerMediaSession() {
  if (!("mediaSession" in navigator) || typeof MediaMetadata === "undefined") return;
  const m = navigator.mediaSession.metadata;
  const mystere = tr("Chanson mystère", "Mystery song");
  if (m && m.title && m.title !== mystere) log(tr("Le navigateur exposait des métadonnées du titre aux contrôles système : remplacées.", "The browser was exposing track metadata to the system controls: replaced."));
  if (!m || m.title !== mystere) navigator.mediaSession.metadata = new MediaMetadata({ title: mystere, artist: "Charivari" });
}

async function listerAppareils() {
  try {
    const d = await api("GET", "/me/player/devices");
    const sel = $("#appareils");
    sel.replaceChildren(...d.devices.map((x) => new Option(`${x.name} (${x.type})${x.is_active ? tr(" — actif", " — active") : ""}`, x.id)));
    log(tr(`${d.devices.length} appareil(s) Spotify trouvé(s).${d.devices.length ? "" : " Ouvrir l'application Spotify sur le téléphone puis Actualiser."}`,
      `${d.devices.length} Spotify device(s) found.${d.devices.length ? "" : " Open the Spotify app on the phone, then Refresh."}`));
  } catch (e) { log(e.message, "erreur"); }
  majBoutons();
}

function appareilCible() {
  return mode() === "sdk" ? etat.deviceSdk : $("#appareils").value || null;
}

// 403 « Restriction violated » : Spotify refuse ce titre précis (indisponible dans le pays,
// retiré, etc.) ou une commande sans effet (pause d'un lecteur déjà arrêté).
const restriction = (e) => e.statut === 403 && /restriction/i.test(e.detail + " " + e.raison);

// Renvoie true si la lecture a démarré, "titre" si Spotify refuse ce titre, false sinon.
async function lire() {
  const device = appareilCible();
  if (!device || !etat.idCourant) return false;
  if (etat.player && mode() === "sdk") await etat.player.activateElement(); // geste utilisateur requis
  const uri = "spotify:track:" + etat.idCourant;
  try {
    await api("PUT", `/me/player/play?device_id=${encodeURIComponent(device)}`, { uris: [uri] });
  } catch (e) {
    if (e.statut === 404) {
      log(tr("Appareil introuvable : transfert de la lecture puis nouvel essai.", "Device not found: transferring playback and retrying."));
      try {
        await api("PUT", "/me/player", { device_ids: [device], play: false });
        await new Promise((r) => setTimeout(r, 800));
        await api("PUT", `/me/player/play?device_id=${encodeURIComponent(device)}`, { uris: [uri] });
      } catch (e2) { log(e2.message, "erreur"); return false; }
    } else if (restriction(e)) {
      const c = etat.cartes.find((x) => x.id === etat.idCourant);
      log(e.message + tr(` (titre ${etat.idCourant}${c ? `, carte n° ${c.num}` : ""} refusé par Spotify : indisponible dans ce pays ou retiré)`,
        ` (track ${etat.idCourant}${c ? `, card No. ${c.num}` : ""} refused by Spotify: unavailable in this country or removed)`), "erreur");
      return "titre";
    } else {
      log(e.message + (e.statut === 403 ? tr(" (403 : compte non Premium, ou utilisateur absent de la liste du mode développement)", " (403: not a Premium account, or user missing from the development-mode list)") : ""), "erreur");
      return false;
    }
  }
  etat.joue = true;
  disques(true);
  afficherMessage("");
  log(tr("Lecture lancée.", "Playback started."));
  setTimeout(masquerMediaSession, 1500);
  return true;
}

async function pause() {
  try {
    if (etat.player && mode() === "sdk") await etat.player.pause();
    else await api("PUT", `/me/player/pause?device_id=${encodeURIComponent(appareilCible() || "")}`);
    etat.joue = false; disques(false);
  } catch (e) {
    // Lecteur déjà arrêté (chanson terminée sur l'appareil Spotify) : Spotify répond 403.
    if (restriction(e)) { log(tr("Pause ignorée : le lecteur était déjà arrêté.", "Pause ignored: the player was already stopped.")); etat.joue = false; disques(false); }
    else log(e.message, "erreur");
  }
}

// En mode appareil Spotify, aucun événement ne signale la fin d'une chanson :
// on relit l'état réel avant de choisir entre lecture et pause.
async function synchroniserEtat() {
  if (mode() === "sdk" || !etat.joue) return;
  try {
    const p = await api("GET", "/me/player");
    if (!p || !p.is_playing) { etat.joue = false; disques(false); }
  } catch { /* on garde l'état connu */ }
}

function disques(tourne) {
  document.querySelectorAll(".disque").forEach((d) => d.classList.toggle("tourne", tourne));
  ["#lecture", "#solo-lecture"].forEach((s) => { $(s).textContent = tourne ? "Pause" : tr("Lire", "Play"); });
}

// Un seul bouton : lance la carte courante ou la met en pause.
async function lecturePause() { await synchroniserEtat(); return etat.joue ? pause() : lire(); }

// ---------- Choix de la carte ----------
function extraireId(texte) {
  const t = (texte || "").trim();
  const m = t.match(/track[/:]([A-Za-z0-9]{22})/) || t.match(/#([A-Za-z0-9]{22})$/) || t.match(/^([A-Za-z0-9]{22})$/);
  return m ? m[1] : null;
}

function choisir(id, origine) {
  if (!id) { log(tr(`Contenu non reconnu (${ORIGINES[origine]}) : un lien ou une URI de titre Spotify est attendu.`, `Unrecognised content (${ORIGINES[origine]}): a Spotify track link or URI is expected.`), "erreur"); return; }
  if (etat.joue && id !== etat.idCourant) { etat.joue = false; disques(false); }
  etat.idCourant = id;
  const c = etat.cartes.find((x) => x.id === id);
  $("#etat-carte").textContent = c ? tr(`Carte n° ${c.num}`, `Card No. ${c.num}`) : tr("Titre hors jeu", "Track not in the game");
  $("#revelation").classList.add("cache");
  $("#revelation").replaceChildren();
  $("#tardive").hidden = !(c && c.version_tardive);
  history.replaceState(null, "", location.pathname + "#" + id);
  log(tr(`Carte choisie (${ORIGINES[origine]})${c ? ` : n° ${c.num}` : ""}.`, `Card chosen (${ORIGINES[origine]})${c ? `: No. ${c.num}` : ""}.`));
  majBoutons();
  // Scan, hasard ou saisie : la lecture démarre tout de suite.
  if (origine !== "lien") {
    if (appareilCible()) lire();
    else afficherMessage(tr("Carte prête, mais aucun lecteur : ouvrez les Réglages pour vous connecter et choisir où jouer le son.",
      "Card ready, but no player: open Settings to log in and choose where to play the sound."));
  }
}

// Fiche d'une carte révélée : année, titre, artiste, puis l'histoire de la chanson.
function ficheCarte(c) {
  const f = document.createElement("div");
  f.className = "fiche";
  const ajout = (tag, txt, cls, parent = f) => { const n = document.createElement(tag); n.textContent = txt; if (cls) n.className = cls; parent.append(n); return n; };
  ajout("div", (c.annee || "?") + (c.annee_incertaine ? ANNEE_INCERTAINE : ""), "annee");
  if (c.annee_source !== "composition") ajout("div", tr("date d'album, à vérifier", "album date, to be checked"), "alerte");
  // lang="el" : en grec, la mise en capitales doit retirer les accents.
  ajout("div", c.titre, "titre").lang = /[\u0370-\u03ff\u1f00-\u1fff]/.test(c.titre || "") ? "el" : "";
  if (c.titre_translit || c.titre_traduit) ajout("div", [c.titre_translit, c.titre_traduit && GUILLEMETS(c.titre_traduit)].filter(Boolean).join(" · "), "traduction");
  f.append(blocPersonnes(c));
  f.append(blocBonus(c));
  if (c.contexte) ajout("p", c.contexte);
  const causes = blocCauses(c);
  ajout("span", tr(`n° ${c.num}`, `No. ${c.num}`), "num-carte", causes);
  f.append(causes);
  if (c.histoire && c.histoire.length) {
    const d = document.createElement("details");
    d.className = "histoire"; d.open = true;
    ajout("summary", tr("Pourquoi c'est une chanson de lutte", "Why it is a protest song"), null, d);
    c.histoire.forEach((para) => ajout("p", para, null, d));
    if (c.histoire_statut !== "vérifié") ajout("p", tr("Texte provisoire, en cours de vérification.", "Provisional text, being checked."), "alerte-texte", d);
    f.append(d);
  }
  return f;
}

async function reveler() {
  const c = etat.cartes.find((x) => x.id === etat.idCourant);
  const r = $("#revelation");
  r.replaceChildren();
  const ajout = (tag, txt, cls) => { const n = document.createElement(tag); n.textContent = txt; if (cls) n.className = cls; r.append(n); };
  if (c) {
    r.append(ficheCarte(c));
  } else {
    try {
      const t = await api("GET", "/tracks/" + etat.idCourant);
      r.append(ficheCarte({ annee: (t.album?.release_date || "?").slice(0, 4), annee_source: "album", titre: t.name,
        artistes: t.artists.map((a) => a.name).join(", "), num: "—" }));
    } catch (e) { ajout("div", tr("Titre absent du jeu et informations Spotify indisponibles.", "Track not in the game and Spotify information unavailable.")); log(e.message, "erreur"); }
  }
  r.classList.remove("cache");
  r.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function scanner() {
  if (etat.flux) return arreterScan();
  const video = $("#video");
  try {
    etat.flux = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
  } catch (e) { log(tr(`Caméra indisponible : ${e.message} (HTTPS requis, autoriser la caméra).`, `Camera unavailable: ${e.message} (HTTPS required, allow the camera).`), "erreur"); return; }
  video.srcObject = etat.flux; video.classList.remove("cache"); await video.play();
  $("#scanner").textContent = tr("Arrêter le scan", "Stop scanning");
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const detecteur = "BarcodeDetector" in window ? new BarcodeDetector({ formats: ["qr_code"] }) : null;
  const boucle = async () => {
    if (!etat.flux) return;
    if (video.readyState >= 2) {
      let texte = null;
      if (detecteur) {
        try { texte = (await detecteur.detect(video))[0]?.rawValue || null; } catch { /* repli sur jsQR */ }
      }
      if (!texte) {
        canvas.width = video.videoWidth; canvas.height = video.videoHeight;
        ctx.drawImage(video, 0, 0);
        const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
        texte = jsQR(img.data, img.width, img.height, { inversionAttempts: "dontInvert" })?.data || null;
      }
      if (texte) { arreterScan(); choisir(extraireId(texte), "QR code"); return; }
    }
    requestAnimationFrame(boucle);
  };
  requestAnimationFrame(boucle);
}

function arreterScan() {
  etat.flux?.getTracks().forEach((t) => t.stop());
  etat.flux = null;
  $("#video").classList.add("cache");
  $("#scanner").textContent = tr("Scanner une carte", "Scan a card");
}

// ---------- Interface ----------
function majBoutons() {
  const pret = !!appareilCible() && !!etat.idCourant;
  $("#lecture").disabled = !pret;
  $("#reveler").disabled = !etat.idCourant;
  majBarre();
  if (typeof soloMajBoutons === "function") soloMajBoutons();
}

// Barre d'état : connexion et appareil. Les réglages restent ouverts tant que le jeu n'est pas prêt.
function majBarre() {
  if (!$("#barre")) return; // ancienne page encore en cache
  const appareil = appareilCible();
  let texte;
  if (!etat.connecte) texte = tr("Non connecté à Spotify.", "Not connected to Spotify.");
  else if (!appareil) texte = mode() === "sdk" ? tr("Connecté. Préparation du lecteur…", "Connected. Preparing the player…") : tr("Connecté. Choisissez un appareil Spotify.", "Connected. Choose a Spotify device.");
  else texte = tr("Prêt. Son : ", "Ready. Sound: ") + (mode() === "sdk" ? tr("ce navigateur", "this browser") : ($("#appareils").selectedOptions[0]?.textContent || tr("appareil Spotify", "Spotify device")));
  $("#resume").textContent = texte;
  $("#barre").classList.toggle("pret", !!appareil && etat.connecte);
  const pret = !!appareil && etat.connecte;
  if (pret !== etat.pretAvant) { $("#reglages").open = !pret; etat.pretAvant = pret; }
}

async function majConnexion() {
  const t = await jeton();
  etat.connecte = !!t;
  if ($("#note-redirection")) $("#note-redirection").hidden = !!t;
  majBarre();
  $("#connexion").classList.toggle("cache", !!t);
  $("#deconnexion").classList.toggle("cache", !t);
  $("#ligne-client").classList.toggle("cache", !!window.SPOTIFY_CLIENT_ID || !!t);
  if (!t) { $("#etat-connexion").textContent = tr("Non connecté.", "Not connected."); return; }
  try {
    const moi = await api("GET", "/me");
    const produit = moi.product ? tr(`compte ${moi.product}`, `${moi.product} account`) : tr("type de compte non communiqué", "account type not disclosed");
    $("#etat-connexion").textContent = tr(`Connecté (${produit}).`, `Connected (${produit}).`);
    log(tr(`Profil lu : ${produit}, pays ${moi.country || "non communiqué"}.`, `Profile read: ${produit}, country ${moi.country || "not disclosed"}.`));
    if (moi.product && moi.product !== "premium") log(tr("Le compte n'est pas Premium : la lecture sera refusée.", "The account is not Premium: playback will be refused."), "erreur");
  } catch (e) {
    $("#etat-connexion").textContent = tr("Connecté, mais profil illisible.", "Connected, but the profile could not be read.");
    log(e.message + (e.statut === 403 ? tr(" (403 : en mode développement, ajouter ce compte dans « User Management » du tableau de bord)", " (403: in development mode, add this account under \"User Management\" in the dashboard)") : ""), "erreur");
  }
  if (mode() === "sdk") chargerSdk(); else listerAppareils();
}

async function demarrer() {
  $("#uri-redirection").textContent = REDIRECT_URI;
  $("#client-id").value = localStorage.getItem(CLE.client) || "";
  log(tr(`Page chargée. Navigateur ${mobile ? "mobile" : "de bureau"}, contexte ${isSecureContext ? "sécurisé" : "NON sécurisé (HTTPS ou 127.0.0.1 requis)"}.`,
    `Page loaded. ${mobile ? "Mobile" : "Desktop"} browser, ${isSecureContext ? "secure" : "NOT secure (HTTPS or 127.0.0.1 required)"} context.`));
  try { etat.cartes = await (await fetch(FICHIER_CARTES)).json(); log(tr(`${etat.cartes.length} cartes chargées.`, `${etat.cartes.length} cards loaded.`)); }
  catch { log(tr(`${FICHIER_CARTES} introuvable : seuls les liens collés ou scannés fonctionneront.`, `${FICHIER_CARTES} not found: only pasted or scanned links will work.`), "erreur"); }

  await retourAutorisation();
  const enAttente = sessionStorage.getItem(CLE.carte);
  sessionStorage.removeItem(CLE.carte);
  const depuisHash = extraireId(location.hash) || enAttente;
  if (depuisHash) choisir(depuisHash, "lien");
  if (mobile) document.querySelector("input[value=connect]").checked = true;
  $("#ligne-appareils").hidden = mode() !== "connect";

  $("#connexion").addEventListener("click", connexion);
  $("#deconnexion").addEventListener("click", () => {
    localStorage.removeItem(CLE.jeton); etat.player?.disconnect(); etat.player = null; etat.deviceSdk = null;
    log(tr("Déconnecté.", "Logged out.")); majConnexion(); majBoutons();
  });
  document.querySelectorAll("input[name=mode]").forEach((r) => r.addEventListener("change", async () => {
    $("#ligne-appareils").hidden = mode() !== "connect";
    if (await jeton()) { if (mode() === "sdk") chargerSdk(); else listerAppareils(); }
    majBoutons();
  }));
  $("#appareils").addEventListener("change", majBoutons);
  document.querySelectorAll("input[name=jeu]").forEach((r) => r.addEventListener("change", () => {
    const solo = document.querySelector("input[name=jeu]:checked").value === "solo";
    $("#partie-cartes").hidden = solo;
    $("#partie-solo").hidden = !solo;
    if (solo) arreterScan();
    if (etat.joue) pause();
  }));
  $("#rafraichir-appareils").addEventListener("click", listerAppareils);
  $("#scanner").addEventListener("click", scanner);
  $("#hasard").addEventListener("click", () => {
    if (!etat.cartes.length) return;
    choisir(etat.cartes[Math.floor(Math.random() * etat.cartes.length)].id, "hasard");
  });
  $("#valider").addEventListener("click", () => choisir(extraireId($("#saisie").value), "saisie"));
  $("#saisie").addEventListener("keydown", (e) => { if (e.key === "Enter") $("#valider").click(); });
  $("#lecture").addEventListener("click", lecturePause);
  $("#ouvrir-reglages")?.addEventListener("click", () => {
    const r = $("#reglages"); r.open = !r.open;
    if (r.open) r.scrollIntoView({ behavior: "smooth", block: "start" });
  });
  $("#fermer-message")?.addEventListener("click", () => afficherMessage(""));
  $("#reveler").addEventListener("click", reveler);
  $("#copier-journal").addEventListener("click", () => navigator.clipboard.writeText($("#journal").textContent).then(() => log(tr("Journal copié.", "Log copied."))));
  window.addEventListener("hashchange", () => { const id = extraireId(location.hash); if (id && id !== etat.idCourant) choisir(id, "lien"); });

  await majConnexion();
  majBoutons();
}

demarrer();
