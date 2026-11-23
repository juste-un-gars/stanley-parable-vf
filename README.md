# Stanley VF — outils de doublage français (fan) pour *The Stanley Parable: Ultra Deluxe*

Outils pour donner une **voix française** au narrateur de *The Stanley Parable: Ultra Deluxe*, à partir des
sous-titres français officiels du jeu, et l'intégrer au jeu sous forme de **mod MelonLoader**.

- 🎙️ **Studio d'enregistrement local** (navigateur) avec **bande rythmo** façon studio de doublage,
  enregistrement au micro, comparaison des durées avec l'anglais, coupe automatique des prises.
- 🔄 **Conversion de voix** : votre interprétation est transformée en voix du narrateur (intonation conservée).
- 🤖 **Version IA** (synthèse avec consigne d'émotion) pour les répliques simples.
- 📦 **Export automatique** en Ogg Vorbis, au volume de la version anglaise.
- 🎮 **Mod MelonLoader** qui remplace les voix (et les sous-titres ajustés) **sans modifier aucun fichier du jeu**.

La voix du narrateur est une **voix artificielle inventée** (Qwen3-TTS VoiceDesign) : **aucun comédien n'est cloné**.
Moteur de conversion et de synthèse : Fun-CosyVoice3. Ces deux modèles sont sous licence Apache 2.0, et tout tourne **en local** (GPU NVIDIA).

## Démarrer

👉 **[Guide complet : installation, extraction, studio, export, intégration au jeu](docs/GUIDE_REUTILISATION.md)**

👉 [Sommaire du projet et journal des décisions](PROJET.md)

## Ce dépôt ne contient pas

- **Aucun fichier du jeu** : ni voix, ni sous-titres, ni export. Chacun les extrait de **sa propre copie** du jeu avec AssetRipper (voir le guide).
- Les modèles d'IA, les environnements Python et le dépôt CosyVoice, qui se téléchargent séparément (voir le guide).
- Les enregistrements et les voix produites. Le mod prêt à jouer sera publié dans les *Releases*.

## Licence

Le code et la documentation de ce dépôt sont sous **licence MIT** (voir [LICENSE](LICENSE)).
Cette licence ne couvre **pas** le jeu, ses voix ni ses textes, qui appartiennent à leurs auteurs.
Les outils tiers gardent leur propre licence : CosyVoice3 et Qwen3-TTS (Apache 2.0), NVorbis (MIT), MelonLoader (Apache 2.0).

## Avertissement

Projet de fan, **non officiel**, sans lien avec Crows Crows Crows. *The Stanley Parable: Ultra Deluxe* et sa
traduction française officielle appartiennent à leurs auteurs. Le mod nécessite une copie légale du jeu.
