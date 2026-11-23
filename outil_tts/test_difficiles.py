"""Test de l'outil sur des répliques difficiles -> D:\\SousTitresSTANLEY\\Test_Voix\\difficiles
Même réglages que generer_voix.py (voix fixe, température 0.6, jusqu'à 4 prises, découpage des longues)."""
import os, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import generer_voix as gv

OUT = r"D:\SousTitresSTANLEY\Test_Voix\difficiles"
NOMS = sys.argv[1:] or [
    "voice_Intro_2_06", "voice_Con1-1_00", "voice_Con1-3_02", "voice_Con1-4_01", "voice_Apartment_1_00",
    "voice_ach430_11_00", "voice_ach430_12_00", "voice_417_a_02",
    "voice_ud_goodjobyoumadeittothebottomofthemindcontrolfacility",
]

def main():
    os.makedirs(OUT, exist_ok=True)
    reps = {r["nom"]: r for r in gv.charger_repliques()}
    g = gv.Generateur()
    for n in NOMS:
        r = reps[n]
        morceaux = gv.decouper(r["texte"])
        best = None
        t0 = time.time()
        for prise in range(1, gv.PRISES_MAX + 1):
            wavs, sr = g.synth(morceaux)
            audio = gv.recoller(wavs, sr)
            hz = g.hauteur(audio, sr)
            ecart = abs(hz - g.cible)
            if best is None or ecart < best[0]:
                best = (ecart, hz, audio, sr, prise)
            if ecart <= gv.TOLERANCE_HZ:
                break
        ecart, hz, audio, sr, prise = best
        gv.ecrire(os.path.join(OUT, n + ".wav"), audio, sr)
        print(f"{n}: {hz:.1f} Hz (écart {ecart:.1f}), prise {prise}, {len(audio)/sr:.1f}s, "
              f"{len(morceaux)} morceau(x), {time.time()-t0:.0f}s\n   texte lu : {r['texte']}", flush=True)

if __name__ == "__main__":
    main()
