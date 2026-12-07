# 07 — Problèmes connus et pistes

[← Retour au sommaire](../PROJET.md)

## Problèmes connus

| Problème | Statut / piste |
|---|---|
| **Rires** (« Ha ha ha… », environ 30 répliques avec rires ou onomatopées) | Rendu catastrophique en synthèse → **à enregistrer** dans le studio, puis à convertir |
| **Cris en MAJUSCULES** | Texte passé en minuscules avant la lecture (fait). Consignes « fort » / « joyeux » : **accent anglais** (essai du 2026-12-07) → enregistrement, ou ElevenLabs |
| **Chanson** `ud_goodjobyoumadeittothebottomofthemindcontrolfacility` (67 s, sur musique rock) | À enregistrer (chant). Attention : la limite de conversion est de 30 s, donc il faudra découper |
| **Passages parlés en EN sans texte FR** (ex. fredonnement « hm hm hm hm » de `Con1-1_00`, 9,5–12,5 s) | À jouer lors de l'enregistrement |
| **Texte FR beaucoup plus long que l'EN** (ex. `Con1-3_02`, `Con1-4_01`, `Con1-2_00`) | Raccourcir le texte dit dans le studio, le sous-titre suit (original conservé) |
| Réplique sans traduction : `ud_bottom_of_the_mcf_switch_02` (version Switch) | Recopier le texte de `ud_bottom_of_the_mcf_02` |
| **Réintégration dans le jeu** : reconstruire `StreamingAssets\voice.default` (AssetBundle) et les sous-titres I2 | Pas encore étudié |
| Expressivité réduite par la conversion de voix (amplitude écrasée) | Jouer plus franchement ; sinon tester RVC |

## Piste ElevenLabs v4 (prochaine session)

Décision de principe de l'utilisateur (2026-12-07), **rien de construit** : si on passe par ElevenLabs, c'est pour **ne plus enregistrer sa voix** et utiliser **une voix ElevenLabs** pour tout le narrateur, avec le modèle **v4** (`model_id = eleven_v4`).

- **API obligatoire** pour brancher le studio (incluse dans les offres payantes, mêmes crédits que le site). Clé API créée et collée **par l'utilisateur** dans un fichier local **exclu du dépôt**.
- **Tarif officiel trouvé** : 0,08 $ / 1 000 caractères en v4 (0,04 $ en v4 Turbo), balises comprises ; texte FR complet ≈ **225 600 caractères** (1 859 répliques) → ≈ 18 $ par passage complet, 40–60 $ avec 2–3 essais. Offre payante nécessaire pour la licence commerciale. À revérifier sur elevenlabs.io/pricing/api.
- **Balises d'intonation** entre crochets (`[sarcastically]`, `[whispers]`, `[excited]`…) reconnues par v3/v4 : l'utilisateur a testé sur le site avec Countdown_08 et Con1-4_00.
- **Plan proposé** :
  1. page « Voix du narrateur » : voix du projet = identifiant de voix ElevenLabs (bibliothèque ou Voice Design), comparée sur les répliques témoins ;
  2. balises proposées automatiquement à partir de l'analyse de l'anglais (`outil_tts\intonation.py` : appuis, pauses, ton), modifiables ;
  3. **premier passage sur tout le jeu, seulement avec feu vert explicite** et coût estimé affiché avant ;
  4. relecture dans le studio (écouter à côté de l'anglais, valider, régénérer en changeant une balise ou en raccourcissant) ;
  5. export inchangé (`studio\exporter.py` → `.ogg` → mod).
- **Garde-fous** : jamais de clone du narrateur ; vérifier que la voix choisie peut être diffusée ; ce n'est plus 100 % local (texte envoyé à ElevenLabs).

## Pistes

- **Fiches d'émotion automatiques** : essayées le 2026-12-07 avec CosyVoice3 (voir [03](03_synthese_vocale.md)) : les consignes d'émotion donnent un accent anglais ; à réutiliser pour proposer les balises ElevenLabs.
- **Banque de références** de notre voix par émotion (calme, enthousiaste, hésitant, paniqué, en colère, chuchoté).
- **RVC** si la conversion CosyVoice3 ne suffit pas.
