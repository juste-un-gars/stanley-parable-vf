"""Test de l'alignement sur le timing anglais -> D:\\SousTitresSTANLEY\\Test_Voix\\aligne
Produit aussi <nom>__EN.wav (copie de l'original) pour comparer côte à côte, et rapport.json."""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import numpy as np, librosa
import generer_voix as gv
import aligner

OUT = r"D:\SousTitresSTANLEY\Test_Voix\aligne"
VOIX_EN = r"D:\SousTitresSTANLEY\AssetRipper_export_20261123_085409\ExportedProject\Assets\_TSP_UD_Release\audio\voice\default"
NOMS = sys.argv[1:] or ["voice_Con1-1_00", "voice_Con1-2_00", "voice_Con1-3_00", "voice_Con1-3_02",
                        "voice_Con1-4_01", "voice_Intro_2_06", "voice_ach430_11_00", "voice_417_a_02"]


def f0_arr(y, sr):
    y16 = librosa.resample(y, orig_sr=sr, target_sr=16000)
    f0, v, _ = librosa.pyin(y16, fmin=50, fmax=300, sr=16000, frame_length=1024)
    f0 = f0[v & ~np.isnan(f0)]
    return float(np.median(f0)) if len(f0) else float("nan")


def main():
    os.makedirs(OUT, exist_ok=True)
    fiches = aligner.charger_fiches()
    g = gv.Generateur()
    rapports = {}
    for n in NOMS:
        audio, sr, rap = aligner.produire(g, n, fiches[n], f0_fn=f0_arr)
        rapports[n] = rap
        if audio is None:
            print(n, rap); continue
        gv.ecrire(os.path.join(OUT, n + "__FR.wav"), audio, sr)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(VOIX_EN, n + ".ogg"),
                        os.path.join(OUT, n + "__EN.wav")], check=True)
        print(f"{n}: EN {rap['duree_en']:.2f}s / FR {rap['duree_fr']:.2f}s  [{rap['statut']}]", flush=True)
        for s in rap["segments"]:
            print(f"    {s['place_a']:5.2f}-{s['fin']:5.2f}s (fenêtre {s['fenetre'][0]}-{s['fenetre'][1]}) "
                  f"cible {s['cible_s']}s, brut {s['brut_s']}s, vitesse x{s['tempo']}  « {s['texte'][:60]} »", flush=True)
        if rap.get("fenetres_parlees_sans_texte"):
            print("    ! passages parlés en anglais sans texte FR :", rap["fenetres_parlees_sans_texte"])
    json.dump(rapports, open(os.path.join(OUT, "rapport.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
