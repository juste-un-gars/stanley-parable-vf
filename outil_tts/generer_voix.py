"""Génère les voix FR de toutes les répliques avec la voix de référence fixe (Qwen3-TTS Base, Apache 2.0).

Entrée  : D:\\SousTitresSTANLEY\\SousTitres_FR\\index_repliques.csv (+ textes)
Sortie  : D:\\SousTitresSTANLEY\\Voix_FR\\<même arborescence>\\voice_XXX.wav
Journal : D:\\SousTitresSTANLEY\\Voix_FR\\journal.csv (hauteur, écart, prises, durée)

Exemples :
  python generer_voix.py                       # tout (reprend là où ça s'est arrêté)
  python generer_voix.py --limite 10           # seulement les 10 premières manquantes
  python generer_voix.py --refaire voice_Intro_1_02 voice_Countdown_18   # régénère ces répliques
  python generer_voix.py --lot 4               # taille des lots GPU (défaut 4)
"""
import argparse, csv, os, re, shutil, subprocess, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "modeles"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
sys.path.insert(0, ROOT)

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel
from texte_tts import normaliser
from hauteur import f0_median

INDEX = r"D:\SousTitresSTANLEY\SousTitres_FR\index_repliques.csv"
SORTIE = r"D:\SousTitresSTANLEY\Voix_FR"
REF_WAV = os.path.join(ROOT, "voix_reference", "narrateur_FR.wav")
REF_LENT = os.path.join(ROOT, "voix_reference", "narrateur_FR_lent090.wav")
REF_TXT = os.path.join(ROOT, "voix_reference", "narrateur_FR.txt")
MODELE = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"

TEMPERATURE = 0.6      # réglage "sage" : voix plus régulière
TOLERANCE_HZ = 6.0     # écart de hauteur accepté avant de refaire une prise
PRISES_MAX = 4
MORCEAU_MAX = 280      # au-delà, la réplique est découpée en phrases puis recollée
PAUSE_S = 0.35         # silence entre deux morceaux recollés


def decouper(texte, maxi=MORCEAU_MAX):
    if len(texte) <= maxi:
        return [texte]
    phrases = re.split(r"(?<=[.!?…])\s+", texte)
    morceaux, cur = [], ""
    for p in phrases:
        if cur and len(cur) + 1 + len(p) > maxi:
            morceaux.append(cur); cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        morceaux.append(cur)
    return morceaux


def charger_repliques():
    rows = list(csv.DictReader(open(INDEX, encoding="utf-8-sig"), delimiter=";"))
    out = []
    for r in rows:
        rel = r["fichier_txt"]                        # ex: default/voice_Intro_1_00.txt
        wav = os.path.join(SORTIE, os.path.splitext(rel)[0] + ".wav")
        out.append({"nom": os.path.splitext(os.path.basename(rel))[0], "rel": rel, "wav": wav,
                    "texte": normaliser(r["texte_fr_pour_tts"])})
    return out


class Generateur:
    def __init__(self):
        if not os.path.exists(REF_LENT):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", REF_WAV, "-filter:a", "atempo=0.90", REF_LENT], check=True)
        self.cible = f0_median(REF_LENT)
        self.m = Qwen3TTSModel.from_pretrained(MODELE, device_map="cuda:0", dtype=torch.bfloat16)
        self.prompt = self.m.create_voice_clone_prompt(ref_audio=REF_LENT,
                                                       ref_text=open(REF_TXT, encoding="utf-8").read().strip())

    def synth(self, textes):
        wavs, sr = self.m.generate_voice_clone(text=textes, language=["French"] * len(textes),
                                               voice_clone_prompt=self.prompt * len(textes),
                                               temperature=TEMPERATURE, subtalker_temperature=TEMPERATURE)
        return wavs, sr

    def hauteur(self, wav, sr):
        tmp = os.path.join(SORTIE, "_tmp_hauteur.wav")
        sf.write(tmp, wav, sr)
        hz = f0_median(tmp)
        os.remove(tmp)
        return hz


def ecrire(chemin, wav, sr):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".partiel.wav"
    sf.write(tmp, wav, sr)
    os.replace(tmp, chemin)          # écriture atomique : pas de fichier à moitié écrit si on coupe


