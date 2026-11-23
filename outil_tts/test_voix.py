"""Test Qwen3-TTS (sans clonage) sur quelques répliques FR.
Génère D:\\SousTitresSTANLEY\\Test_Voix\\<voix>__<replique>.wav
"""
import os, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "modeles"))

import torch, soundfile as sf
from qwen_tts import Qwen3TTSModel

REPLIQUES_DIR = r"D:\SousTitresSTANLEY\SousTitres_FR\repliques\default"
OUT = r"D:\SousTitresSTANLEY\Test_Voix"
REPLIQUES = ["voice_Intro_1_00", "voice_Broomcloset_3_00", "voice_Countdown_18"]

# Voix inventées par description (VoiceDesign) — aucune personne réelle
DESIGNS = {
    "design_A_grave_pose": "Voix d'homme d'une cinquantaine d'années, très grave et chaude, posée et élégante, "
                           "ton de narrateur de documentaire, légèrement ironique et pince-sans-rire, diction claire.",
    "design_B_conteur": "Male narrator in his fifties with a deep, resonant baritone voice, calm and measured, "
                        "dry wit and subtle sarcasm, like a refined audiobook storyteller. Speaks French clearly.",
    "design_C_theatral": "Voix masculine grave de baryton, mûre, théâtrale et expressive, un brin moqueuse, "
                         "rythme lent et articulé, comme un conteur qui s'amuse de son histoire.",
}

def load(name):
    return Qwen3TTSModel.from_pretrained(f"Qwen/{name}", device_map="cuda:0", dtype=torch.bfloat16)

def main():
    os.makedirs(OUT, exist_ok=True)
    textes = {r: open(os.path.join(REPLIQUES_DIR, r + ".txt"), encoding="utf-8").read().strip() for r in REPLIQUES}

    m = load("Qwen3-TTS-12Hz-1.7B-VoiceDesign")
    print("Langues:", m.get_supported_languages())
    for vname, desc in DESIGNS.items():
        for r, t in textes.items():
            t0 = time.time()
            wavs, sr = m.generate_voice_design(text=t, instruct=desc, language="French")
            sf.write(os.path.join(OUT, f"{vname}__{r}.wav"), wavs[0], sr)
            print(f"{vname} {r}: {len(wavs[0])/sr:.1f}s audio en {time.time()-t0:.1f}s")
    del m; torch.cuda.empty_cache()

    m = load("Qwen3-TTS-12Hz-1.7B-CustomVoice")
    speakers = m.get_supported_speakers()
    print("Voix prêtes:", speakers)
    wanted = [s for s in (sys.argv[1:] or ["eric", "ryan", "aiden", "dylan"]) if s in (speakers or [])]
    for s in wanted:
        for r, t in textes.items():
            t0 = time.time()
            wavs, sr = m.generate_custom_voice(text=t, speaker=s, language="French",
                                               instruct="Voix grave et posée de narrateur, ton légèrement ironique.")
            sf.write(os.path.join(OUT, f"preset_{s}__{r}.wav"), wavs[0], sr)
            print(f"preset {s} {r}: {len(wavs[0])/sr:.1f}s audio en {time.time()-t0:.1f}s")

if __name__ == "__main__":
    main()
