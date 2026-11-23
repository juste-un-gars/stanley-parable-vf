"""Plusieurs prises par réplique (voix B : référence ralentie) ; garde la plus proche de la hauteur de référence.
Teste aussi une température plus basse (voix plus stable, moins de variations).
"""
import os, sys, time, shutil
ROOT = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "modeles"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
sys.path.insert(0, ROOT)

import torch, soundfile as sf
from qwen_tts import Qwen3TTSModel
from texte_tts import normaliser
from hauteur import f0_median

REPLIQUES_DIR = r"D:\SousTitresSTANLEY\SousTitres_FR\repliques\default"
OUT = r"D:\SousTitresSTANLEY\Test_Voix\prises"
REF_LENT = os.path.join(ROOT, "voix_reference", "narrateur_FR_lent090.wav")
REF_TXT = open(os.path.join(ROOT, "voix_reference", "narrateur_FR.txt"), encoding="utf-8").read().strip()
REPLIQUES = sys.argv[1:] or ["voice_Countdown_18", "voice_Countdown_15", "voice_Intro_1_02"]
CIBLE_HZ = f0_median(REF_LENT)
REGLAGES = [("t09", 0.9), ("t06", 0.6)]
PRISES = 3

def main():
    os.makedirs(OUT, exist_ok=True)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cuda:0", dtype=torch.bfloat16)
    prompt = m.create_voice_clone_prompt(ref_audio=REF_LENT, ref_text=REF_TXT)
    print(f"Hauteur cible (référence) : {CIBLE_HZ:.1f} Hz")
    for r in REPLIQUES:
        t = normaliser(open(os.path.join(REPLIQUES_DIR, r + ".txt"), encoding="utf-8").read())
        res = []
        for nom, temp in REGLAGES:
            for k in range(PRISES):
                torch.manual_seed(1000 + k)
                t0 = time.time()
                wavs, sr = m.generate_voice_clone(text=t, language="French", voice_clone_prompt=prompt,
                                                  temperature=temp, subtalker_temperature=temp)
                dst = os.path.join(OUT, f"{r}__{nom}_prise{k+1}.wav")
                sf.write(dst, wavs[0], sr)
                hz = f0_median(dst)
                res.append((abs(hz - CIBLE_HZ), hz, dst))
                print(f"{r} {nom} prise{k+1}: {hz:6.1f} Hz, {len(wavs[0])/sr:.1f}s en {time.time()-t0:.1f}s", flush=True)
        best = min(res)
        shutil.copy(best[2], os.path.join(OUT, f"{r}__CHOISIE.wav"))
        print(f"  -> choisie : {os.path.basename(best[2])} ({best[1]:.1f} Hz)", flush=True)

if __name__ == "__main__":
    main()
