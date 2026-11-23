# 05 — Conversion de voix (enregistrements de l'utilisateur)

[← Retour au sommaire](../PROJET.md)

## Principe

L'utilisateur joue la réplique en français, et la conversion remplace **son timbre** par celui du narrateur artificiel (design_A). **Intonation, rythme, rires et hésitations sont conservés.** Aucun problème de droits : la source est sa propre voix, la cible est une voix inventée.

## Outil

- Moteur : **CosyVoice3 `inference_vc`** (Apache 2.0), sans entraînement. Source = enregistrement, cible = `voix_reference\narrateur_FR.wav`. Limite : 30 s par fichier.
- Script : `outil_tts\convertir_voix.py`, avec son lanceur `convertir_voix.bat`.
  - Entrée : `Mes_enregistrements\` (wav / m4a / mp3 / ogg / flac…). L'audio est converti en 16 kHz mono avec un volume normalisé (loudnorm −20 LUFS).
  - Sortie : `Test_Voix\Conversion\<nom>__direct.wav`.
  - Option `--hauteur-ajustee` : ancienne variante, **rejetée** (voir plus bas).
- Le modèle **impose lui-même la hauteur du narrateur** : une voix source à 133 Hz ressort à 86 Hz.

## Test du 2026-11-23 (Con1-1_00, Con1-2_00, Con1-3_00)

Enregistrements de l'utilisateur au Magnétophone de Windows (m4a AAC, 48 kHz, stéréo).

| Réplique | EN | Utilisateur | Converti (direct) |
|---|---|---|---|
| Con1-1_00 | 15,60 s, 168 Hz (103–242) | 14,21 s, 99 Hz | 14,20 s, 90 Hz (73–106), corrélation 0,86 |
| Con1-2_00 | 2,62 s, 88 Hz | 3,90 s | 3,92 s, 88 Hz (78–108), corrélation 0,71 |
| Con1-3_00 | 7,32 s, 170 Hz (104–261) | 7,62 s, 143 Hz (50–209) | 7,64 s, 105 Hz (83–137), corrélation 0,59 |

« Corrélation » = ressemblance entre la courbe d'intonation de l'utilisateur et celle du résultat. 1 signifie identique.

- La durée est conservée à 0,02 s près.
- La **forme** de l'intonation est conservée, mais son **amplitude est réduite** vers la plage du narrateur.
- **Décisions (avis à l'écoute)** :
  - « hauteur ajustée » (hauteur de la source ramenée vers 85 Hz avant conversion) : **mauvaise**. On garde la **conversion directe**, « pas trop mal » ;
  - la qualité dépend surtout du jeu et de la prise de son. Conseils : jouer franchement les écarts de ton, caler le débit sur l'anglais, pièce sans écho, distance constante du micro.

## Alternative si besoin

**RVC** (licence MIT) : entraîné sur 15 à 20 minutes de notre voix artificielle. Il conserve généralement mieux l'amplitude de l'intonation, mais l'installation est plus lourde. Pas testé.
