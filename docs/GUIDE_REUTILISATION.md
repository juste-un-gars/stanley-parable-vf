# Guide complet : refaire le doublage français de *The Stanley Parable: Ultra Deluxe*

[← Retour au sommaire](../PROJET.md)

Ce guide explique **de zéro** comment réutiliser nos outils : quoi installer, dans quel ordre, quelles
commandes lancer, comment enregistrer, convertir, exporter en `.ogg` et intégrer les voix au jeu.

> Testé le 2026-11-23 sur Windows 11, avec une NVIDIA RTX 4070 (12 Go) et le jeu Steam.
> Les commandes sont à taper dans **PowerShell**.

---

## 0. Vue d'ensemble

```
Jeu (Steam) ──AssetRipper──► export Unity (sous-titres + voix anglaises)
                                   │
                    scripts d'extraction (Python)
                                   ▼
                 SousTitres_FR\ (1 861 répliques FR) + Analyse_EN\ (timing anglais)
                                   │
          Studio local (navigateur) : bande rythmo, enregistrement au micro,
          conversion vers la voix du narrateur ou version IA (CosyVoice3), validation
                                   │
                 studio\exporter.py : .ogg au volume de l'anglais
                                   ▼
          Mod_build\ ──copie──► dossier du jeu  (MelonLoader + mod StanleyVF)
```

**Aucun fichier du jeu n'est modifié.** Le mod ajoute seulement des fichiers, et on peut le retirer à tout moment.

---

## 1. Matériel nécessaire

| Élément | Minimum conseillé |
|---|---|
| Système | Windows 10 ou 11, 64 bits |
| Carte graphique | NVIDIA avec 8 Go de mémoire ou plus (testé : RTX 4070, 12 Go). Indispensable pour la conversion de voix et la synthèse |
| Espace disque | environ **30 Go** : export AssetRipper ~16 Go, modèles ~8 Go, environnements Python ~6 Go |
| Micro | n'importe lequel ; une pièce calme sans écho compte plus que le micro |
| Le jeu | *The Stanley Parable: Ultra Deluxe*, version Steam à jour |

---

## 2. Logiciels à installer

| Logiciel | Pourquoi | Installation | Version testée |
|---|---|---|---|
| **Git** | récupérer CosyVoice | `winget install Git.Git` | 2.52 |
| **uv** | créer les environnements Python (il télécharge lui-même Python 3.10 et 3.12) | `winget install astral-sh.uv` | 0.10.9 |
| **ffmpeg** | conversions audio, dont l'encodage `.ogg` | `winget install Gyan.FFmpeg` | 8.0.1 (« full build ») |
| **.NET SDK 8** | compiler le mod | `winget install Microsoft.DotNet.SDK.8` | 8.0.420 |
| **Pilote NVIDIA** récent | calcul sur la carte graphique (CUDA 12) | GeForce Experience ou nvidia.com | 617.42 |
| **AssetRipper** (version GUI) | extraire les sous-titres et les voix anglaises du jeu | télécharger `AssetRipper_win_x64.zip` sur la page *Releases* de github.com/AssetRipper/AssetRipper, décompresser | 2.0.0 |
| **MelonLoader** | chargeur de mods du jeu | installeur officiel sur github.com/LavaGang/MelonLoader (*Releases*) | 0.7.3 |
| Un navigateur récent | le studio (Chrome, Edge ou Firefox) | — | — |

Après l'installation de winget, **fermer et rouvrir PowerShell** pour que `git`, `uv`, `ffmpeg` et `dotnet` soient reconnus. Vérification :

```powershell
git --version; uv --version; ffmpeg -version; dotnet --list-sdks
```

---

## 3. Dossier du projet

Tous les scripts utilisent ces deux emplacements :

| Quoi | Chemin utilisé |
|---|---|
| Projet | `D:\SousTitresSTANLEY` |
| Jeu | `D:\JEUX\Steam\steamapps\common\The Stanley Parable Ultra Deluxe` |

