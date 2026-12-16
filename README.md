# Charivari

Jeu de cartes musical sur des chansons de lutte du monde entier : chaque carte porte au recto un QR code renvoyant à un titre Spotify. Au verso figurent l'année, le titre, l'interprète, le lieu, la langue et un court contexte. Les joueurs écoutent, devinent l'année et placent la carte sur leur ligne du temps.

Projet indépendant, sans lien avec aucun jeu commercial existant.

## Règles du jeu

- À son tour, un joueur écoute une chanson sans voir la carte, puis la place sur sa ligne du temps : avant, entre ou après ses cartes. On classe l'**année d'écriture**, pas celle de l'enregistrement.
- Si elle est bien placée, il garde la carte ; sinon, elle est défaussée.
- **Point bonus** : le joueur trouve à la fois la **langue** et le **lieu** de la chanson. On ne demande ni l'artiste ni le titre, car beaucoup de ces chansons sont peu connues.
- Le lieu est souple : la carte indique l'unité territoriale la plus pertinente (Catalogne, Pays basque, Congo belge, Empire russe…) et, en dessous, le pays actuel (Espagne, RD Congo…). Les deux réponses sont acceptées.
- **Première partie** : pour une première partie ou une découverte, ne garder que les 50 cartes marquées d'une étoile (coin noir côté QR, et à côté du numéro au verso). Elles couvrent 1790 à 2025 et 27 langues.

## Cartes règles

