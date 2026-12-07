# Projet : doublage français de *The Stanley Parable: Ultra Deluxe*

But : donner une voix française au narrateur pour toutes ses répliques, à partir des sous-titres
français officiels du jeu, avec une **voix artificielle inventée (non clonée)**, et diffuser
gratuitement le résultat sous forme de mod.

> Ce fichier est le **sommaire**. Le détail est dans `docs\`, un fichier par sujet.
> À mettre à jour à chaque décision. Dernière mise à jour : **2026-11-23**.

## Où on en est

- ✅ Sous-titres FR extraits et associés aux 1 861 voix du narrateur.
- ✅ Voix du narrateur créée et figée : `outil_tts\voix_reference\narrateur_FR.wav` (« design_A »).
- ✅ Moteur de synthèse retenu : **Fun-CosyVoice3** (Apache 2.0), avec consignes d'émotion. Plus vivant que Qwen.
- ✅ Conversion de la voix de l'utilisateur vers celle du narrateur : fonctionne (conversion directe).
- ✅ Analyse du timing des 1 861 voix anglaises (`Analyse_EN\fiches.json`).
- ✅ **Studio d'enregistrement V1** construit : lancer `studio\lancer_studio.bat` → http://localhost:8765.
- ✅ Studio testé avec le micro de l'utilisateur ; coupe automatique de la fin des prises.
- ✅ **Studio V2 (partie 1)** : bouton « Convertir » (ta voix → voix du narrateur) et bloc « Version IA » avec émotion.
- ✅ Intro enregistrée, convertie et validée par l'utilisateur (15 répliques, `Intro_1_00` à `Intro_2_06`).
- ✅ Étude de la réintégration : un mod chargé au démarrage peut remplacer voix et sous-titres sans toucher aux fichiers du jeu.
- ✅ MelonLoader 0.7.3 installé ; **mod StanleyVF** écrit, compilé et installé avec les 15 voix de l'intro.
- ✅ **Testé en jeu : l'intro est en français** (journal : 14 répliques remplacées, Intro_1_00 → Intro_2_06). Lecture des sous-titres JSON corrigée (StanleyVF 0.1.1).
- ✅ Guide complet de réutilisation et LISEZMOI pour les joueurs (`Mod_build\LISEZMOI.txt`).
- ✅ Dépôt GitHub public : https://github.com/juste-un-gars/stanley-parable-vf (outils et docs, sans fichiers du jeu).
- ✅ **Page « Voix du narrateur »** : créer des voix candidates par description, les tester, choisir celle du projet, tout refaire avec, supprimer le reste (testée : 1 voix + 6 tests en 2 min).
- ✅ Essais d'intonation et d'émotion (2026-12-07) : versions IA en neutre (voir [03](docs/03_synthese_vocale.md)).
- ✅ Studio : bouton « ✂ Proposer plus court » (qwen3:8b via Ollama).
- 🔜 **Prochaine session : mode ElevenLabs v4** (décision de principe de l'utilisateur, rien de construit) — voir [07](docs/07_problemes_et_pistes.md#piste-elevenlabs-v4-prochaine-session).
- ⏳ V2 du studio (partie 2) : relecture synchronisée avec la bande, déplacement des mots sur la bande.
- ⏳ Plus tard : génération en masse (avec feu vert explicite), export, réintégration dans le jeu.

## Sommaire

> 📘 **Pour tout refaire de zéro ou réutiliser les outils : [GUIDE_REUTILISATION.md](docs/GUIDE_REUTILISATION.md)**
> (logiciels à installer, commandes, studio, export `.ogg`, intégration au jeu, diffusion, dépannage).

| Fichier | Sujet |
|---|---|
| [01 — Contraintes et choix](docs/01_contraintes_et_choix.md) | Règles du projet, stratégie retenue, modèles écartés |
| [02 — Données du jeu](docs/02_donnees_du_jeu.md) | Structure Unity, sous-titres I2, voix, extraction, analyse anglaise |
| [03 — Synthèse vocale](docs/03_synthese_vocale.md) | Voix de référence, CosyVoice3, ancien Qwen, normalisation du texte |
| [04 — Timing](docs/04_timing.md) | Caler la durée sur l'anglais, essai rejeté, méthode actuelle |
| [05 — Conversion de voix](docs/05_conversion_voix.md) | Voix de l'utilisateur → voix du narrateur |
| [06 — Studio d'enregistrement](docs/06_studio_enregistrement.md) | Site local, bande rythmo, décisions, plan V1/V2/V3 |
| [07 — Problèmes et pistes](docs/07_problemes_et_pistes.md) | Rires, chanson, textes trop longs, réintégration |
| [08 — Outils et dossiers](docs/08_outils_et_dossiers.md) | Environnements, scripts, dossiers |
| [09 — Réintégration dans le jeu](docs/09_reintegration_jeu.md) | Comment le jeu joue les voix, méthode du mod, chargeur de mods |

## Journal des décisions

| Date | Décision | Détail |
|---|---|---|
| 2026-11-23 | Pas de clonage du comédien ; licences permissives ; tout en local | [01](docs/01_contraintes_et_choix.md) |
| 2026-11-23 | Voix « design_A » (VoiceDesign) figée comme référence | [03](docs/03_synthese_vocale.md) |
| 2026-11-23 | Pas de traitement long sans feu vert explicite | [01](docs/01_contraintes_et_choix.md) |
| 2026-11-23 | Étirement rubberband rejeté (écho) | [04](docs/04_timing.md) |
| 2026-11-23 | CosyVoice3 retenu à la place de Qwen (plus vivant) | [03](docs/03_synthese_vocale.md) |
| 2026-11-23 | Conversion de voix : garder l'intonation enregistrée (« direct ») | [05](docs/05_conversion_voix.md) |
| 2026-12-07 | Studio : bouton « ✂ Proposer plus court » (qwen3:8b via Ollama, local) ; propositions à relire, jamais enregistrées sans validation | [06](docs/06_studio_enregistrement.md) |
| 2026-12-07 | Versions IA en **neutre** : les consignes d'émotion de CosyVoice3 donnent un accent anglais ; consigne en français rejetée (lue à voix haute) ; émotion « par l'exemple » sans accent mais intonation imparfaite. Répliques trop longues : raccourcir plutôt qu'accélérer | [03](docs/03_synthese_vocale.md) |
| 2026-11-23 | Voix du narrateur changeable pour tout le projet : bibliothèque de voix inventées (jamais d'import audio), tests sur 6 répliques témoins, « Tout refaire » sur demande, suppression définitive pour libérer de la place | [06](docs/06_studio_enregistrement.md) |
| 2026-11-23 | Dépôt GitHub public sous licence MIT (code et docs ; ni le jeu, ni ses voix, ni ses textes) | [08](docs/08_outils_et_dossiers.md) |
| 2026-11-23 | Réintégration par un mod MelonLoader (StanleyVF) sans modifier les fichiers du jeu ; voix en Ogg Vorbis au volume de l'anglais | [09](docs/09_reintegration_jeu.md) |
| 2026-11-23 | Studio V2 (partie 1) : conversion au clic, version IA avec émotion, version finale = prise, conversion ou IA | [06](docs/06_studio_enregistrement.md) |
| 2026-11-23 | Studio : coupe automatique de la fin des prises (détection robuste au bruit de fond, original gardé) | [06](docs/06_studio_enregistrement.md) |
| 2026-11-23 | Studio V1 construit (FastAPI + page web, bande rythmo 200 px/s, pré-décompte 2 s, estimation calibrée à 13 car./s) | [06](docs/06_studio_enregistrement.md) |
| 2026-11-23 | Studio local avec bande rythmo ; texte modifié = sous-titre modifié (original conservé) ; conversion au clic ; anglais au casque désactivé par défaut ; reformulation manuelle ; défilement fixe ; construction V1 → V2 → V3 | [06](docs/06_studio_enregistrement.md) |
