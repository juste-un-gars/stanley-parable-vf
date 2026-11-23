# 04 — Timing calé sur l'anglais

[← Retour au sommaire](../PROJET.md)

## Objectif

Chaque fichier FR doit **durer comme l'anglais** (à peu de chose près), avec les pauses aux mêmes endroits, car le timing compte dans le jeu (sous-titres `<split>`, enchaînements, événements).

## Écarts mesurés (texte FR officiel, voix IA non ajustée)

| Réplique | EN | FR | Écart |
|---|---|---|---|
| Con1-1_00 | 15,6 s | 14,1 s | −10 % |
| Con1-3_02 | 4,7 s | 8,9 s | +90 % |
| Con1-4_01 | 4,3 s | 6,8 s | +57 % |
| ach430_11_00 | 4,6 s | 6,3 s | +36 % |
| Intro_2_06 | 6,2 s | 6,8 s | +10 % |
| ud_goodjob… (chanson) | 67,3 s | 31,4 s | −53 % |

Quand le français est beaucoup plus long, **aucun réglage ne suffit** : il faut **raccourcir le texte dit**. Le studio d'enregistrement le permet, et le sous-titre suit, original conservé ([06](06_studio_enregistrement.md)).

## Essai 1 : alignement par segments + étirement (REJETÉ)

`outil_tts\aligner.py` / `test_aligne.py` (test du 2026-11-23) :
- génération séparée de chaque morceau entre deux `<split>`, placé à l'instant de l'anglais et étiré (ffmpeg **rubberband**) pour durer comme la parole anglaise ;
- résultat : durées exactes (5 répliques sur 8), mais **voix abîmée, effet d'écho**. Rubberband était appliqué même à ×0,99, et le pic du signal passait de 0,80 à 0,56.
- **Décision : ne plus étirer l'audio avec rubberband.** Au plus ±5 % d'étirement WSOLA (atempo) si vraiment nécessaire.

## Méthode actuelle

- **Voix IA** : la durée est réglée à la génération (paramètre `speed` de CosyVoice3, ×0,80–×1,30), en gardant la meilleure de plusieurs prises.
- **Voix enregistrée** : le timing vient de la performance de l'utilisateur, guidée par la bande rythmo. La conversion conserve la durée à 0,02 s près.

## Leçon sur la hauteur

Un filtre « hauteur proche de 84,6 Hz » **rejette les prises expressives**. Si un filtre de hauteur est réutilisé, sa cible doit être **relative à l'anglais** : environ 84,6 Hz × (hauteur EN de la réplique ÷ environ 110 Hz, la hauteur habituelle du narrateur EN).