Trois cartes règles recto verso (6 faces : le but, un tour, l'année, le point bonus, les jetons, pour commencer), au format des cartes du jeu (90 × 90 mm, fond perdu 2 mm, texte dans la zone utile de 84 × 84 mm). Le texte est dans `data/regles.md`, à éditer à la main : une section `##` par face, les faces vont par deux (recto puis verso). Une ligne commençant par `? ` est une règle **à décider**, imprimée dans un encadré pointillé : ne pas envoyer à l'impression tant qu'il en reste.

```bash
python3 outils/regles.py            # sortie/regles.html et sortie/regles.pdf (planche SRA3, même gabarit que les cartes)
python3 outils/regles.py --reperes  # épreuve avec coupe et zone utile
```

La dernière face porte un QR code vers la page Jouer du site (`{qr}` dans `data/regles.md`). Adresse par défaut : `https://francoquecigrue.github.io/chansons-de-lutte/jouer.html` (GitHub Pages) ; autre adresse : `--site https://…/`.

## Contenu

| Fichier | Rôle |
|---|---|
| `data/source/Chansons_de_luttes_2.csv` | Export Spotify corrigé, **copie à l'identique, ne jamais modifier**. |
| `data/chansons.csv` | Fichier de travail, **à éditer à la main** (voir plus bas). |
| `outils/nettoyer.py` | Produit `data/chansons.csv` depuis la source (refuse d'écraser sans `--force`). |
| `outils/cartes.py` | Génère `qr/*.svg`, `sortie/png/*.png` (300 dpi), `cartes.json` et `sortie/cartes.pdf`. |
| `index.html`, `app.js` | Site : liste des cartes, révélation, filtres par pays, cause et langue. |
| `jouer.html`, `jouer.js`, `config.js` | Lecture à l'aveugle (Web Playback SDK ou appareil Spotify Connect). |
| `langue.js` | Langue du site (français ou anglais, `?lang=en`). |
| `data/regles.md`, `data/regles-en.md` | Texte des cartes règles (français, anglais). |
| `solo.js` | Mode solo de `jouer.html` : classer 10 chansons sur sa ligne du temps. |
| `data/histoires.md` | Histoire de chaque chanson (pourquoi c'est une chanson de lutte), **à éditer à la main**. |
| `vendor/jsQR.js` | Lecture des QR codes par la caméra (licence Apache 2.0, `vendor/jsQR-LICENSE.txt`). |

## Le fichier de travail `data/chansons.csv`

Colonnes :

- `id`, `uri`, `isrc`, `titre_spotify`, `album`, `date_album`, `annee_album`, `explicite`, `duree_s`, `label` : métadonnées Spotify. Pour un nouveau titre, saisir seulement `id` et `uri` puis lancer `outils/spotify.py` (voir « Ajouter des titres »).
- `ligne_source` : ordre des cartes (numéro de ligne dans le CSV d'origine ; 200 et plus pour les titres ajoutés hors playlist).
- `titre_carte` : titre imprimé, dans la langue et l'écriture d'origine (arabe, cyrillique, hébreu…).
- `titre_translit` : translittération en alphabet latin, imprimée sous le titre avant la traduction. Vide si inutile.
- `titre_traduit` : traduction du titre, imprimée en petit sous le titre original. Vide (ou identique au titre) = rien d'affiché. Propositions à relire.
- `artistes` : interprètes, séparés par des virgules. À raccourcir si besoin (ex. « 11'30 contre les lois racistes »).
- `auteurs` : auteurs du texte (et de la musique si utile). Affichés seulement pour les versions tardives (voir plus bas). Pré-remplis depuis les histoires pour une quarantaine de chansons, à vérifier.
- `annee_composition` : année d'**écriture** de la chanson. C'est l'année imprimée en grand et celle qu'on classe. Règle : l'année du **texte** le plus souvent possible (poème d'Aragon 1955 pour L'Affiche rouge, pas la musique de Ferré 1959). Une année incertaine s'écrit quand même (année la plus probable) avec `annee_incertaine` = `oui` : le verso affiche « 1975 ? ». Tant qu'elle est vide, la carte affiche l'année de l'album avec « date d'album, à vérifier », et elle est **exclue du mode solo**.
- `annee_enregistrement` : année d'enregistrement de *cette* version. Elle diffère souvent de `date_album`, qui peut être celle d'une compilation ou d'une réédition. Si elle diffère de l'année d'écriture (ou si la version est tardive), le verso donne les deux dates : « ✍ Écrite en X · auteurs » puis « 🎙 Interprétée en Y · interprètes » (« Interprétée plus tard » si Y est inconnue). C'est ce qui permet d'inclure des chansons antérieures à l'enregistrement (Ah ! ça ira, 1790).
- `version_tardive` : `oui`, `non` ou vide. Vide, elle est calculée : `oui` si l'enregistrement est postérieur d'au moins 20 ans à l'écriture. `oui` force le sablier quand l'année d'enregistrement est inconnue mais certainement tardive (chants du XVIIIe ou du XIXe siècle). Le sablier « Interprétation tardive » apparaît au recto des cartes et pendant l'écoute.
- Ces trois colonnes ont été **pré-remplies de mémoire** pour 58 et 56 chansons : à vérifier (voir `a_verifier`).
- `lieu`, `pays`, `langue`, `cause` : **propositions à relire**, pas des données vérifiées. Il s'agit du lieu de la lutte évoquée, pas de celui de l'interprète. `lieu` = unité territoriale la plus pertinente quand elle diffère du pays (région, pays disparu, ex. « Catalogne », « Congo belge », « URSS ») ; `pays` = pays **actuel**, imprimé en dessous (vide seulement pour « International » ou « Amérique latine »). Plusieurs causes séparées par `|`. Champ vide = inconnu. Au verso, chaque cause est remplacée par un pictogramme : correspondance dans `outils/causes.json`, fichiers dans `vendor/icones/` (Lucide, licence ISC ; `anarchie.svg` dessiné pour le projet). Une nouvelle cause sans pictogramme n'affiche rien.
- Style des cartes : direction « affiche » rouge et noir dans `outils/style-cartes.css` (ajouté après le CSS de base de `outils/cartes.py`). Polices Anton et Archivo Narrow (SIL OFL 1.1) dans `vendor/polices/`, intégrées au HTML. Pour les titres en grec, cyrillique, hébreu, arabe, bengali, télougou, chinois et coréen, `outils/polices.py` fabrique des polices de remplacement (Fira Sans Extra Condensed, Noto Sans ; OFL) dans `vendor/polices/ecritures/`, déclarées sous les noms Anton et Archivo Narrow avec un `unicode-range` : chaque écriture est composée dans une seule police. Relancer ce script après l'ajout d'un titre chinois ou coréen (cartes.py signale tout caractère non couvert). Les causes s'affichent avec leur pictogramme et leur nom.
- Drapeaux : `outils/drapeaux.json` associe un nom de pays ou de région à un fichier de `vendor/drapeaux/` (flag-icons, licence MIT). Pour un nouveau pays, ajouter la ligne et copier le SVG depuis le paquet npm `flag-icons` (`flags/4x3/<code>.svg`). Sans correspondance, la carte s'affiche sans drapeau. Les fichiers `hist-*.svg` (Congo belge, Empire russe, URSS, Bretagne, Occitanie, Asturies) et `corse.svg` sont les drapeaux officiels de Wikimedia Commons ; sources, auteurs et licences dans `vendor/drapeaux/SOURCES-wikimedia.md` (le drapeau breton est en CC BY-SA 4.0 et demande une mention de l'auteur).
- `contexte` : texte court du verso (environ 200 caractères maximum).
- `premiere_partie` : `oui` pour les 50 cartes de la sélection « première partie ». Elles reçoivent une étoile au recto (coin noir côté QR) et au verso (à côté du numéro) ; le site propose un filtre « ★ Première partie ». Critères : chansons connues ou liées à un événement précis, années bien étalées, lieux, langues et causes variés. Les années incertaines sont admises (Bella ciao, We Shall Overcome, Les Canuts).
- `verifie` : mettre `oui` une fois la ligne relue.
- `a_verifier` : remarques (dates placeholder, titres explicites, titres à discuter, Kino, Corse, Burning Spear).

Ouvrir et enregistrer en UTF-8 (LibreOffice : « Unicode (UTF-8) », séparateur virgule). Excel peut abîmer les caractères non latins.

## Ajouter des titres (sans la playlist)

Le jeu ne dépend plus de la playlist d'origine. Pour ajouter un titre :

1. Ajouter une ligne dans `data/chansons.csv` avec `id` (identifiant Spotify du morceau, dans `open.spotify.com/track/<id>`), `uri` (`spotify:track:<id>`) et les champs éditoriaux.
2. Remplir les métadonnées avec l'API Spotify. Les identifiants ne sont jamais commités : ils passent par l'environnement.

```
export SPOTIFY_CLIENT_ID=...       # application du tableau de bord Spotify
export SPOTIFY_CLIENT_SECRET=...
python3 outils/spotify.py --essai  # vérifier
python3 outils/spotify.py          # complète les lignes dont l'isrc est vide
python3 outils/cartes.py
```

## Les histoires `data/histoires.md`

Une section par chanson, affichée après la révélation, dans `jouer.html` comme dans le mode solo, et sur la carte révélée de `index.html` :

```
## <id Spotify> · Titre — Interprète
statut: brouillon
sources: Livre X, p. 12 ; https://…
note: remarque interne, jamais affichée

Premier paragraphe.

Second paragraphe.
```

- `statut: vérifié` retire la mention « Texte provisoire, en cours de vérification ».
- 83 textes sont rédigés, **tous en brouillon** : écrits de mémoire, sans sources, à vérifier. 17 chansons sont marquées `à documenter` et n'affichent rien.
- Après modification : `python3 outils/cartes.py`, qui met à jour `cartes.json`.

## Mode solo

Dans `jouer.html`, étape 3, choisir « Solo ». Une première carte est révélée et posée sur la ligne du temps. Chaque chanson suivante est jouée à l'aveugle, et le joueur la place entre deux cartes. Une carte bien placée rejoint la ligne ; une carte mal placée est défaussée et compte une erreur. Une même année accepte les deux côtés. La partie s'arrête à 10 chansons bien placées. Le record, c'est-à-dire le plus petit nombre d'erreurs, est gardé dans le navigateur.

Seules les chansons dont l'année d'écriture est connue sont jouées (58 pour l'instant). Le sablier prévient le joueur quand la version entendue a été enregistrée au moins 20 ans après l'écriture.

## Traduction (anglais)

Les deux versions coexistent : le français reste la référence, l'anglais est produit à part sans toucher aux fichiers français. Le nom du jeu, « Charivari », reste en français.

- Cartes : colonnes `titre_traduit_en`, `auteurs_en`, `lieu_en`, `pays_en`, `langue_en`, `cause_en`, `contexte_en` de `data/chansons.csv` (remplies pour les 114 cartes ; `titre_carte_en` possible aussi). Une case vide reprend le français, sauf `titre_traduit_en` : vide = pas de traduction affichée (chansons en anglais). Textes fixes (« Place », « Later recording »…) dans `TEXTES` en tête de `outils/cartes.py`. Les contextes anglais tiennent en 6 lignes au plus : à revérifier après modification.
- `python3 outils/cartes.py --langue en` produit `cartes-en.json` et `sortie/cartes-en.pdf`.
- Cartes règles : `data/regles-en.md`, puis `python3 outils/regles.py --langue en` (`sortie/regles-en.pdf`). Le QR code mène à `jouer.html?lang=en`.
- Site : `langue.js` choisit la langue (`?lang=en`, gardée dans le navigateur ; lien « English / Français » dans l'en-tête) et charge `cartes-en.json`. Textes fixes des pages en attributs `data-en` ; dans le code, `tr("français", "English")`.
- Histoires : `data/histoires-en.md`, traduction de `data/histoires.md` au même format (114 textes, statut et sources repris ; les notes internes restent dans le fichier français). Toute correction d'une histoire française est à reporter dans le fichier anglais.

## PDF d'impression automatiques

Rien à lancer : à chaque modification de `data/`, `outils/` ou `vendor/` sur `main`, le workflow `.github/workflows/pdf.yml` (GitHub Actions) génère les six PDF (cartes FR et EN, cartes étoilées FR et EN, cartes règles FR et EN) et les publie dans la release **pdf** : <https://github.com/Francoquecigrue/chansons-de-lutte/releases/tag/pdf>. Adresses fixes, par exemple <https://github.com/Francoquecigrue/chansons-de-lutte/releases/download/pdf/cartes.pdf>. Compter une dizaine de minutes après la fusion. Relance manuelle : onglet Actions, « PDF d'impression », « Run workflow ».

Le workflow complète aussi les métadonnées Spotify des nouveaux titres (si les secrets `SPOTIFY_CLIENT_ID` et `SPOTIFY_CLIENT_SECRET` sont définis dans Settings › Secrets and variables › Actions) et enregistre sur `main` les `cartes.json`, `cartes-en.json`, `data/chansons.csv` et QR codes mis à jour, pour le site.

Les PDF ne sont plus suivis par git (`sortie/*.pdf` est ignoré) : ils alourdissaient l'historique de 100 Mo à chaque version.

## Générer les cartes à la main

```bash
pip install -r outils/requirements.txt
python3 outils/cartes.py
```

Le script a besoin de Chrome, Chromium ou Edge (rendu sans interface). S'il ne le trouve pas : `--chrome /chemin/vers/chrome`.

### Gabarit d'impression (SRA3)

Repris du modèle de production fourni :

- planche SRA3 320 × 450 mm, 3 colonnes × 4 rangées = 12 cartes différentes par planche (un seul exemplaire de chaque) ;
- carte de 94 × 94 mm fond perdu compris (2 mm), soit **90 × 90 mm après découpe** ;
- zone utile 84 × 84 mm (3 mm de marge de sécurité à l'intérieur du trait de coupe : aucun texte ne doit en sortir) ;
- coin haut gauche de chaque carte (fond perdu compris) : x = 13, 113, 213 mm ; y = 23, 128, 233, 338 mm ;
- pages impaires = rectos (QR codes, sans numéro pour ne pas rendre les cartes identifiables), pages paires = versos ; pas de traits de coupe dessinés, comme dans le modèle.

100 cartes = 9 planches recto verso (18 pages), la dernière avec 4 cartes.

Les versos sont **inversés par colonne** (colonne 1 du recto ↔ colonne 3 du verso), ce qui correspond à un recto verso retourné sur le bord long. Le modèle fourni ne permet pas de le vérifier (chaque rangée y contient 3 cartes identiques). Si l'imprimeur retourne sur le bord court ou gère lui-même l'imposition : `--sans-miroir`.

Précision : Chrome arrondit sa mise en page au pixel. Les cartes sont donc rendues à l'échelle 4 puis réduites et placées par pypdf aux coordonnées exactes. Les positions sont exactes au centième de millimètre, le fond perdu mesure 1,97 mm au lieu de 2.

Cartes étoilées seules (sélection « première partie », 50 cartes, 5 planches) : `python3 outils/cartes.py --etoilees` produit `sortie/cartes-etoilees.pdf`, et avec `--langue en`, `sortie/cartes-en-etoilees.pdf`. Même gabarit et même imposition que le jeu complet ; `cartes.json` garde toutes les cartes.

Épreuve de contrôle : `python3 outils/cartes.py --reperes` produit `sortie/cartes-epreuve.pdf`, avec le trait de coupe en vert et la zone utile en pointillés bleus. Ce fichier ne doit pas être envoyé à l'impression.

Couleurs : le PDF est en RVB. Si l'imprimeur exige du CMJN ou du PDF/X, la conversion se fait chez lui ou dans un outil de PAO.

QR codes : correction d'erreur niveau H, 54 mm de côté. Les 100 QR codes ont été vérifiés par décodage du PDF et des PNG.

### Que contient le QR code ?

Par défaut : `https://open.spotify.com/track/<id>`. Ce choix ne dépend pas de l'adresse du site, donc les cartes imprimées restent valables si le site déménage. La page `jouer.html` lit ces QR codes par la caméra et lance le titre sans l'afficher.

Limite : scanné avec l'appareil photo du téléphone, le QR ouvre Spotify, qui **affiche le titre**. Pour jouer à l'aveugle, il faut scanner depuis `jouer.html`.

Option : `python3 outils/cartes.py --base-url https://<adresse-du-site>` encode `…/jouer.html#<id>`. Le scan par l'appareil photo ouvre alors directement la page de jeu. En contrepartie, les cartes sont liées à cette adresse.

## Voir le site en local

```bash
python3 -m http.server 8765 --bind 127.0.0.1
```

Puis ouvrir http://127.0.0.1:8765/. L'ouverture directe du fichier (`file://`) ne charge pas `cartes.json`.

## Tester la lecture Spotify (compte Premium)

### Contraintes connues

- Application en mode développement : le compte du propriétaire doit être Premium ; seuls les comptes ajoutés dans « User Management » (5 au plus) peuvent se connecter.
- Lecture uniquement avec un compte Premium, aussi bien par le SDK que par Spotify Connect.
- **Le Web Playback SDK ne fonctionne pas sur les navigateurs mobiles** (iOS, Android). Sur téléphone, la page passe en mode « appareil Spotify » : elle pilote l'application Spotify du téléphone, qui joue le son et affiche le titre sur son propre écran. Il faut donc garder la page de jeu au premier plan.
- Aucun secret : le flux PKCE n'utilise que le Client ID, qui est public. Ne jamais mettre le « Client secret » dans le dépôt.

### 1. Créer l'application Spotify

1. https://developer.spotify.com/dashboard → « Create app ».
2. Nom et description libres. Ne pas utiliser de nom de marque de jeu existant.
3. Redirect URIs : ajouter **exactement** l'adresse affichée par la page `jouer.html` sous « URI de redirection ». Par exemple :
   - test local : `http://127.0.0.1:8765/jouer.html` (Spotify accepte `http` seulement pour l'adresse de bouclage `127.0.0.1`, pas pour `localhost`) ;
   - en ligne : `https://<utilisateur>.github.io/<dépôt>/jouer.html`.
4. « Which API/SDKs are you planning to use » : cocher **Web API** et **Web Playback SDK**.
5. Settings → User Management : ajouter le nom et l'adresse e-mail du compte Spotify Premium qui fera le test.
6. Copier le **Client ID**, pas le Client secret.

### 2. Dérouler le test sur ordinateur (Chrome, Firefox ou Edge)

1. Ouvrir `jouer.html` (en local ou en ligne), coller le Client ID, cliquer sur « Se connecter », accepter.
   - Attendu : « Connecté (compte premium) » et, dans le journal, « Lecteur prêt ».
2. Mode « Dans ce navigateur », « Carte au hasard », « Lire ».
   - Attendu : la musique joue, le disque tourne, aucun titre n'apparaît.
3. Vérifier que le titre n'apparaît pas non plus dans l'onglet, dans les contrôles multimédias du système (touches média, notification, écran verrouillé) ni dans la liste des appareils de l'application Spotify. Noter ce qui apparaît.
4. « Révéler » : la carte s'affiche.
5. « Scanner un QR code » avec une carte imprimée ou affichée sur un autre écran.

### 3. Dérouler le test sur téléphone

Uniquement sur le site en ligne, car la caméra exige HTTPS.

1. Ouvrir l'application Spotify sur le téléphone, puis `jouer.html` dans le navigateur.
2. Se connecter. Le mode « appareil Spotify » est sélectionné automatiquement.
3. « Actualiser », choisir le téléphone, scanner une carte, « Lire ».

### Lire le journal

| Message | Cause probable |
|---|---|
| `INVALID_CLIENT: Invalid redirect URI` (sur la page Spotify) | L'URI déclarée ne correspond pas exactement (http/https, chemin, barre finale). |
| `403` sur `/me` ou à la connexion | Compte absent de « User Management ». |
| `account_error` ou `403` sur `/me/player/play` | Compte non Premium. |
| `authentication_error` | Jeton expiré ou portée `streaming` refusée : se déconnecter puis se reconnecter. |
| `initialization_error` | Navigateur non pris en charge (mobile, navigateur intégré à une application). |
| `404` sur `/me/player/play` | Appareil inactif : la page retente après transfert ; sinon ouvrir l'application Spotify. |
| Aucun appareil trouvé (mode Connect) | Ouvrir l'application Spotify sur le téléphone et lancer un titre une fois. |

« Copier le journal » copie le texte, qui ne contient jamais le titre joué.
