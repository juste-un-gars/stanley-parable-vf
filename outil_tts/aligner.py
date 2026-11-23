"""Génération FR calée sur le timing de la voix anglaise originale.

Principe, pour chaque réplique :
  - la fiche anglaise (analyse_anglais.py) donne la durée totale et les fenêtres <split> ;
  - chaque morceau de texte FR est généré séparément (plusieurs prises), débarrassé de ses blancs,
    puis ajusté en vitesse (rubberband, hauteur conservée) pour occuper la même durée de parole
    que l'anglais dans sa fenêtre, et placé au même instant ;
  - les fenêtres sans texte FR restent silencieuses ; le fichier final a la durée de l'anglais.
"""
import json, os, subprocess, sys, tempfile
import numpy as np, soundfile as sf, librosa

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from texte_tts import nettoyer_brut

FICHES = r"D:\SousTitresSTANLEY\Analyse_EN\fiches.json"
TEMPO_MIN, TEMPO_MAX = 0.82, 1.22      # ralentir/accélérer au maximum de ~20 % (au-delà ça s'entend)
TEMPO_MAX_URGENCE = 1.35               # si ça ne tient vraiment pas dans la fenêtre
PRISES = 3
TOP_DB = 38


def charger_fiches():
    return json.load(open(FICHES, encoding="utf-8"))


def rogner(y, sr):
    iv = librosa.effects.split(y, top_db=TOP_DB, frame_length=1024, hop_length=256)
    if len(iv) == 0:
        return y
    return y[max(0, iv[0][0] - int(0.02 * sr)): min(len(y), iv[-1][1] + int(0.03 * sr))]


def etirer(y, sr, tempo):
    """tempo > 1 : plus rapide (plus court). Hauteur conservée."""
    if abs(tempo - 1) < 0.01:
        return y
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "a.wav"), os.path.join(d, "b.wav")
        sf.write(a, y, sr)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a, "-filter:a",
                        f"rubberband=tempo={tempo:.4f}:transients=smooth:formant=preserved", b], check=True)
        out, _ = sf.read(b, dtype="float32")
    return out


def produire(g, nom, fiche, f0_fn=None):
    """g : Generateur (generer_voix). Retourne (audio, sr, rapport)."""
    fen = fiche["fenetres"]
    a_lire = [(k, nettoyer_brut(w["texte_fr"])) for k, w in enumerate(fen)]
    a_lire = [(k, t) for k, t in a_lire if t]
    rapport = {"duree_en": fiche["duree"], "segments": []}
    if not a_lire:
        return None, None, {"statut": "sans_texte"}

    # plusieurs prises de tous les segments en un seul lot GPU
    prises = []
    for p in range(PRISES):
        wavs, sr = g.synth([t for _, t in a_lire])
        prises.append([rogner(np.asarray(w, dtype=np.float32), sr) for w in wavs])

    sortie = np.zeros(int(fiche["duree"] * sr) + 1, dtype=np.float32)
    curseur = 0.0                       # fin du dernier segment placé (évite les chevauchements)
    statut = "ok"
    for j, (k, texte) in enumerate(a_lire):
        w = fen[k]
        debut = w["parole_debut"] if w["parole_debut"] is not None else w["debut"]
        cible = (w["parole_fin"] - debut) if w["parole_fin"] is not None else (w["fin"] - w["debut"])
        cible = max(cible, 0.3)
        place_max = max(w["fin"] - max(debut, curseur), 0.3)   # jusqu'au split suivant

        # choisir la prise : durée la plus proche de la cible (puis hauteur)
        def score(y):
            ratio = (len(y) / sr) / cible
            s = abs(np.log(ratio))
            if f0_fn is not None and len(y) / sr > 1.2:
                hz = f0_fn(y, sr)
                if not np.isnan(hz):
                    s += abs(hz - g.cible) / 40.0
            return s
        y = min((pr[j] for pr in prises), key=score)

        lg = len(y) / sr
        tempo = lg / cible
        tempo = min(max(tempo, TEMPO_MIN), TEMPO_MAX)
        if lg / tempo > place_max:                         # ne tient pas avant le split suivant
            tempo = min(lg / place_max, TEMPO_MAX_URGENCE)
        y2 = etirer(y, sr, tempo)
        pos = max(debut, curseur)
        if pos + len(y2) / sr > w["fin"] + 0.05:
            # on avance le départ au début de la fenêtre si possible
            pos = max(w["debut"], curseur)
        fin_seg = pos + len(y2) / sr
        if fin_seg > w["fin"] + 0.15:
            statut = "deborde"
        i0 = int(pos * sr)
        if i0 + len(y2) > len(sortie):
            sortie = np.concatenate([sortie, np.zeros(i0 + len(y2) - len(sortie), dtype=np.float32)])
        sortie[i0:i0 + len(y2)] += y2
        curseur = fin_seg + 0.05
        rapport["segments"].append({"texte": texte, "cible_s": round(cible, 2), "brut_s": round(lg, 2),
                                    "tempo": round(tempo, 3), "place_a": round(pos, 2), "fin": round(fin_seg, 2),
                                    "fenetre": [w["debut"], w["fin"]]})
    rapport["duree_fr"] = round(len(sortie) / sr, 3)
    rapport["statut"] = statut
    vides = [w for w in fen if not nettoyer_brut(w["texte_fr"]) and w["parole_s"] > 0.5]
    if vides:
        rapport["fenetres_parlees_sans_texte"] = [[w["debut"], w["fin"]] for w in vides]
    return sortie, sr, rapport
