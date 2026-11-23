"""Analyse des voix anglaises originales : durée, zones de parole/silence, repères <split>.
Sortie : D:\\SousTitresSTANLEY\\Analyse_EN\\fiches.json  { "voice_XXX": {...}, ... }
Usage : analyse_anglais.py [voice_XXX ...]   (sans argument : toutes les répliques de l'index)
"""
import csv, json, os, re, sys
import numpy as np, librosa

INDEX = r"D:\SousTitresSTANLEY\SousTitres_FR\index_repliques.csv"
VOIX_EN = r"D:\SousTitresSTANLEY\AssetRipper_export_20261123_085409\ExportedProject\Assets\_TSP_UD_Release\audio\voice"
SORTIE = r"D:\SousTitresSTANLEY\Analyse_EN\fiches.json"
SR = 22050
TOP_DB = 38          # seuil de silence (dB sous le pic)
SILENCE_MIN = 0.18   # les blancs plus courts que ça sont ignorés


def zones_parole(y, sr):
    iv = librosa.effects.split(y, top_db=TOP_DB, frame_length=1024, hop_length=256)
    zones = []
    for a, b in iv / sr:
        if zones and a - zones[-1][1] < SILENCE_MIN:
            zones[-1][1] = b
        else:
            zones.append([a, b])
    return [[round(a, 3), round(b, 3)] for a, b in zones]


def analyser(rel_dossier, fichier_audio, texte_fr_brut, texte_en_brut):
    chemin = os.path.join(VOIX_EN, rel_dossier, fichier_audio)
    y, sr = librosa.load(chemin, sr=SR)
    duree = len(y) / sr
    zones = zones_parole(y, sr)
    splits = [float(x) for x in re.findall(r"<split=([\d.]+)>", texte_fr_brut)]
    bornes = [0.0] + splits + [duree]
    segments_fr = re.split(r"<split=[\d.]+>", texte_fr_brut)
    segments_en = re.split(r"<split=[\d.]+>", texte_en_brut)
    fen = []
    for k in range(len(bornes) - 1):
        d, f = bornes[k], min(bornes[k + 1], duree)
        # parole anglaise contenue dans la fenêtre
        z = [[max(a, d), min(b, f)] for a, b in zones if b > d and a < f]
        fen.append({"debut": round(d, 3), "fin": round(f, 3),
                    "parole_debut": z[0][0] if z else None, "parole_fin": z[-1][1] if z else None,
                    "parole_s": round(sum(b - a for a, b in z), 3),
                    "texte_fr": segments_fr[k] if k < len(segments_fr) else "",
                    "texte_en": segments_en[k] if k < len(segments_en) else ""})
    return {"duree": round(duree, 3), "zones_parole": zones, "fenetres": fen}


def main():
    rows = list(csv.DictReader(open(INDEX, encoding="utf-8-sig"), delimiter=";"))
    voulu = set(sys.argv[1:])
    fiches = json.load(open(SORTIE, encoding="utf-8")) if os.path.exists(SORTIE) else {}
    for i, r in enumerate(rows):
        nom = os.path.splitext(os.path.basename(r["fichier_txt"]))[0]
        if voulu and nom not in voulu:
            continue
        dossier = os.path.dirname(r["fichier_txt"])
        try:
            fiches[nom] = analyser(dossier, r["fichier_audio_original"], r["texte_fr_brut"], r["texte_en_brut"])
        except Exception as e:
            fiches[nom] = {"erreur": str(e)}
        if (i + 1) % 200 == 0:
            print(f"{i+1}/{len(rows)}", flush=True)
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    json.dump(fiches, open(SORTIE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(fiches)} fiches -> {SORTIE}")


if __name__ == "__main__":
    main()
