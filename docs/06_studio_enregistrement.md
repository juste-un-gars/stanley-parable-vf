# 06 — Studio d'enregistrement local (bande rythmo)

[← Retour au sommaire](../PROJET.md)

> Statut : **V1 construite le 2026-11-23**. Testée techniquement (affichage, bande rythmo, chaîne d'enregistrement avec un faux micro, API). **Pas encore testée avec un vrai micro par l'utilisateur.**

## Lancer le studio

Double-cliquer sur `studio\lancer_studio.bat`. Le navigateur s'ouvre sur **http://localhost:8765**. Fermer la fenêtre noire pour arrêter le studio.

## Ce qui est construit (V1)

| Élément | Fichier |
|---|---|
| Serveur (FastAPI, env. CosyVoice) | `studio\serveur.py` |
| Interface | `studio\static\index.html`, `app.js`, `style.css` |
| Capture du micro (AudioWorklet, horodatage à l'échantillon près) | `studio\static\capture-worklet.js` |
| Lanceur | `studio\lancer_studio.bat` |
| Données | `Studio_donnees\studio.sqlite`, `Studio_donnees\prises\<réplique>\prise_XXX.wav`, `Studio_donnees\corbeille\` |

Détails de mise en œuvre :
- **Enregistrement** : WAV PCM 16 bits mono 48 kHz, sans traitement du navigateur (anti-écho, réduction de bruit et gain automatique désactivés). La prise commence **exactement** à t = 0 de la bande : vérifié, début de signal à 0,000 s.
- **Pré-décompte** : 2 s, avec 3 bips à −1,5 / −1 / −0,5 s. Arrêt automatique à la durée anglaise + 0,6 s, ou avant avec Espace. Échap annule la prise.
- **Bande rythmo** : 200 px/s, barre fixe à 28 % de la largeur.
  - Les mots de chaque segment sont répartis dans les zones de parole anglaises de sa fenêtre `<split>`, au prorata de leur longueur.
  - `‖` marque un blanc de plus de 0,25 s.
  - Couleur selon le débit demandé : orange au-delà de 1,15 × 13,5 caractères/s, rouge au-delà de 1,5 ×.
  - La forme d'onde anglaise défile dessous.
  - Bouton « Répéter sans enregistrer » pour s'entraîner.
- **Estimation de durée du français** : caractères ÷ **13,0 caractères/s**. C'est une calibration : la médiane sur les 1 861 répliques du nombre de caractères FR par seconde de réplique anglaise. Seul le « trop long » est signalé : vert jusqu'à +5 %, orange jusqu'à +15 %, rouge au-delà. Résultat : 414 répliques sont probablement trop longues.
- **Écart d'une prise** : (fin de parole de la prise − fin de parole anglaise) ÷ durée anglaise.
- **Coupe automatique de la fin** (ajoutée le 2026-11-23 à la demande de l'utilisateur) :
  - Problème constaté : le bruit de fond de la pièce (environ −52 dB contre −18 dB pour la voix, soit 34 dB d'écart) était pris pour de la parole jusqu'à la fin du fichier. Une prise correcte apparaissait alors à +20 %.
  - Nouvelle détection de la parole (`parole_prise`) : trames de 20 ms, seuil = le plus haut de (pic − 30 dB) et (bruit de fond + 8 dB). Le bruit de fond est le 10e centile de l'énergie. Les éclats de moins de 60 ms sont ignorés.
  - La fin de la prise est **coupée 0,3 s après la dernière parole**, avec un fondu de 50 ms. **Le début n'est jamais touché**, pour rester aligné sur la bande.
  - **L'original est conservé** dans `prise_XXX_brut.wav`, écoutable avec le lien « original ». Il part aussi à la corbeille si la prise est supprimée.
  - Les prises enregistrées avant cette version sont recoupées au démarrage du serveur. Exemple : `1a_Happy_00` passe de 5,37 s à 4,58 s, fin de parole 4,28 s contre 4,41 s en anglais, soit −3 %, en vert.
- **Texte** : édition **segment par segment** (un champ par fenêtre `<split>`, ce qui garde le timing des sous-titres). Le texte modifié est stocké en base, à côté de l'officiel, avec un bouton « revenir au texte officiel ». Chaque prise mémorise le texte utilisé.
- **Suppression d'une prise** : le fichier va dans `Studio_donnees\corbeille\` (récupérable).
- **Scènes** : regroupement déduit des clés (228 groupes, triés par ordre naturel). L'ordre réel du jeu n'est pas connu.
- **Statuts** : ✅ validée (prise finale choisie) > 🎙️ enregistrée > ⚠️ à surveiller (rire, majuscules, didascalie, plus de 30 s, ou texte probablement trop long) > ⚪ à faire.

## But

Un mini site web **local** pour enregistrer soi-même les répliques, comme dans un studio de doublage. Pour chaque réplique : écouter l'original, voir la traduction, l'ajuster, enregistrer en suivant une **bande rythmo**, comparer les durées, gérer les prises, convertir vers la voix du narrateur et choisir la version finale.

## Choix techniques

- **Serveur Python local** (FastAPI + uvicorn), ouvert dans le navigateur à une adresse du type `http://localhost:8000`. Rien ne sort du PC.
  - Il tourne dans l'environnement **CosyVoice** (`outil_tts\cosyvoice\.venv`), qui contient déjà FastAPI et uvicorn. Il peut donc lancer directement la conversion de voix et la synthèse IA.
- **Interface** : une page HTML + JavaScript, sans framework lourd.
- **Enregistrement dans le navigateur** (API MediaRecorder, micro autorisé une fois pour `localhost`). Le serveur convertit chaque prise en WAV avec ffmpeg.
- **Données dans le projet**, en fichiers simples :
  - un dossier par réplique pour les prises (`Studio\prises\<réplique>\prise_001.wav`…, conversions à côté) ;
  - une petite base (SQLite ou JSON) pour les statuts, les choix finaux, les notes et les **textes modifiés**.
  - Les fichiers d'origine (`SousTitres_FR`, `I2Languages.asset`) ne sont **jamais écrasés**.

## Décisions prises avec l'utilisateur

| Question | Décision |
|---|---|
| Si le texte dit est modifié, le sous-titre du jeu change-t-il ? | **Oui, il est modifié aussi**, mais l'**original est conservé** pour un retour arrière possible (bouton « revenir au texte officiel »). |
| Conversion vers la voix du narrateur | **Au clic** (bouton « Convertir »), pas automatique. |
| Anglais au casque pendant la prise | **Désactivé par défaut** (option activable). |
| Aide à la reformulation | **Non** : l'utilisateur reformule lui-même. |
| Vitesse de défilement de la bande rythmo | **Fixe**, comme en studio (ordre de grandeur : 1 s = 200 px, à régler). |
| Ordre de construction | Version 1, puis 2, puis 3 (voir plus bas). |

## Écran 1 : liste des répliques

- Les 1 861 répliques, **regroupées par scène** (Intro, Apartment, Boss, Con1…), dans l'ordre du jeu.
- Colonnes : clé, début du texte FR, durée EN, **statut** :
  - ⚪ à faire
  - 🤖 voix IA générée
  - 🎙️ enregistrée
  - ✅ validée
  - ⚠️ problème (texte trop long, rire, cri…)
- **Filtres** : scène, statut, « difficiles seulement » (rires, cris, chant, débordement de durée), recherche dans le texte FR ou EN.
- **Barre de progression globale** (« 312 / 1 861 validées »).

## Écran 2 : page d'une réplique

**L'original :**
- lecteur de la voix anglaise, avec forme d'onde, **durée** (ex. 15,60 s) et repères aux instants des `<split>` ;
- texte anglais découpé selon les `<split>`.

**Le texte :**
- **sous-titre FR officiel**, en lecture seule ;
- **texte FR à dire = nouveau sous-titre**, modifiable, avec bouton « revenir à l'officiel » ;
- **estimation de durée** du texte FR (débit habituel du narrateur), comparée à l'anglais, pour repérer un texte trop long avant d'enregistrer.

**L'enregistrement, avec la bande rythmo :**
1. Clic sur **Enregistrer** (ou espace) : **pré-décompte d'environ 2 s** avec 3 bips. La bande est déjà visible et commence à défiler.
2. Le texte FR défile **de droite à gauche** sous une **barre fixe**. On prononce chaque mot quand il franchit la barre.
   - Le texte est **étalé dans le temps selon le timing anglais** : chaque morceau entre deux `<split>` est placé là où l'anglais parle (zones de parole de `Analyse_EN`), et les mots sont répartis proportionnellement à leur longueur.
   - **Les pauses sont des blancs** sur la bande, avec un repère visuel `‖`.
   - **Densité des lettres = débit** : un texte serré veut dire parler vite.
3. Arrêt automatique à la fin de la durée anglaise (plus une petite marge), ou plus tôt avec espace.
4. En option, sous la bande : **forme d'onde anglaise** qui défile en même temps, et anglais au casque (désactivé par défaut).

**Les prises :**
- pour chaque prise : lecture, **durée et écart avec l'anglais** en couleur (vert < 5 %, orange < 15 %, rouge au-delà), suppression, **Convertir** (voix du narrateur), **Choisir comme version finale** ;
- relecture d'une prise **avec la bande qui défile**, et la forme d'onde de la prise sous celle de l'anglais, pour voir les avances et les retards.

**Divers :**
- **version IA de comparaison** (CosyVoice3 + consigne d'émotion), générable d'un clic ;
- champ **Notes** ;
- navigation ◀ précédente / suivante ▶ ;
- **raccourcis clavier** : espace = enregistrer / arrêter, `R` = réécouter, `→` = réplique suivante.

## V2 (partie 1) : conversion et version IA — construite le 2026-11-23

- **Bouton « Convertir »** sur chaque prise : la prise (coupée) est normalisée en volume (loudnorm −20 LUFS, 16 kHz), puis convertie par **CosyVoice3 `inference_vc`** vers la voix active (voir « Page Voix » ci-dessous ; au départ `narrateur_FR.wav`). C'est la conversion **directe** : ton intonation est conservée.
  - Résultat : `Studio_donnees\versions\<réplique>\conversion_priseN_XXX.wav`.
  - « ↻ » refait la conversion et remplace la précédente. Si l'ancienne était la version finale, la nouvelle le devient.
  - Supprimer une prise supprime aussi sa conversion (corbeille).
- **Bloc « Version IA »** : synthèse CosyVoice3 avec la voix du narrateur, sur le **texte actuel** (modifié ou officiel), après `nettoyer_brut` (normalisation de `texte_tts.py`).
  - Émotions : neutre (`inference_zero_shot`), joyeux, fort, colère, triste, doux (`inference_instruct2`).
  - Vitesse ajustée pour viser la durée anglaise : jusqu'à 4 essais, ×0,80–×1,30. On garde l'essai le plus proche.
  - Résultat : `Studio_donnees\versions\<réplique>\ia_<émotion>_XXX.wav`.
- **Version finale** : peut désigner une prise, une conversion ou une version IA (colonne `finale` = `prise:N` ou `version:N`). L'ancienne colonne `prise_finale` a été migrée.
  - Bouton **« ✔ Valider »** à droite de chaque ligne, juste avant la poubelle. Il a remplacé l'étoile ★ à la demande de l'utilisateur.
  - Sur une ligne de prise, il valide **la conversion** si elle existe, sinon la prise elle-même.
  - Une fois validé, le bouton devient **« ✅ Validée »** en vert ; un clic dessus annule la validation.
  - Une seule version finale par réplique : en valider une autre déplace la validation.
- **Moteur** : chargé **au premier clic** (environ 15 à 20 s), puis gardé en mémoire graphique (environ 3 à 4 Go) tant que le studio est ouvert. Un verrou évite deux calculs simultanés sur la carte graphique.
- Mesures (test du 2026-11-23 sur `1a_Happy_00`) :
  - conversion d'une prise de 4,5 s : 18,6 s, chargement du modèle compris. Durée conservée, fin de parole 4,24 s contre 4,22 s pour la prise ;
  - version IA « joyeux » : 14,7 s pour 4 essais. Vitesse plafonnée à ×0,80, 4,34 s contre 4,75 s en anglais (texte FR plus court).

## Aide au raccourcissement — ajoutée le 2026-12-07

Quand le français est nettement plus long que l'anglais, la voix IA sonne précipitée (vitesse ×1,26 à ×1,30) : il faut raccourcir le texte, pas accélérer.

- Bouton **« ✂ Proposer plus court »** dans le bloc Texte. Il devient **orange** quand l'estimation dépasse l'anglais de plus de 15 %.
- Le serveur (`POST /api/replique/<nom>/raccourcir`) demande à **qwen3:8b** (Ollama, local, Apache 2.0) deux versions : « légère » et « plus courte ».
  - Même découpage en sous-titres (un morceau par `<split>`), avec la durée anglaise et une cible de lettres par morceau (13 lettres/s).
  - Consigne : garder tout le sens, le ton du narrateur, le vouvoiement et les noms propres ; recopier les passages entre `*…*` et `<…>`.
- Chaque proposition affiche sa durée estimée ; **« Utiliser cette version » remplit seulement les champs**. On relit, on retouche, puis « 💾 Enregistrer le texte ». Le texte officiel reste récupérable.
- Environ 3 s par demande (30 s la première fois, chargement du modèle). Le mode réflexion de qwen3 (`?reflechir=1`) est 3 à 4 fois plus lent et n'a pas fait mieux à l'essai.
- Qualité constatée : utile comme point de départ, mais les propositions perdent parfois une nuance (ex. « quelque chose ») : **toujours relire**.
- Si Ollama n'est pas lancé, le studio l'indique.

## Page « Voix du narrateur » (#/voix) — construite le 2026-11-23

But : pouvoir **changer la voix du narrateur pour tout le projet**, après l'avoir essayée, et supprimer ce qui ne plaît pas.
Lien « 🗣️ Voix du narrateur » en haut à droite du studio.

- **Bibliothèque de voix** : `Studio_donnees\voix\v<id>\reference.wav` + `reference.txt` (+ `tests\`). Tables `voix`, `voix_test`, `reglage` (`voix_active`). Chaque version enregistre la voix utilisée (`version.voix_id`).
  - Au premier lancement, la voix d'origine `outil_tts\voix_reference\narrateur_FR.wav` est copiée comme **voix n°1** et devient la voix active ; les versions existantes lui sont rattachées.
  - La **voix active** sert à toutes les conversions et versions IA (elle remplace l'ancien chemin fixe `narrateur_FR.wav`).
- **Créer des voix candidates** : nom + description écrite (3 exemples proposés) + nombre (1 à 4).
  - Le serveur décharge CosyVoice, puis lance `outil_tts\creer_voix.py` dans `outil_tts\.venv` (Qwen3-TTS **VoiceDesign**). Chaque génération tire une voix un peu différente : chaque fichier = une candidate.
  - Toutes les candidates lisent la **même phrase** que la voix d'origine (`Broomcloset_3_00`), qui sert ensuite de référence. Pic ramené à −1 dBFS ; nouvel essai si la durée sort de 3–28 s.
  - **Jamais d'import de fichier audio** : uniquement des voix inventées par description, pour ne cloner personne.
- **Tester** (automatique après création, ou bouton « 🧪 Tester ») : 6 répliques témoins.
  - IA : `Countdown_07` (neutre), `Con1-3_00` (colère), `Broomcloset_1_extrabucket_part5_00` (joyeux), `Apartment_1_02` (doux) ;
  - conversion de tes prises : `Intro_1_00` et `Intro_2_06` (la prise validée, sinon la dernière).
  - Refaire les tests remplace les anciens.
- **Comparer** : tableau répliques témoins × voix, avec l'anglais, la durée et l'écart. Voix active en premier (fond vert), puis les plus récentes. Nom modifiable, champ « Ton avis… ».
- **★ Choisir pour le projet** : change la voix active. Rien n'est refait automatiquement : les versions faites avec une autre voix sont marquées **« ancienne voix »** (page de la réplique et page Voix).
- **🔁 Tout refaire avec la nouvelle voix** : bouton avec le nombre de versions et la durée estimée (≈ 18 s par version), confirmation obligatoire.
  - Conversions refaites depuis tes prises (qui ne bougent jamais) ; versions IA régénérées avec la même émotion et le même texte.
  - Les anciennes versions vont dans la corbeille ; la validation suit la nouvelle version.
- **Faire de la place** :
  - 🧹 efface les tests d'une voix (refaisables) ;
  - 🗑 supprime **définitivement** une voix (référence + tests). Impossible pour la voix active. Les versions déjà faites avec elle gardent leur son ;
  - **Vider la corbeille** : efface définitivement `Studio_donnees\corbeille\` (prises et versions supprimées).
  - Chaque suppression définitive demande confirmation. Taille affichée par voix, pour la bibliothèque et pour la corbeille.
- Les travaux longs tournent en **arrière-plan** (`/api/tache/<id>`) avec barre de progression ; on peut écouter pendant ce temps.
- Mesures (test du 2026-11-23) : 1 voix + ses 6 tests en **113 s** (Qwen ≈ 40 s chargement compris, tests ≈ 5 s chacun). Une voix pèse ≈ 0,6 Mo, ≈ 2 Mo avec ses tests.

## Plan de construction

| Version | Contenu |
|---|---|
| **V1** | Liste et filtres, page de réplique, lecteur anglais, textes (officiel + modifiable avec retour arrière), estimation de durée, **bande rythmo avec pré-décompte**, enregistrement, prises (durée, écart, suppression, choix final) |
| **V2** | ✅ Bouton Convertir (CosyVoice3 VC), ✅ version IA de comparaison · ⏳ relecture synchronisée avec la bande · ⏳ déplacement des mots sur la bande à la souris |
| **V3** | Export des versions finales vers `Voix_FR\` et des sous-titres modifiés, pour la réintégration dans le jeu |

## Prérequis

- ✅ Analyse anglaise complète faite le 2026-11-23 : 1 861 fiches dans `Analyse_EN\fiches.json`, aucune erreur.
