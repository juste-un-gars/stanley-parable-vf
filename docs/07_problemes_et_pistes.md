# 07 — Problèmes connus et pistes

[← Retour au sommaire](../PROJET.md)

## Problèmes connus

| Problème | Statut / piste |
|---|---|
| **Rires** (« Ha ha ha… », environ 30 répliques avec rires ou onomatopées) | Rendu catastrophique en synthèse → **à enregistrer** dans le studio, puis à convertir |
| **Cris en MAJUSCULES** | Texte passé en minuscules avant la lecture (fait). Expressivité via consigne « fort » / « joyeux » ou enregistrement |
| **Chanson** `ud_goodjobyoumadeittothebottomofthemindcontrolfacility` (67 s, sur musique rock) | À enregistrer (chant). Attention : la limite de conversion est de 30 s, donc il faudra découper |
| **Passages parlés en EN sans texte FR** (ex. fredonnement « hm hm hm hm » de `Con1-1_00`, 9,5–12,5 s) | À jouer lors de l'enregistrement |
| **Texte FR beaucoup plus long que l'EN** (ex. `Con1-3_02`, `Con1-4_01`, `Con1-2_00`) | Raccourcir le texte dit dans le studio, le sous-titre suit (original conservé) |
| Réplique sans traduction : `ud_bottom_of_the_mcf_switch_02` (version Switch) | Recopier le texte de `ud_bottom_of_the_mcf_02` |
| **Réintégration dans le jeu** : reconstruire `StreamingAssets\voice.default` (AssetBundle) et les sous-titres I2 | Pas encore étudié |
| Expressivité réduite par la conversion de voix (amplitude écrasée) | Jouer plus franchement ; sinon tester RVC |

## Pistes

- **Fiches d'émotion automatiques** : analyse locale de l'anglais (mesures de hauteur, volume, pauses, et/ou modèle audio comme Qwen2.5-Omni) pour choisir la consigne CosyVoice3 de chaque réplique.
- **Banque de références** de notre voix par émotion (calme, enthousiaste, hésitant, paniqué, en colère, chuchoté).
- **RVC** si la conversion CosyVoice3 ne suffit pas.