> **Si vos chemins sont différents**, il faut les changer dans ces fichiers. Ils sont écrits en dur, en début de fichier :
> `studio\serveur.py` (`PROJET`, `VOIX_EN`), `studio\exporter.py` (`PROJET`, `VOIX_EN`, `JEU`),
> `outil_tts\analyse_anglais.py`, `outil_tts\convertir_voix.py`, `mod_stanley_vf\StanleyVF.csproj` (`JeuDir`),
> ainsi que le nom du dossier d'export AssetRipper (`AssetRipper_export_20261123_085409`) partout où il apparaît.
> Le plus simple est de garder les mêmes chemins.

Structure finale :

```
D:\SousTitresSTANLEY\
  PROJET.md, docs\                 documentation
  AssetRipper_export_…\            export du jeu (étape 4)
  SousTitres_FR\                   sous-titres FR extraits (étape 5)
  Analyse_EN\                      timing des voix anglaises (étape 7)
  outil_tts\                       scripts Python, environnements, modèles, voix de référence
    .venv\                         Python 3.12 (analyse, extraction, Qwen)
    cosyvoice\  (+ .venv\)         CosyVoice3 (conversion, synthèse) — Python 3.10
    modeles\                       modèles d'IA
    voix_reference\narrateur_FR.wav   ◄ LA voix du narrateur (indispensable)
  studio\                          le studio d'enregistrement (site local) + exporter.py
  Studio_donnees\                  prises, conversions, base du studio
  mod_stanley_vf\                  code source du mod (C#)
  Mod_build\                       mod prêt à installer / à diffuser
```

---

## 4. Extraire les données du jeu avec AssetRipper

1. Lancer `AssetRipper.GUI.Free.exe`. Une page s'ouvre dans le navigateur.
2. **Settings → Export** : vérifier que le **mode d'export est « Unity Project »**.
   ⚠️ Le mode *« Primary Content »* **ignore les sous-titres** (ils sont dans un MonoBehaviour).
3. **File → Open Folder** : choisir le dossier du jeu (`…\The Stanley Parable Ultra Deluxe`).
4. **Export → Export All Files** vers `D:\SousTitresSTANLEY\AssetRipper_export_<date>`. Compter 15 à 30 minutes et environ 16 Go.
5. Vérifier que ces deux éléments existent :
   - `ExportedProject\Assets\Resources\I2Languages.asset` (sous-titres, toutes langues) ;
   - `ExportedProject\Assets\_TSP_UD_Release\audio\voice\default\voice_*.ogg` (voix anglaises).

---

## 5. Extraire les sous-titres français

Créer l'environnement Python principal :

```powershell
cd D:\SousTitresSTANLEY\outil_tts
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe torch torchaudio --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv\Scripts\python.exe qwen-tts soundfile librosa
```

Puis lancer l'extraction, dans cet ordre (remplacer `<EXPORT>` par le dossier d'export) :

```powershell
$env:PYTHONIOENCODING="utf-8"; $py=".venv\Scripts\python.exe"; $E="D:\SousTitresSTANLEY\<EXPORT>\ExportedProject\Assets"; $T="$env:TEMP\extraction"; mkdir $T -Force
& $py -I extraction\parse_i2.py "$E\Resources\I2Languages.asset" "$T\i2.json"
Get-ChildItem "$E\_TSP_UD_Release\audio\voice" -Recurse -Filter "voice_*.ogg" | ForEach-Object { $_.BaseName.Substring(6) } | Set-Content -Encoding utf8 "$T\voices.txt"
& $py -I extraction\narr.py "$E\MonoBehaviour" "$T\i2.json" "$T\voices.txt" "$T\narr.json"
& $py -I extraction\generate.py "$E\_TSP_UD_Release\audio\voice" "$T\i2.json" "$T\narr.json" D:\SousTitresSTANLEY\SousTitres_FR
```

Résultat : `SousTitres_FR\index_repliques.csv` et `repliques\…\voice_*.txt`, soit 1 861 répliques. Le dossier `SousTitres_FR` **ne doit pas exister** avant la dernière commande. Détails : [02](02_donnees_du_jeu.md).

---

## 6. Installer CosyVoice3 (conversion de voix et synthèse)

