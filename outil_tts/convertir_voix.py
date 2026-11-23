"""Conversion de voix : enregistrement de l'utilisateur -> timbre du narrateur artificiel (design_A).
Moteur : Fun-CosyVoice3 inference_vc (Apache 2.0), sans entraînement.

Pour chaque fichier audio de D:\\SousTitresSTANLEY\\Mes_enregistrements (wav/m4a/mp3/ogg/flac) :
conversion DIRECTE (l'intonation de l'enregistrement est conservée telle quelle).
Option --hauteur-ajustee : ramène d'abord la hauteur vers celle du narrateur (rejeté à l'écoute le 2026-11-23).
Sortie : D:\\SousTitresSTANLEY\\Test_Voix\\Conversion\\<nom>__direct.wav

Lancer avec : outil_tts\\cosyvoice\\.venv\\Scripts\\python.exe outil_tts\\convertir_voix.py [fichiers...]
"""
import glob, math, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(ROOT, "cosyvoice")
sys.path[:0] = [ROOT, REPO, os.path.join(REPO, "third_party", "Matcha-TTS")]

import numpy as np, librosa, torch, torchaudio, soundfile as sf

ENTREE = r"D:\SousTitresSTANLEY\Mes_enregistrements"
SORTIE = r"D:\SousTitresSTANLEY\Test_Voix\Conversion"
MODELE = os.path.join(ROOT, "modeles", "Fun-CosyVoice3-0.5B")
REF_WAV = os.path.join(ROOT, "voix_reference", "narrateur_FR.wav")
EXT = (".wav", ".m4a", ".mp3", ".ogg", ".flac", ".aac", ".wma")
DUREE_MAX = 29.5   # limite du modèle (30 s)


def f0_median(y, sr):
    f0, v, _ = librosa.pyin(y, fmin=50, fmax=400, sr=sr, frame_length=1024)
    f0 = f0[v & ~np.isnan(f0)]
    return float(np.median(f0)) if len(f0) else float("nan")


def preparer(src, dst, demi_tons=0.0):
    """-> wav 16 kHz mono, volume normalisé, hauteur décalée si demandé (durée conservée)."""
    filtres = ["loudnorm=I=-20:TP=-2"]
    if abs(demi_tons) > 0.05:
        filtres.insert(0, f"rubberband=pitch={2 ** (demi_tons / 12):.5f}:formant=shifted")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "16000",
                    "-af", ",".join(filtres), dst], check=True)


def main():
    ajuster = "--hauteur-ajustee" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--hauteur-ajustee"]
    fichiers = args or sorted(f for f in glob.glob(os.path.join(ENTREE, "*")) if f.lower().endswith(EXT))
    if not fichiers:
        print(f"Aucun enregistrement trouvé dans {ENTREE}"); return
    os.makedirs(SORTIE, exist_ok=True)
    os.chdir(REPO)
    from cosyvoice.cli.cosyvoice import AutoModel
    import logging
    logging.disable(logging.INFO)          # CosyVoice active des journaux DEBUG très bavards
    cv = AutoModel(model_dir=MODELE)
    sr_out = cv.sample_rate
    y_ref, _ = librosa.load(REF_WAV, sr=16000)
    hz_ref = f0_median(y_ref, 16000)
    print(f"Hauteur du narrateur (référence) : {hz_ref:.0f} Hz", flush=True)

    with tempfile.TemporaryDirectory() as tmp:
        for f in fichiers:
            nom = os.path.splitext(os.path.basename(f))[0]
            base = os.path.join(tmp, nom + "_16k.wav")
            preparer(f, base)
            y, _ = librosa.load(base, sr=16000)
            duree = len(y) / 16000
            if duree > DUREE_MAX:
                print(f"{nom}: {duree:.1f}s > {DUREE_MAX}s, trop long pour le modèle (à découper)"); continue
            hz = f0_median(y, 16000)
            decalage = 12 * math.log2(hz_ref / hz) if not math.isnan(hz) else 0.0
            print(f"{nom}: {duree:.2f}s, ta hauteur médiane {hz:.0f} Hz", flush=True)

            variantes = [("direct", base)]
            if ajuster and abs(decalage) >= 1.0:
                dec = os.path.join(tmp, nom + "_decale.wav")
                preparer(f, dec, decalage)
                variantes.append(("hauteur_ajustee", dec))
            for etiquette, source in variantes:
                out = torch.cat([o["tts_speech"] for o in cv.inference_vc(source, REF_WAV, stream=False)], dim=1)
                dst = os.path.join(SORTIE, f"{nom}__{etiquette}.wav")
                torchaudio.save(dst, out, sr_out)
                y2, _ = librosa.load(dst, sr=16000)
                print(f"    {etiquette}: {out.shape[1]/sr_out:.2f}s, hauteur {f0_median(y2, 16000):.0f} Hz -> {dst}", flush=True)


if __name__ == "__main__":
    main()
