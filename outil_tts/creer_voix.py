"""Crée des voix candidates INVENTÉES à partir d'une description (Qwen3-TTS VoiceDesign, Apache 2.0).

Aucun clonage : la voix naît uniquement de la description écrite. Chaque génération donne une voix
un peu différente, d'où plusieurs candidates pour une même description.

Utilisé par le studio (page « Voix »), dans l'environnement outil_tts\\.venv :
  outil_tts\\.venv\\Scripts\\python.exe outil_tts\\creer_voix.py --description "..." --texte fichier.txt
      --sortie dossier --nombre 3
Écrit dossier\\candidate_1.wav, candidate_2.wav… et affiche une ligne « PROGRES k/n » par voix,
puis « FICHIER <chemin> <graine> » pour chaque fichier produit.
"""
import argparse, os, random, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "modeles"))

DUREE_MAX = 28.0     # s : au-delà, la génération est partie en vrille (CosyVoice accepte jusqu'à ~30 s de référence)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--description", required=True)
    ap.add_argument("--texte", required=True, help="fichier texte : la phrase que la voix lit (sert ensuite de référence)")
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--nombre", type=int, default=3)
    a = ap.parse_args()

    import numpy as np, soundfile as sf, torch
    from qwen_tts import Qwen3TTSModel

    texte = open(a.texte, encoding="utf-8").read().strip()
    os.makedirs(a.sortie, exist_ok=True)
    print("CHARGEMENT", flush=True)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cuda:0", dtype=torch.bfloat16)
    for k in range(1, a.nombre + 1):
        print(f"PROGRES {k - 1}/{a.nombre}", flush=True)
        for essai in range(3):
            graine = random.randint(1, 2**31 - 1)
            torch.manual_seed(graine)
            t0 = time.time()
            wavs, sr = m.generate_voice_design(text=texte, instruct=a.description, language="French")
            y = np.asarray(wavs[0], dtype=np.float32)
            d = len(y) / sr
            if 3.0 < d < DUREE_MAX:
                break
            print(f"ESSAI_RATE {d:.1f}s", flush=True)
        pic = float(np.abs(y).max()) or 1.0
        y = y / pic * 0.89                       # pic à -1 dBFS
        f = os.path.join(a.sortie, f"candidate_{k}.wav")
        sf.write(f, y, sr, subtype="PCM_16")
        print(f"FICHIER {f} {graine} {d:.2f} {time.time() - t0:.1f}", flush=True)
    print(f"PROGRES {a.nombre}/{a.nombre}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
