# 03 — Synthèse vocale (voix IA)

[← Retour au sommaire](../PROJET.md)

## La voix de référence (design_A)

- Créée avec **Qwen3-TTS VoiceDesign** (Apache 2.0) à partir de cette description :
  > Voix d'homme d'une cinquantaine d'années, très grave et chaude, posée et élégante, ton de narrateur de documentaire, légèrement ironique et pince-sans-rire, diction claire.
- Prise retenue : `outil_tts\voix_reference\narrateur_FR.wav`, avec son texte `narrateur_FR.txt` (réplique `Broomcloset_3_00`). Hauteur médiane : environ 83–85 Hz.
- VoiceDesign change de voix à chaque génération : on **fige la voix** en utilisant ce fichier comme référence. On copie ainsi notre propre voix artificielle, sans problème de droits.
- `narrateur_FR_lent090.wav` : la même référence ralentie de 10 % (ffmpeg atempo 0.90). C'est la variante « B », préférée à l'écoute avec Qwen.

## Changer de voix (bibliothèque de voix)

Depuis le 2026-11-23, la voix n'est plus un fichier figé : le studio garde une **bibliothèque de voix** et une **voix active**
(page « Voix du narrateur », voir [06](06_studio_enregistrement.md)). De nouvelles voix candidates s'inventent par description
avec `outil_tts\creer_voix.py` (Qwen3-TTS VoiceDesign), toujours sur la même phrase de référence. design_A reste la voix n°1.

## Moteur retenu : Fun-CosyVoice3-0.5B

- Installation : `outil_tts\cosyvoice\` (dépôt FunAudioLLM/CosyVoice, commit 074ca6d), avec son propre `.venv` (Python 3.10, torch 2.3.1+cu121).
  - Dépendances : `outil_tts\requirements_cosyvoice_windows.txt` (openai-whisper ≥ 20240930, car 20231117 ne s'installe pas), plus `setuptools<70` pour `pkg_resources`.
- Modèle : `outil_tts\modeles\Fun-CosyVoice3-0.5B` (FunAudioLLM/Fun-CosyVoice3-0.5B-2512). **Licence apache-2.0 confirmée** sur la fiche du modèle.
- Modes utilisés :
  - `inference_zero_shot` : voix et ton copiés de la référence ;
  - `inference_instruct2` : même voix, plus une **consigne d'émotion**. Consignes apprises par le modèle : fort, doux, lent, rapide, joyeux, triste, en colère (`cosyvoice/utils/common.py`) ;
  - `text_frontend=False` (pas de normalisation chinoise ou anglaise sur le français).
- **Vitesse** : paramètre `speed` (interpolation du spectrogramme avant le vocodeur, pas d'étirement de l'audio final). On le règle pour viser la durée anglaise, dans la plage ×0,80–×1,30.
- Environ **3 fois plus rapide** que Qwen : 4 à 7 s par réplique.
- Résultats (test du 2026-11-23, `test_cosyvoice.py` → `Test_Voix\CosyVoice3\`) :
  - `zero_shot` : hauteur 95–110 Hz, plage modérée ;
  - `instruct` (joyeux / fort / colère) : 123–141 Hz, plage jusqu'à 88–237 Hz. **Nettement plus vivant** (confirmé à l'écoute) ;
  - balises de rire `<laughter>` / `[laughter]` : la génération plante souvent (3 prises vides sur 4). Elle est relancée automatiquement en cas d'échec.

## Émotion et intonation : essais du 2026-12-07

But : garder le jeu de l'anglais dans les versions IA, sans cloner la voix originale (l'anglais sert seulement de mesure).

**Essai 1 — fiche d'intonation** (`outil_tts\intonation.py`, 10 répliques, page `Test_Voix\Intonation\ecoute.html`) :
- analyse de l'anglais : mots horodatés (Whisper medium.en), appuis (volume, hauteur, durée), pauses, débit, fin montante ;
- report sur le français par **qwen3:8b** (Ollama, Apache 2.0) : balises `<strong>` sur les mots appuyés, ponctuation aux pauses, choix de l'émotion ;
- versions A (simple, neutre), B (fiche), C (fiche + meilleur de 4 tirages selon une note de ressemblance automatique).
- **Verdict de l'utilisateur : A (neutre) est souvent meilleur.** B et C ont souvent un **accent anglais**.
- Cause trouvée à l'écoute : **les consignes d'émotion** (colère, fort, joyeux : `inference_instruct2`, consignes écrites en anglais/chinois) donnent l'accent anglais ; le neutre n'en a pas.
  ⚠ Le menu d'émotion du bloc « Version IA » du studio utilise ces mêmes consignes : **rester en neutre**.
- Défaut corrigé : les balises `<strong>` collaient les mots voisins (« n'est-ce</strong>pas »).
- La note de ressemblance automatique ne détecte pas l'accent : elle ne peut pas choisir seule.

**Essai 2 — émotion sans accent** (`outil_tts\test_emotion_fr.py`, 3 répliques, page `Test_Voix\Emotion_FR\ecoute.html`) :
- N = neutre ; F = consigne d'émotion écrite en français ; E = émotion **par l'exemple** (référence = prise de l'utilisateur en colère, Con1-3_00, convertie dans la voix du narrateur).
- **F rejeté** : le modèle **lit la consigne à voix haute** (« avec un accent français natif… ») et traîne.
- **E** : pas d'accent, durées très proches de l'anglais, mais **intonation encore imparfaite**.
- **N reste un peu meilleur.**

**Conclusion** : pour l'instant, version IA = **neutre** ; les répliques expressives passent par l'enregistrement et la conversion.
Piste à creuser plus tard : une petite bibliothèque d'extraits par émotion (prises converties) pour l'émotion « par l'exemple ».

**Autre constat — répliques trop longues** : quand le français est bien plus long que l'anglais (ex. `Apartment_1_02`, vitesse ×1,26 à ×1,30), toutes les versions sonnent précipitées : il faut **raccourcir le texte**, pas accélérer.

## Ancien moteur : Qwen3-TTS-12Hz-1.7B-Base (remplacé)

- Environnement : `outil_tts\.venv` (Python 3.12, PyTorch 2.11 + CUDA 12.8, paquet `qwen-tts`). Modèles dans `outil_tts\modeles\hub`.
- Réglages : référence ralentie, température 0,6, et jusqu'à 4 prises pour rester à ±6 Hz de 84,6 Hz.
- Défauts : **monotone** (72–107 Hz), pas de consigne d'émotion possible avec voix fixe, environ 1,8 s de calcul par seconde d'audio.
- Meilleurs résultats conservés pour comparaison : `Test_Voix\Qwen_retenu\`.
- Outil de génération en masse `generer_voix.py` (Qwen) : à adapter à CosyVoice3 avant tout usage. **Ne pas lancer sans décision.**

## Normalisation du texte avant lecture (`outil_tts\texte_tts.py`)

Utilisée par tous les moteurs. Les fichiers de sous-titres ne sont jamais modifiés.

| Texte d'origine | Lu comme |
|---|---|
| `n° 427` | numéro 427 |
| `24° Celsius` | 24 degrés Celsius |
| `295e` | 295ième |
| `3D` | 3 D |
| `(x5)` | retiré (indication de répétition) |
| PHRASE EN MAJUSCULES | phrase en minuscules (garde « OK » et `NOMS_PROPRES` : Stanley, Mariella…) |

`nettoyer_brut()` : texte brut du jeu → texte à lire (retire `<split>`, les autres balises et les `*didascalies*`).
