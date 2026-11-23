"""Test Fun-CosyVoice3 (Apache 2.0) avec NOTRE voix de référence (design_A), sans étirement audio.
- zero_shot : voix + ton copiés de la référence, vitesse réglée par le modèle pour viser la durée anglaise
- instruct  : même voix + consigne d'émotion (liste apprise par le modèle)
Sortie : D:\\SousTitresSTANLEY\\Test_Voix\\CosyVoice3\\  (+ l'anglais original pour comparer)
Lancer avec : outil_tts\\cosyvoice\\.venv\\Scripts\\python.exe outil_tts\\test_cosyvoice.py
"""
import csv, os, subprocess, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(ROOT, "cosyvoice")
sys.path[:0] = [ROOT, REPO, os.path.join(REPO, "third_party", "Matcha-TTS")]
os.chdir(REPO)

import torch, torchaudio, soundfile as sf
from cosyvoice.cli.cosyvoice import AutoModel
from texte_tts import normaliser

MODELE = os.path.join(ROOT, "modeles", "Fun-CosyVoice3-0.5B")
REF_WAV = os.path.join(ROOT, "voix_reference", "narrateur_FR.wav")
REF_TXT = open(os.path.join(ROOT, "voix_reference", "narrateur_FR.txt"), encoding="utf-8").read().strip()
INDEX = r"D:\SousTitresSTANLEY\SousTitres_FR\index_repliques.csv"
VOIX_EN = r"D:\SousTitresSTANLEY\AssetRipper_export_20261123_085409\ExportedProject\Assets\_TSP_UD_Release\audio\voice\default"
OUT = r"D:\SousTitresSTANLEY\Test_Voix\CosyVoice3"
EN_OUT = r"D:\SousTitresSTANLEY\Test_Voix\Anglais_original"

SYS = "You are a helpful assistant."
CONSIGNES = {   # consignes de la liste d'entraînement du modèle (cosyvoice/utils/common.py)
    "fort": f"{SYS} Please say a sentence as loudly as possible.<|endofprompt|>",
    "joyeux": f"{SYS} 请非常开心地说一句话。<|endofprompt|>",
    "colere": f"{SYS} 请非常生气地说一句话。<|endofprompt|>",
}
TESTS = [  # (réplique, mode, consigne)
    ("voice_Intro_2_06", "zero_shot", None),
    ("voice_Con1-1_00", "zero_shot", None),
    ("voice_Con1-2_00", "zero_shot", None),
    ("voice_Con1-3_00", "zero_shot", None),
    ("voice_Con1-3_00", "instruct", "colere"),
    ("voice_Con1-4_01", "zero_shot", None),
    ("voice_ach430_11_00", "zero_shot", None),
    ("voice_ach430_11_00", "instruct", "fort"),
    ("voice_ach430_11_00", "instruct", "joyeux"),
    ("voice_Countdown_18", "zero_shot", None),
    ("voice_Countdown_18", "instruct", "joyeux"),
    ("voice_Apartment_1_00", "rire", None),
]
SPEED_MIN, SPEED_MAX = 0.80, 1.30


def texte(nom):
    for r in csv.DictReader(open(INDEX, encoding="utf-8-sig"), delimiter=";"):
        if r["fichier_txt"].endswith("/" + nom + ".txt"):
            return normaliser(r["texte_fr_pour_tts"])
    raise KeyError(nom)


def duree_en(nom):
    info = sf.info(os.path.join(VOIX_EN, nom + ".ogg"))
    return info.frames / info.samplerate


def main():
    os.makedirs(OUT, exist_ok=True); os.makedirs(EN_OUT, exist_ok=True)
    cv = AutoModel(model_dir=MODELE)
    sr = cv.sample_rate
    prompt_zs = f"{SYS}<|endofprompt|>{REF_TXT}"

    def gen(t, mode, consigne, speed):
        if mode == "instruct":
            it = cv.inference_instruct2(t, CONSIGNES[consigne], REF_WAV, stream=False, speed=speed, text_frontend=False)
        else:
            it = cv.inference_zero_shot(t, prompt_zs, REF_WAV, stream=False, speed=speed, text_frontend=False)
        return torch.cat([o["tts_speech"] for o in it], dim=1)

    for nom, mode, consigne in TESTS:
        t = texte(nom)
        if mode == "rire":   # essai des balises de rire du modèle
            t = "<laughter>Ha ha ha ha ha !</laughter> [laughter] Je vous ai eu !"
            mode = "zero_shot"; etiquette = "rire_balise"
        else:
            etiquette = mode + (f"_{consigne}" if consigne else "")
        cible = duree_en(nom)
        t0 = time.time()
        # 1) vitesse normale, 2) on corrige la vitesse pour viser la durée anglaise (2 essais max)
        essais = []
        speed = 1.0
        for k in range(4):
            try:
                wav = gen(t, mode, consigne, speed)
            except RuntimeError as e:          # prise vide (le modèle n'a rien produit) : on recommence
                print(f"    prise ratée ({e.__class__.__name__}), nouvel essai", flush=True)
                continue
            d = wav.shape[1] / sr
            essais.append((abs(d - cible), d, speed, wav))
            if abs(d - cible) / cible < 0.05:
                break
            speed = min(max(speed * d / cible, SPEED_MIN), SPEED_MAX)
        ecart, d, speed, wav = min(essais, key=lambda e: e[0])
        torchaudio.save(os.path.join(OUT, f"{nom}__{etiquette}.wav"), wav, sr)
        en_wav = os.path.join(EN_OUT, nom + ".wav")
        if not os.path.exists(en_wav):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(VOIX_EN, nom + ".ogg"), en_wav], check=True)
        print(f"{nom} [{etiquette}] EN {cible:.2f}s / FR {d:.2f}s (vitesse x{speed:.2f}, {len(essais)} essai(s), {time.time()-t0:.0f}s)\n"
              f"    « {t[:110]} »", flush=True)


if __name__ == "__main__":
    main()
