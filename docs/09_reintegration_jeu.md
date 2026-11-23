# 09 — Réintégration dans le jeu (mod)

[← Retour au sommaire](../PROJET.md)

> Statut : **preuve de concept réussie le 2026-11-23**. L'utilisateur a joué l'intro : les 14 répliques `Intro_1_00` → `Intro_2_06` sont en français (journal MelonLoader), avec un rendu jugé « parfait ».
> Bug corrigé en 0.1.1 : `Newtonsoft.Json` (fourni par MelonLoader) échoue sur ce Mono (« Operation is not supported on this platform ») → remplacé par un petit lecteur JSON intégré au mod.
> Mode d'emploi complet : [GUIDE_REUTILISATION.md](GUIDE_REUTILISATION.md).

## Le mod StanleyVF (construit)

| Élément | Emplacement |
|---|---|
| Code source (C#, .NET Framework 4.7.2) | `mod_stanley_vf\StanleyVF.cs`, `StanleyVF.csproj` |
| Compilation | `dotnet build -c Release` dans `mod_stanley_vf\` → `Mod_build\Mods\StanleyVF.dll` |
| Export des voix validées du studio | `studio\exporter.py` → `Mod_build\Mods\StanleyVF\voix\voice_<nom>.ogg` + `sous_titres_fr.json` |
| Installation dans le jeu | `studio\exporter.py --installer` : copie `Mod_build\` dans le dossier du jeu |

`Mod_build\` a **exactement la structure du dossier du jeu** : c'est aussi le futur paquet à diffuser.
- `Mods\StanleyVF.dll` : le mod.
- `Mods\StanleyVF\voix\*.ogg` : les voix (Ogg Vorbis mono, qualité 6).
- `Mods\StanleyVF\sous_titres_fr.json` : les textes modifiés dans le studio, par clé I2.
- `UserLibs\NVorbis.dll` : décodeur Ogg en C# (NVorbis 0.8.6, licence MIT).

Fonctionnement du mod :
- Correctif Harmony (postfix) sur `ChoreographedEvent.GetAudioClip` : remplace le son par `voice_<nom>.ogg`, décodé avec NVorbis en `AudioClip`.
- Postfix sur `PreloadAudioClips` / `StartPreloadOfDynamicClip` : décode à l'avance pour éviter un à-coup.
- Cache des 80 dernières répliques décodées.
- Prefix sur `LocalizationManager.TryGetTranslation` : renvoie le texte de `sous_titres_fr.json` quand la langue est le français.
- Options dans `UserData\MelonPreferences.cfg`, section `[StanleyVF]` : `VoixFrancaises`, `SousTitresModifies`, `JournalDetaille`.
- Journal : `MelonLoader\Latest.log`, avec une ligne « Voix FR : voice_… » par réplique remplacée.

**Volume** : chaque voix est mise au même niveau que la voix anglaise de la même réplique (sonie EBU R128, gain simple, crête ≤ −1 dBFS). Les voix anglaises de l'intro sont entre −22 et −26 LUFS, nos conversions entre −15,5 et −18 : les gains appliqués vont de −4,6 à −9,4 dB.

## Comment le jeu joue une réplique du narrateur

Code lu dans `AssetRipper_export_…\ExportedProject\Assets\Scripts\Assembly-CSharp\` :

1. Chaque réplique est un `VoiceClip` (ScriptableObject `narration.*.asset`), qui contient `AudioClipBasename`, `HasBucketClip` et `PlatformVariations`.
2. `ChoreoMaster.GetAssetBundleFilenameFromVoiceClip(clip, plateforme, seau)` donne le nom du son : `"voice_" + basename` (avec les variantes plateforme et seau).
3. Au démarrage, `ChoreoMaster.Awake` charge l'AssetBundle `StreamingAssets\voice.default` dans `ChoreoMaster.VOICEASSETBUNDLE`.
4. `ChoreographedEvent.PreloadAudioClips()` / `PreloadDynamicClipAsync()` chargent l'`AudioClip` depuis ce bundle. **`ChoreographedEvent.GetAudioClip()`** renvoie le son à jouer.
5. `ChoreoMaster.PlayClip()` joue ce son, puis `WaitForClip()` attend **`audioClip.length`**, lance le sous-titre et passe à la réplique suivante.
   - Conséquence : **la durée de notre fichier pilote automatiquement** l'attente et l'enchaînement. Pas besoin d'avoir exactement la durée anglaise pour que le jeu fonctionne, mais le timing reste important pour les animations et les événements de scène.
6. Sous-titres : `SubtitleUI.NewSubtitle(clé, durée)` appelle **`I2.Loc.LocalizationManager.TryGetTranslation(clé)`**, puis découpe le texte sur les balises `<split=…>`.

Autres points :
- Le jeu sait gérer plusieurs « doublages » (`CacheAvailableDubs` / `OnAudioDubChange` : bundles `voice.<langue>` déclarés dans le manifeste `StreamingAssets`). Mais seul `"default"` est utilisé, et il n'existe aucun menu pour en changer.
- `VoiceLoadAssetBundle.cs` ne sert qu'à la Switch.

## Méthode retenue : mod chargé au démarrage (sans modifier les fichiers du jeu)

- **Voix** : un correctif Harmony sur `ChoreographedEvent.GetAudioClip()`. Si un fichier `voice_<nom>.ogg` (ou `.wav`) existe dans le dossier du mod, il est chargé et renvoyé à la place du son anglais. Sinon, l'anglais est conservé : le mod peut être partiel.
- **Sous-titres** : un correctif sur `LocalizationManager.TryGetTranslation`. Si la langue est le français et que la clé a un texte modifié dans le studio, on renvoie notre texte (avec ses `<split>`).
- **Le mod est un dossier** : la DLL du module + `voix\voice_*.ogg` + `sous_titres_fr.json`. **Aucun fichier du jeu n'est redistribué ni modifié.**

## Chargeur de mods

| | MelonLoader | BepInEx 5 |
|---|---|---|
| Déjà utilisé pour ce jeu | **Oui** : mods de la communauté `hyblocker/tspud-mods` | Non trouvé |
| Compatibilité | Unity 2019.4 Mono : OK | Unity 2019.4 Mono : OK |
| Licence | Apache 2.0 | LGPL 2.1 |
| Installation | Installeur officiel, ajoute `version.dll` + dossier `MelonLoader\` dans le dossier du jeu | Archive à décompresser, ajoute `winhttp.dll` + dossier `BepInEx\` |

**Retenu : MelonLoader** (version 0.7.3, installée par l'utilisateur le 2026-11-23), puisque la communauté du jeu l'utilise déjà. Les joueurs qui ont d'autres mods l'auront déjà installé.

## Outils disponibles

- **.NET SDK 8.0.420** est installé : on peut compiler une DLL pour Unity Mono (cible .NET Framework 4.7.2), en s'appuyant sur les DLL de `…_Data\Managed\`.
- Le dossier du jeu ne contient aucun chargeur de mods pour l'instant.

## Export depuis le studio (à faire)

Pour chaque réplique validée : version finale → `voice_<nom>.ogg` (Vorbis, 44,1 ou 48 kHz mono, volume harmonisé), plus `sous_titres_fr.json` pour les textes modifiés.

## Preuve de concept prévue

1. Exporter les 15 répliques validées de l'intro (`Intro_1_00` à `Intro_2_06`).
2. Écrire le module minimal (voix et sous-titres).
3. **Avec l'accord de l'utilisateur** : installer le chargeur dans le dossier du jeu (réversible : désinstallation, ou « Vérifier l'intégrité des fichiers » dans Steam), plus le mod.
4. Lancer le jeu et écouter l'intro.