```powershell
cd D:\SousTitresSTANLEY\outil_tts
git clone --recursive https://github.com/FunAudioLLM/CosyVoice.git cosyvoice
cd cosyvoice; git checkout 074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc; git submodule update --init --recursive
uv venv --python 3.10 .venv
uv pip install --python .venv\Scripts\python.exe -r ..\requirements_cosyvoice_windows.txt --index-strategy unsafe-best-match
uv pip install --python .venv\Scripts\python.exe "setuptools<70"
.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('FunAudioLLM/Fun-CosyVoice3-0.5B-2512', local_dir=r'D:\SousTitresSTANLEY\outil_tts\modeles\Fun-CosyVoice3-0.5B')"
```

Le fichier `requirements_cosyvoice_windows.txt` est celui du dépôt, avec `openai-whisper>=20240930`, car la version d'origine ne s'installe pas sous Windows. Le paquet `setuptools<70` fournit `pkg_resources`.

Vérification :

```powershell
.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"
```

La commande doit afficher `True`.

**La voix du narrateur** : copier `narrateur_FR.wav` et `narrateur_FR.txt` dans `outil_tts\voix_reference\`. Ces fichiers font partie du projet. C'est une voix **inventée** par Qwen3-TTS VoiceDesign, qui n'appartient à personne : on peut la réutiliser. La recréer donnerait une voix différente, car VoiceDesign tire une nouvelle voix à chaque fois (voir [03](03_synthese_vocale.md)). Au premier lancement, le studio la copie dans sa bibliothèque comme voix n°1 ; d'autres voix peuvent ensuite être inventées depuis la page « Voix du narrateur » (section 8).

---

## 7. Analyser le timing des voix anglaises

```powershell
cd D:\SousTitresSTANLEY\outil_tts
$env:PYTHONIOENCODING="utf-8"; .venv\Scripts\python.exe analyse_anglais.py
```

Cela prend quelques minutes et ne demande pas la carte graphique. Résultat : `Analyse_EN\fiches.json` (durée, zones de parole et repères `<split>` de chaque réplique). Le studio en a besoin pour la bande rythmo.

---

## 8. Le studio d'enregistrement

**Lancer** : double-cliquer sur `studio\lancer_studio.bat`. Le navigateur s'ouvre sur `http://localhost:8765`. Fermer la fenêtre noire arrête le studio. Le premier enregistrement demande l'autorisation d'utiliser le micro.

**Pour chaque réplique :**
1. Dans la liste, filtrer ou rechercher, puis cliquer sur la réplique.
2. **Écouter l'anglais** et regarder sa durée.
3. Ajuster si besoin le **texte français** : un champ par morceau de sous-titre. L'estimation de durée se met à jour. « Enregistrer le texte » applique la modification, qui deviendra aussi le sous-titre du jeu ; « Revenir au texte officiel » annule.
4. **Enregistrer** (ou Espace) : 2 s de décompte avec 3 bips, puis la **bande rythmo** défile. Dire chaque mot quand il passe sous la barre rouge. `‖` marque une pause ; les mots orange ou rouges sont à dire vite.
   - « Répéter sans enregistrer » permet de s'entraîner. L'enregistrement s'arrête seul ; Échap l'annule.
   - La fin de la prise est **coupée automatiquement** 0,3 s après la dernière parole. L'original reste écoutable avec le lien « original ».
5. Regarder l'**écart** de la prise par rapport à l'anglais (vert, orange, rouge).
6. **🔄 Convertir** : la prise est transformée en **voix du narrateur**, en gardant ton intonation. Compter 5 à 10 s, et environ 20 s au premier clic, le temps de charger le modèle.
7. Ou bien, dans **Version IA**, choisir une émotion et cliquer sur **Générer** pour obtenir une version 100 % synthétique.
8. Cliquer sur **✔ Valider** à droite de la version à garder. Elle devient la **version finale** et la réplique passe en ✅.

Raccourcis : `Espace` enregistrer / arrêter, `R` réécouter, `Échap` annuler, `←` `→` réplique précédente / suivante.

