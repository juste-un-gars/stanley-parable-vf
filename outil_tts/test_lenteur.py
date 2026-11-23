"""Compare plusieurs façons de ralentir la voix fixe.
B_ref_ralentie : la référence est ralentie (x0.90) avant d'être donnée au modèle -> il imite ce débit
C_post_ralenti : génération normale puis ralentissement ffmpeg atempo 0.92 (hauteur conservée)
D_timbre_seul  : le modèle ne reprend que le timbre (x_vector_only), débit naturel, puis atempo 0.92
"""
import os, sys, subprocess, time
ROOT = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "modeles"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
sys.path.insert(0, ROOT)

import torch, soundfile as sf
from qwen_tts import Qwen3TTSModel
from texte_tts import normaliser

REPLIQUES_DIR = r"D:\SousTitresSTANLEY\SousTitres_FR\repliques\default"
OUT = r"D:\SousTitresSTANLEY\Test_Voix\lenteur"
REF_WAV = os.path.join(ROOT, "voix_reference", "narrateur_FR.wav")
REF_LENT = os.path.join(ROOT, "voix_reference", "narrateur_FR_lent090.wav")
REF_TXT = open(os.path.join(ROOT, "voix_reference", "narrateur_FR.txt"), encoding="utf-8").read().strip()
REPLIQUES = ["voice_Intro_1_02", "voice_Countdown_15", "voice_Countdown_18"]

def atempo(src, dst, f):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-filter:a", f"atempo={f}", dst], check=True)

def main():
    os.makedirs(OUT, exist_ok=True)
    if not os.path.exists(REF_LENT):
        atempo(REF_WAV, REF_LENT, 0.90)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cuda:0", dtype=torch.bfloat16)
    p_norm = m.create_voice_clone_prompt(ref_audio=REF_WAV, ref_text=REF_TXT)
    p_lent = m.create_voice_clone_prompt(ref_audio=REF_LENT, ref_text=REF_TXT)
    p_xvec = m.create_voice_clone_prompt(ref_audio=REF_WAV, x_vector_only_mode=True)
    for r in REPLIQUES:
        t = normaliser(open(os.path.join(REPLIQUES_DIR, r + ".txt"), encoding="utf-8").read())
        for nom, prompt, post in [("B_ref_ralentie", p_lent, None), ("C_post_ralenti", p_norm, 0.92), ("D_timbre_seul", p_xvec, 0.92)]:
            t0 = time.time()
            wavs, sr = m.generate_voice_clone(text=t, language="French", voice_clone_prompt=prompt)
            dst = os.path.join(OUT, f"{nom}__{r}.wav")
            if post:
                tmp = dst + ".tmp.wav"
                sf.write(tmp, wavs[0], sr); atempo(tmp, dst, post); os.remove(tmp)
            else:
                sf.write(dst, wavs[0], sr)
            print(f"{nom} {r}: {len(wavs[0])/sr:.1f}s brut en {time.time()-t0:.1f}s", flush=True)

if __name__ == "__main__":
    main()