def recoller(morceaux_audio, sr):
    pause = np.zeros(int(PAUSE_S * sr), dtype=np.float32)
    out = []
    for i, a in enumerate(morceaux_audio):
        if i: out.append(pause)
        out.append(np.asarray(a, dtype=np.float32))
    return np.concatenate(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--refaire", nargs="*", default=[])
    ap.add_argument("--lot", type=int, default=4)
    a = ap.parse_args()

    os.makedirs(SORTIE, exist_ok=True)
    reps = charger_repliques()
    refaire = {n.lower().removesuffix(".wav").removesuffix(".txt") for n in a.refaire}
    if refaire:
        todo = [r for r in reps if r["nom"].lower() in refaire]
    else:
        todo = [r for r in reps if not os.path.exists(r["wav"])]
    vides = [r for r in todo if not r["texte"]]
    todo = [r for r in todo if r["texte"]]
    if a.limite:
        todo = todo[:a.limite]
    print(f"{len(reps)} répliques, {len(todo)} à générer, {len(vides)} sans texte ignorées "
          f"({', '.join(r['nom'] for r in vides) or '-'})", flush=True)
    if not todo:
        return

    journal_path = os.path.join(SORTIE, "journal.csv")
    nouveau = not os.path.exists(journal_path)
    journal = open(journal_path, "a", encoding="utf-8-sig", newline="")
    jw = csv.writer(journal, delimiter=";")
    if nouveau:
        jw.writerow(["date", "replique", "hauteur_hz", "ecart_hz", "prise_retenue", "duree_s", "morceaux", "statut", "texte"])

    g = Generateur()
    print(f"Hauteur de référence : {g.cible:.1f} Hz", flush=True)

    # Doublons : même texte -> on copie le fichier déjà généré (voix identique, temps gagné)
    deja = {}
    for r in reps:
        if os.path.exists(r["wav"]) and r["nom"].lower() not in refaire:
            deja.setdefault(r["texte"], r["wav"])

    t_debut, faits, i = time.time(), 0, 0
    while i < len(todo):
        # copies de doublons
        r = todo[i]
        if r["texte"] in deja and not refaire:
            os.makedirs(os.path.dirname(r["wav"]), exist_ok=True)
            shutil.copy(deja[r["texte"]], r["wav"])
            jw.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), r["nom"], "", "", 0, "", 1, "copie doublon", r["texte"]]); journal.flush()
            i += 1; faits += 1
            continue

        # lot de répliques courtes (un seul morceau) ; une longue part seule
        lot = []
        while i < len(todo) and len(lot) < a.lot:
            r = todo[i]
            if r["texte"] in deja and not refaire:
                break
            if len(decouper(r["texte"])) > 1 and lot:
                break
            lot.append(r); i += 1
            if len(decouper(r["texte"])) > 1:
                break

        for r in lot:
            morceaux = decouper(r["texte"])
            meilleurs = None
            for prise in range(1, PRISES_MAX + 1):
                if len(lot) > 1 and prise == 1 and "_wav_lot" in r:
                    audio, sr = r["_wav_lot"]
                else:
                    if len(lot) > 1 and prise == 1:
                        wavs, sr = g.synth([x["texte"] for x in lot])
                        for x, w in zip(lot, wavs):
                            x["_wav_lot"] = (w, sr)
                        audio, sr = r["_wav_lot"]
                    else:
                        wavs, sr = g.synth(morceaux)
                        audio = recoller(wavs, sr)
                hz = g.hauteur(audio, sr)
                ecart = abs(hz - g.cible) if not np.isnan(hz) else 999
                if meilleurs is None or ecart < meilleurs[0]:
                    meilleurs = (ecart, hz, audio, sr, prise)
                if ecart <= TOLERANCE_HZ:
                    break
            ecart, hz, audio, sr, prise = meilleurs
            ecrire(r["wav"], audio, sr)
            deja.setdefault(r["texte"], r["wav"])
            statut = "ok" if ecart <= TOLERANCE_HZ else "a_reecouter"
            jw.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), r["nom"], f"{hz:.1f}", f"{ecart:.1f}", prise,
                         f"{len(audio)/sr:.1f}", len(morceaux), statut, r["texte"]]); journal.flush()
            r.pop("_wav_lot", None)
            faits += 1

        ecoule = time.time() - t_debut
        reste = (len(todo) - i) * ecoule / max(i, 1)
        print(f"[{i}/{len(todo)}] {lot[-1]['nom'] if lot else ''} | écoulé {ecoule/60:.0f} min, "
              f"reste ~{reste/3600:.1f} h", flush=True)

    journal.close()
    print(f"Terminé : {faits} fichiers en {(time.time()-t_debut)/60:.0f} min.", flush=True)


if __name__ == "__main__":
    main()
