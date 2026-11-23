"""Export des répliques VALIDÉES du studio vers le dossier du mod.

Pour chaque réplique validée (version finale = prise, conversion ou version IA) :
  - volume harmonisé sur celui de la voix anglaise de la même réplique (sonie intégrée EBU R128, gain simple,
    plafonné pour éviter la saturation) ;
  - encodage Ogg Vorbis mono -> Mod_build\\StanleyVF\\voix\\voice_<nom>.ogg
Sous-titres : textes modifiés dans le studio -> Mod_build\\StanleyVF\\sous_titres_fr.json  { "Intro_1_00": "texte<split=…>…" }

Lancer : outil_tts\\cosyvoice\\.venv\\Scripts\\python.exe studio\\exporter.py
         (option --installer : copie aussi le mod dans le dossier Mods du jeu)
"""
import json, os, re, shutil, sqlite3, subprocess, sys
from contextlib import closing

PROJET = r"D:\SousTitresSTANLEY"
DONNEES = os.path.join(PROJET, "Studio_donnees")
BASE = os.path.join(DONNEES, "studio.sqlite")
INDEX = os.path.join(PROJET, r"SousTitres_FR\index_repliques.csv")
VOIX_EN = os.path.join(PROJET, r"AssetRipper_export_20261123_085409\ExportedProject\Assets\_TSP_UD_Release\audio\voice")
MOD_BUILD = os.path.join(PROJET, "Mod_build")                 # même structure que le dossier du jeu
SORTIE = os.path.join(MOD_BUILD, r"Mods\StanleyVF")
JEU = r"D:\JEUX\Steam\steamapps\common\The Stanley Parable Ultra Deluxe"
QUALITE_VORBIS = "6"          # ~ 96-112 kb/s en mono : transparent pour la voix
GAIN_MAX_DB = 12.0


def sonie(chemin):
    """Sonie intégrée (LUFS) et crête vraie (dBTP) via le filtre ebur128 de ffmpeg."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", chemin, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    return (float(i[-1]) if i else None), (float(p[-1]) if p else None)


def main():
    import csv
    rows = {os.path.splitext(os.path.basename(r["fichier_txt"]))[0]: r
            for r in csv.DictReader(open(INDEX, encoding="utf-8-sig"), delimiter=";")}
    voix = os.path.join(SORTIE, "voix")
    os.makedirs(voix, exist_ok=True)
    sous_titres, rapport = {}, []
    with closing(sqlite3.connect(BASE)) as c:
        c.row_factory = sqlite3.Row
        for r in c.execute("SELECT * FROM replique WHERE texte_fr_modifie IS NOT NULL"):
            if r["nom"] in rows:
                sous_titres[rows[r["nom"]]["cle_I2"]] = r["texte_fr_modifie"]
        finales = c.execute("SELECT nom, finale FROM replique WHERE finale IS NOT NULL").fetchall()
        for f in finales:
            type_, ident = f["finale"].split(":")
            src = c.execute(f"SELECT fichier FROM {type_} WHERE id=?", (int(ident),)).fetchone()
            if not src:
                rapport.append((f["nom"], "ERREUR : version finale introuvable")); continue
            src = os.path.join(DONNEES, src["fichier"])
            r = rows[f["nom"]]
            en = os.path.join(VOIX_EN, os.path.dirname(r["fichier_txt"]), r["fichier_audio_original"])
            i_en, _ = sonie(en)
            i_fr, crete = sonie(src)
            gain = 0.0
            if i_en is not None and i_fr is not None:
                gain = min(i_en - i_fr, GAIN_MAX_DB)
                if crete is not None:
                    gain = min(gain, -1.0 - crete)       # pas de saturation : crête finale <= -1 dBFS
            dst = os.path.join(voix, f["nom"] + ".ogg")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-af", f"volume={gain:.2f}dB",
                            "-c:a", "libvorbis", "-q:a", QUALITE_VORBIS, dst], check=True)
            rapport.append((f["nom"], f"{type_} #{ident}, sonie FR {i_fr} -> EN {i_en} LUFS, gain {gain:+.1f} dB"))
    # retirer les .ogg de répliques qui ne sont plus validées
    valides = {f["nom"] for f in finales}
    for fic in os.listdir(voix):
        if fic.endswith(".ogg") and fic[:-4] not in valides:
            os.remove(os.path.join(voix, fic))
    json.dump(sous_titres, open(os.path.join(SORTIE, "sous_titres_fr.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for n, t in rapport:
        print(f"{n}: {t}")
    print(f"\n{len(valides)} voix exportées, {len(sous_titres)} sous-titre(s) modifié(s) -> {SORTIE}")

    if "--installer" in sys.argv:
        # copie Mod_build\ (Mods\StanleyVF.dll, Mods\StanleyVF\…, UserLibs\NVorbis.dll) dans le dossier du jeu
        cible = os.path.join(JEU, r"Mods\StanleyVF")
        if os.path.exists(cible):
            shutil.rmtree(cible)
        shutil.copytree(MOD_BUILD, JEU, dirs_exist_ok=True, ignore=shutil.ignore_patterns("LISEZMOI.txt", "*.pdb"))
        print(f"Installé dans {JEU}")


if __name__ == "__main__":
    main()