**Raccourcir une réplique trop longue** (bouton « ✂ Proposer plus court », orange quand le français dépasse l'anglais de plus de 15 %) :
il faut **Ollama** (`winget install Ollama.Ollama`) et le modèle `qwen3:8b` (`ollama pull qwen3:8b`, ≈ 5 Go, Apache 2.0).
Deux propositions s'affichent avec leur durée ; « Utiliser cette version » remplit les champs, on relit puis on enregistre le texte.

**Changer la voix du narrateur** (lien « 🗣️ Voix du narrateur » en haut à droite) :
1. Décrire la voix voulue (âge, timbre, ton, débit…) et cliquer sur **✨ Créer**. Qwen3-TTS VoiceDesign invente 1 à 4 voix candidates, puis les teste sur 6 répliques témoins. Compter environ 2 minutes par voix. Il faut l'environnement `outil_tts\.venv` avec `qwen-tts` (installé à la section 5). Au premier usage, le modèle VoiceDesign (≈ 4 Go) se télécharge dans `outil_tts\modeles\`.
2. Comparer dans le tableau : chaque voix dit les mêmes répliques, en IA et en conversion de tes prises, à côté de l'anglais.
3. **★ Choisir pour le projet** : toutes les nouvelles conversions et versions IA utiliseront cette voix. Les versions déjà faites sont marquées « ancienne voix » ; **🔁 Tout refaire** les reconvertit (tes prises ne bougent pas).
4. Supprimer ce qui ne plaît pas (🗑, définitif) et vider la corbeille pour libérer de la place.

Une voix créée ainsi est inventée, comme la voix d'origine : on peut la diffuser. N'utiliser **jamais** l'enregistrement d'une vraie personne comme référence.

Toutes les données sont dans `Studio_donnees\`. Une prise ou une version supprimée part dans `Studio_donnees\corbeille\`. Détails : [06](06_studio_enregistrement.md).

---

## 9. Passer en `.ogg` : c'est automatique

Pas de conversion manuelle : **`studio\exporter.py` s'en charge.** Pour chaque réplique **validée** :
- il prend la version finale (prise, conversion ou version IA) ;
- il met le **volume au niveau de la voix anglaise** de la même réplique (sonie EBU R128, sans saturation) ;
- il encode en **Ogg Vorbis mono** (`ffmpeg -c:a libvorbis -q:a 6`) dans `Mod_build\Mods\StanleyVF\voix\voice_<nom>.ogg` ;
- il écrit les textes modifiés dans `Mod_build\Mods\StanleyVF\sous_titres_fr.json` ;
- il supprime les `.ogg` des répliques qui ne sont plus validées.

```powershell
cd D:\SousTitresSTANLEY
$env:PYTHONIOENCODING="utf-8"; outil_tts\cosyvoice\.venv\Scripts\python.exe studio\exporter.py
```

(Pour information, la commande ffmpeg équivalente pour un fichier isolé : `ffmpeg -i entree.wav -ac 1 -c:a libvorbis -q:a 6 voice_Intro_1_00.ogg`.)

---

## 10. Intégrer au jeu

### 10.1 Installer MelonLoader (une seule fois)
1. Télécharger l'installeur de MelonLoader (version **0.7.3** ou plus récente) sur github.com/LavaGang/MelonLoader.
2. Le lancer, choisir `The Stanley Parable Ultra Deluxe.exe` dans le dossier du jeu, puis **Install**.
3. Cela ajoute `version.dll`, `MelonLoader\`, `Mods\`, `UserLibs\` et `UserData\` au dossier du jeu.

### 10.2 Compiler le mod (une seule fois, puis à chaque modification du code)

```powershell
cd D:\SousTitresSTANLEY\mod_stanley_vf
dotnet build -c Release
```

Résultat : `Mod_build\Mods\StanleyVF.dll`. La compilation a besoin du jeu **et** de MelonLoader installés, car elle utilise leurs DLL. La première fois, elle télécharge NVorbis (décodeur Ogg, licence MIT).

Il faut aussi placer `NVorbis.dll` dans `Mod_build\UserLibs\`, une seule fois :

```powershell
mkdir D:\SousTitresSTANLEY\Mod_build\UserLibs -Force; copy "$env:USERPROFILE\.nuget\packages\nvorbis\0.8.6\lib\net35\NVorbis.dll" D:\SousTitresSTANLEY\Mod_build\UserLibs\
```

### 10.3 Exporter et installer

```powershell
cd D:\SousTitresSTANLEY
$env:PYTHONIOENCODING="utf-8"; outil_tts\cosyvoice\.venv\Scripts\python.exe studio\exporter.py --installer
```

Cette commande exporte les voix validées puis **copie `Mod_build\` dans le dossier du jeu**. Le jeu doit être **fermé**.

Contenu ajouté au jeu :

```
Mods\StanleyVF.dll
Mods\StanleyVF\voix\voice_*.ogg
Mods\StanleyVF\sous_titres_fr.json
UserLibs\NVorbis.dll
```

### 10.4 Vérifier
1. Lancer le jeu depuis Steam. La console MelonLoader s'ouvre à côté, c'est normal.
2. Jouer les répliques concernées.
3. Ouvrir `MelonLoader\Latest.log` dans le dossier du jeu. On doit y trouver :
   - `Stanley VF v0.1.1` ;
   - `NN voix françaises et N sous-titre(s) ajusté(s) trouvés…` ;
   - une ligne `Voix FR : voice_<nom> (durée)` par réplique remplacée.

### 10.5 Options et désinstallation
- Options dans `UserData\MelonPreferences.cfg`, section `[StanleyVF]`, créée au premier lancement :
  - `VoixFrancaises = true/false` ;
  - `SousTitresModifies = true/false` (les textes modifiés ne s'affichent que si le jeu est en français) ;
  - `JournalDetaille = true/false`.
- **Retirer le mod** : supprimer `Mods\StanleyVF.dll` et `Mods\StanleyVF\`.
- **Tout retirer**, MelonLoader compris : relancer l'installeur MelonLoader → *Uninstall*, ou Steam → *Propriétés → Fichiers installés → Vérifier l'intégrité*.

---

## 11. Diffuser le mod

Le paquet à diffuser est **le contenu de `Mod_build\`**, compressé en `.zip`. Il contient `Mods\`, `UserLibs\` et `LISEZMOI.txt`. Les joueurs :
1. installent MelonLoader sur leur jeu (§ 10.1) ;
2. décompressent le `.zip` **dans le dossier du jeu**.

Règles à respecter :
- **Ne jamais inclure de fichiers du jeu** (voix anglaises, `voice.default`, DLL du jeu, export AssetRipper).
- Les sous-titres français sont la **traduction officielle** du studio : le mod nécessite le jeu et doit le dire.
- Créditer **NVorbis** (licence MIT) et **CosyVoice3** / **Qwen3-TTS** (Apache 2.0).
- La voix du narrateur est **artificielle**, sans clonage d'un comédien.

---

## 12. Dépannage

| Problème | Solution |
|---|---|
| Le studio affiche l'ancienne page | `Ctrl + F5` dans le navigateur |
| « Impossible d'accéder au micro » | Autoriser le micro pour `localhost` dans le navigateur ; vérifier le micro par défaut de Windows |
| Le studio ne démarre pas (port 8765 occupé) | Un autre studio tourne déjà : fermer sa fenêtre noire |
| La conversion est très lente ou plante | Vérifier que `torch.cuda.is_available()` vaut `True` (§ 6) et que la carte graphique n'est pas occupée par un jeu |
| Une prise semble trop longue (+20 %) | Bruit de fond fort : rapprocher le micro, couper ventilateur ou musique. La coupe automatique se base sur le bruit de fond de la pièce |
| Le jeu reste en anglais | Lire `MelonLoader\Latest.log` : le mod est-il chargé ? Combien de voix trouvées ? Les fichiers sont-ils bien nommés `voice_<nom>.ogg` ? |
| `[ERROR] … Impossible de lire …ogg` | Fichier abîmé : relancer `exporter.py --installer` |
| Après une mise à jour du jeu, le mod ne marche plus | Recompiler le mod (§ 10.2). Si le code du jeu a changé, il faudra adapter `StanleyVF.cs` |
