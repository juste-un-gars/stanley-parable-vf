"""Test : toutes les répliques avec LA voix de référence (voix synthétique design_A, fixée).
Usage: test_voix_fixe.py [replique1 replique2 ...]
"""
import os, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "modeles"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import torch, soundfile as sf
from qwen_tts import Qwen3TTSModel

REPLIQUES_DIR = r"D:\SousTitresSTANLEY\SousTitres_FR\repliques\default"
OUT = r"D:\SousTitresSTANLEY\Test_Voix\voix_fixe"
REF_WAV = os.path.join(ROOT, "voix_reference", "narrateur_FR.wav")
REF_TXT = open(os.path.join(ROOT, "voix_reference", "narrateur_FR.txt"), encoding="utf-8").read().strip()
REPLIQUES = sys.argv[1:] or ["voice_Intro_1_00", "voice_Countdown_18", "voice_Intro_1_02",
                             "voice_Escape_Hall_1_00", "voice_Countdown_15"]

def main():
    os.makedirs(OUT, exist_ok=True)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cuda:0", dtype=torch.bfloat16)
    prompt = m.create_voice_clone_prompt(ref_audio=REF_WAV, ref_text=REF_TXT)
    for r in REPLIQUES:
        t = open(os.path.join(REPLIQUES_DIR, r + ".txt"), encoding="utf-8").read().strip()
        t0 = time.time()
        wavs, sr = m.generate_voice_clone(text=t, language="French", voice_clone_prompt=prompt)
        sf.write(os.path.join(OUT, f"{r}.wav"), wavs[0], sr)
        print(f"{r}: {len(wavs[0])/sr:.1f}s audio en {time.time()-t0:.1f}s", flush=True)

if __name__ == "__main__":
    main()
