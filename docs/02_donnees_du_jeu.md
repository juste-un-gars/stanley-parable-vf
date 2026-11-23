# 02 — Données du jeu et extraction des sous-titres

[← Retour au sommaire](../PROJET.md)

## Structure du jeu

- Moteur : Unity 2019.4.33f1 (Mono).
- Sous-titres : I2 Localization, asset `I2Languages` dans `resources.assets`.
- Export : AssetRipper en mode **« Export Unity Project »**. Le mode « Primary Content » ignore les MonoBehaviour, donc les sous-titres.
  - Dossier : `AssetRipper_export_20261123_085409\ExportedProject\`.
  - Sous-titres : `Assets\Resources\I2Languages.asset` (YAML, 3 019 entrées).
  - Ordre des langues : EN, PL, PT, ZH, KO, JA, UK, DE, IT, **FR (10e)**, ES, RU.
- Voix anglaises : `Assets\_TSP_UD_Release\audio\voice\default\voice_*.ogg` (1 955 fichiers), plus 66 dans `august2021recordings`.
- Dans le jeu installé, les voix sont regroupées dans `StreamingAssets\voice.default` (AssetBundle Unity). Il faudra le reconstruire pour réintégrer les voix FR : pas encore étudié.

## Correspondance voix ↔ texte

- Nom du fichier audio = clé I2 (`voice_Intro_1_01.ogg` ↔ `Intro_1_01`), plus les fichiers `Assets\MonoBehaviour\narration.*.asset` (champ `AudioClipBasename`).
- Variantes « seau » (`_BUCKET_`) : même texte que la réplique normale.
- 160 voix n'ont pas de texte : probablement du contenu coupé du jeu.
- Balises `<split=X>` : instants (en s, dans l'audio) où le sous-titre change. Elles sont **identiques en FR et en EN** pour 1 855 répliques sur 1 861.
- Les `*didascalies*` (ex. `*Raclement de gorge*`) sont dans le texte, mais ne sont pas à lire.

## Extraction → `SousTitres_FR\`

Scripts : `outil_tts\extraction\` (`parse_i2.py`, `narr.py`, `mapping.py`, `generate.py`). Lecture seule sur le jeu.

| Fichier | Contenu |
|---|---|
| `repliques\default\voice_XXX.txt` | 1 861 fichiers, texte FR nettoyé (sans balises ni didascalies) |
| `index_repliques.csv` | fichier, clé, texte FR à lire, didascalies, splits, FR brut, EN brut |
| `voix_sans_texte.csv` | 160 voix sans texte |
| `autres_textes_sans_voix.csv` | 1 190 textes sans voix (menus, succès, générique…) |

Répliques vides :
- `voice_silence` : normal, c'est un silence ;
- `voice_ud_bottom_of_the_mcf_switch_02` : pas de traduction FR dans le jeu. La version PC `voice_ud_bottom_of_the_mcf_02` est bien traduite.

## Analyse des voix anglaises → `Analyse_EN\fiches.json`

`outil_tts\analyse_anglais.py`, pour chaque réplique :
- durée EN ;
- zones de parole et de silence (librosa, seuil 38 dB, blancs < 0,18 s ignorés) ;
- fenêtres délimitées par les `<split>`, avec le texte FR et EN de chaque fenêtre.

Pour l'instant, seules les répliques de test ont été analysées. L'analyse complète prend quelques minutes, sans la carte graphique.
