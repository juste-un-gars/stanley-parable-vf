# 08 — Outils et dossiers

[← Retour au sommaire](../PROJET.md)

## Environnements Python

| Environnement | Usage |
|---|---|
| `outil_tts\.venv` | Python 3.12, PyTorch 2.11 cu128, qwen-tts, librosa : extraction, analyse, Qwen |
| `outil_tts\cosyvoice\.venv` | Python 3.10, PyTorch 2.3.1 cu121 : CosyVoice3 (synthèse et conversion), futur studio |

## Scripts (`outil_tts\`)

| Fichier | Rôle |
|---|---|
| `extraction\*.py` | Extraction des sous-titres depuis l'export AssetRipper |
| `analyse_anglais.py` | Fiches de timing des voix anglaises → `Analyse_EN\fiches.json` (1 861 fiches) |
| `texte_tts.py` | Normalisation du texte avant lecture |
| `hauteur.py` | Hauteur médiane d'un wav |
| `convertir_voix.py` / `convertir_voix.bat` | Conversion `Mes_enregistrements\` → voix du narrateur (CosyVoice3) |
| `test_cosyvoice.py` | Test de synthèse CosyVoice3 |
| `intonation.py` | Essai « fiche d'intonation » (Whisper + Ollama qwen3:8b + CosyVoice3) → `Test_Voix\Intonation\` |
| `test_emotion_fr.py` | Essai émotion sans accent (consigne FR, émotion par l'exemple) → `Test_Voix\Emotion_FR\` |
| `creer_voix.py` | Invente des voix candidates par description (Qwen VoiceDesign) ; lancé par la page « Voix » du studio |
| `generer_voix.py` / `lancer_generation.bat` | Génération en masse **Qwen** (ancien moteur, à adapter). **Ne pas lancer sans décision** |
| `aligner.py`, `test_aligne.py` | Alignement avec étirement (rejeté, conservé pour mémoire) |
| `test_*.py` (autres) | Anciens tests Qwen |

## Studio d'enregistrement (`studio\`)

| Fichier | Rôle |
|---|---|
| `lancer_studio.bat` | Lance le studio et ouvre http://localhost:8765 |
| `serveur.py` | Serveur FastAPI (environnement CosyVoice) |
| `static\` | Interface : `index.html`, `app.js`, `style.css`, `capture-worklet.js` |

## Dépôt GitHub

- **https://github.com/juste-un-gars/stanley-parable-vf** (public, créé le 2026-11-23), branche `main`.
- Contenu : code, studio, mod, docs, voix de référence. Environ 47 fichiers, 1,5 Mo.
- **Exclus par `.gitignore`** :
  - données du jeu (export AssetRipper, `SousTitres_FR\`, `Analyse_EN\`) ;
  - enregistrements (`Mes_enregistrements\`, `Studio_donnees\`, `Test_Voix\`, `Voix_FR\`) ;
  - environnements, CosyVoice et modèles ;
  - produits de compilation (`Mod_build\Mods\`, `Mod_build\UserLibs\`) ;
  - journaux.
- Les commits de ce dépôt utilisent l'adresse anonyme GitHub (`…@users.noreply.github.com`), réglée **localement** (`git config user.email`) pour ne pas publier l'adresse personnelle.
- Le mod prêt à jouer (le `.zip` de `Mod_build\`) est à publier dans les *Releases*.

## Mod et export

| Fichier | Rôle |
|---|---|
| `studio\exporter.py` | Versions validées → `.ogg` au volume de l'anglais + `sous_titres_fr.json` ; `--installer` copie dans le jeu |
| `mod_stanley_vf\` | Code source C# du mod MelonLoader (`dotnet build -c Release`) |
| `Mod_build\` | Paquet du mod, même structure que le dossier du jeu, avec `LISEZMOI.txt` pour les joueurs |

## Dossiers

| Dossier | Contenu |
|---|---|
| `AssetRipper_export_20261123_085409\` | Export complet du jeu (16 Go). Lecture seule |
| `SousTitres_FR\` | Sous-titres FR extraits (voir [02](02_donnees_du_jeu.md)) |
| `Analyse_EN\` | Fiches de timing des voix anglaises |
| `outil_tts\voix_reference\` | **Voix du narrateur** (`narrateur_FR.wav`, `.txt`, `_lent090.wav`) |
| `outil_tts\modeles\` | Modèles (Qwen3-TTS, Fun-CosyVoice3-0.5B) |
| `Mes_enregistrements\` | Enregistrements de l'utilisateur, plus la fiche `A_ENREGISTRER.txt` |
| `Test_Voix\Qwen_retenu\` | Meilleurs résultats Qwen (comparaison) |
| `Test_Voix\CosyVoice3\` | Tests CosyVoice3 |
| `Test_Voix\Anglais_original\` | Voix anglaises des répliques de test (wav) |
| `Test_Voix\Conversion\` | Enregistrements de l'utilisateur convertis |
| `Studio_donnees\` | Base du studio (`studio.sqlite`), prises (`prises\<réplique>\`), versions, bibliothèque de voix (`voix\v<id>\`), corbeille |
| `Voix_FR\` | Future sortie finale. Contient 12 fichiers d'un ancien test Qwen, à supprimer ou refaire |
