# 01 — Contraintes et choix de principe

[← Retour au sommaire](../PROJET.md)

## Contraintes

| Décision | Raison |
|---|---|
| **Pas de clonage de la voix du comédien original** | Éviter tout problème de droits : le mod sera diffusé sur internet. |
| Modèles sous **licence permissive** (Apache 2.0 / MIT) | La redistribution des audios générés doit être permise. |
| Tout tourne **en local** (RTX 4070, 12 Go de VRAM) | Pas de service payant, pas d'envoi de données. |
| **Pas de traitement long sans feu vert explicite** | La génération complète prend plusieurs heures : on teste toujours d'abord, sur quelques fichiers. |
| Les textes FR sont la **traduction officielle** du studio | Mod de fan, nécessite le jeu ; à mentionner sur la page du mod. |
| Les sous-titres d'origine sont **toujours conservés** | Tout texte modifié l'est à côté de l'original, avec retour arrière possible. |

## La voix

- **Voix artificielle inventée** par description (Qwen3-TTS VoiceDesign, voix « design_A »), puis **figée** dans un fichier de référence : `outil_tts\voix_reference\narrateur_FR.wav`. Détails : [03_synthese_vocale.md](03_synthese_vocale.md).
- Toutes les voix produites, par synthèse ou par conversion, utilisent ce timbre.

## Stratégie retenue (2026-11-23)

Un **mélange** de deux méthodes :
1. **Synthèse vocale CosyVoice3** avec consigne d'émotion pour la narration courante, la grande majorité des répliques.
2. **L'utilisateur enregistre lui-même** les répliques difficiles (rires, cris, chant, hésitations, timing délicat), puis sa voix est **convertie** vers le timbre du narrateur. Son intonation est conservée telle quelle. Voir [05_conversion_voix.md](05_conversion_voix.md).

L'enregistrement se fait dans un **studio local** (site web) avec une **bande rythmo** : [06_studio_enregistrement.md](06_studio_enregistrement.md).

## Modèles et approches écartés

| Modèle / approche | Raison |
|---|---|
| XTTS v2, F5 French | Licence non commerciale |
| Piper | Licence GPL, qualité plus faible |
| Kokoro | Pas de voix masculine française |
| Voxtral (Mistral) | 16 Go de VRAM et vLLM, qui marche mal sous Windows |
| SeamlessExpressive (Meta) | Reproduit le style de voix du comédien, fait sa propre traduction, licence restrictive |
| IndexTTS2 / 2.5 | Pas de français (zh/en/ja/es) ; licence de la version 2.5 spécifique à Bilibili |
| Bases de voix expressives FR (Att-HACK, CaFE) | Licences non commerciales (CC BY-NC) |
| SIWIS | Libre (CC BY), mais voix féminine et peu expressive |
| Étirement audio rubberband (vocodeur de phase) | Produit un écho et abîme la voix |
| Conversion avec « hauteur ajustée » | Mauvaise à l'écoute : on garde l'intonation enregistrée |
