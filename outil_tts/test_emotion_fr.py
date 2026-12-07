"""Essai : donner une émotion à la voix IA SANS accent anglais.

Constat (essai d'intonation du 2026-12-07) : les consignes d'émotion apprises par CosyVoice3 (colère, fort, joyeux…)
sont écrites en anglais ou en chinois et donnent un accent anglais ; le neutre n'en a pas.

Trois versions par réplique, calées sur la durée anglaise :
  N = neutre (référence de la voix du projet), comme aujourd'hui ;
  F = consigne d'émotion écrite en français, qui précise la langue et l'accent ;
  E = émotion « par l'exemple » : la référence donnée au modèle est un extrait en français, dans la voix du narrateur,
      qui EST en colère (ta prise de Con1-3_00 convertie). Aucun clonage : c'est ta voix transformée en voix inventée.

  outil_tts\\cosyvoice\\.venv\\Scripts\\python.exe outil_tts\\test_emotion_fr.py
Résultat : Test_Voix\\Emotion_FR\\ecoute.html
"""
import html, os, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intonation as I

SORTIE = os.path.join(I.PROJET, r"Test_Voix\Emotion_FR")
REF_COLERE = os.path.join(I.PROJET, r"Test_Voix\Conversion\voice_Con1-3_00__direct.wav")
REF_COLERE_TEXTE = "Non ! Non, non, non ! Pas la droite ! Comment ai-je pu dire que c'était à droite ? Qu'est-ce qui m'a pris ?"
CONSIGNE_FR = ("You are a helpful assistant. Parle uniquement en français, avec un accent français natif, "
               "sur un ton très énervé et fort, comme un narrateur exaspéré.<|endofprompt|>")
REPLIQUES = ["voice_Apartment_1_01", "voice_Con1-4_04", "voice_Broomcloset_1_extrabucket_part1_03"]


def main():
    import soundfile as sf, torch
    reps = I.charger_index()
    nom_voix, ref_wav, ref_txt = I.voix_active()
    print(f"Voix : {nom_voix}. Chargement de CosyVoice3…", flush=True)
    cv = I.charger_cosyvoice()
    sr = cv.sample_rate

    def zero_shot(texte, wav, txt, v, g):
        torch.manual_seed(g)
        it = cv.inference_zero_shot(texte, f"You are a helpful assistant.<|endofprompt|>{txt}", wav,
                                    stream=False, speed=v, text_frontend=False)
        return torch.cat([o["tts_speech"] for o in it], dim=1).squeeze(0).cpu().numpy()

    def consigne(texte, v, g):
        torch.manual_seed(g)
        it = cv.inference_instruct2(texte, CONSIGNE_FR, ref_wav, stream=False, speed=v, text_frontend=False)
        return torch.cat([o["tts_speech"] for o in it], dim=1).squeeze(0).cpu().numpy()

    def calee(fn, cible):
        essais, v = [], 1.0
        for k in range(4):
            try:
                w = fn(v, 7 + k)
            except RuntimeError:
                continue
            d = len(w) / sr
            essais.append((abs(d - cible), v, w))
            if abs(d - cible) / cible < 0.05:
                break
            v = min(max(v * d / cible, 0.8), 1.3)
        _, v, w = min(essais, key=lambda e: e[0])
        return w, v

    os.makedirs(SORTIE, exist_ok=True)
    blocs = []
    for nom in REPLIQUES:
        t0 = time.time()
        r = reps[nom]
        d = os.path.join(SORTIE, nom)
        os.makedirs(d, exist_ok=True)
        shutil.copy2(r["audio_en"], os.path.join(d, "anglais.ogg"))
        cible = len(I.charger_audio(r["audio_en"])) / I.SR
        texte = I.preparer_texte(I.propre(r["fr_brut"]))
        versions = {
            "N_neutre": calee(lambda v, g: zero_shot(texte, ref_wav, ref_txt, v, g), cible),
            "F_consigne_fr": calee(lambda v, g: consigne(texte, v, g), cible),
            "E_exemple_colere": calee(lambda v, g: zero_shot(texte, REF_COLERE, REF_COLERE_TEXTE, v, g), cible),
        }
        for cle, (w, v) in versions.items():
            sf.write(os.path.join(d, f"{cle}.wav"), w, sr, subtype="PCM_16")
        print(f"  {nom}: " + "  ".join(f"{k} {len(w) / sr:.2f}s ×{v:.2f}" for k, (w, v) in versions.items())
              + f"  (anglais {cible:.2f}s, {time.time() - t0:.0f} s)", flush=True)
        e = html.escape
        titres = {"N_neutre": "N · neutre (comme aujourd'hui)", "F_consigne_fr": "F · consigne en français",
                  "E_exemple_colere": "E · par l'exemple (extrait en colère)"}
        cases = "".join(f"<div class='v'><div class='t'>{titres[k]}</div><audio controls preload='none' src='{e(nom)}/{k}.wav'></audio>"
                        f"<div class='n'>{len(w) / sr:.2f} s · vitesse ×{v:.2f}</div></div>" for k, (w, v) in versions.items())
        blocs.append(f"<section><h2>{e(nom.replace('voice_', ''))}</h2><p class='en'>{e(I.propre(r['en_brut']))}</p>"
                     f"<p class='fr'>{e(texte)}</p><div class='grille'><div class='v'><div class='t'>Anglais</div>"
                     f"<audio controls preload='none' src='{e(nom)}/anglais.ogg'></audio><div class='n'>{cible:.2f} s</div></div>{cases}</div></section>")
    shutil.copy2(REF_COLERE, os.path.join(SORTIE, "exemple_colere.wav"))
    page = f"""<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><title>Essai émotion sans accent</title>
<style>body{{background:#15171c;color:#e6e8ee;font:15px/1.5 "Segoe UI",sans-serif;max-width:1300px;margin:0 auto;padding:20px}}
section{{background:#1e2129;border:1px solid #333846;border-radius:10px;padding:12px 16px;margin:14px 0}}
h2{{margin:0 0 6px;font:600 16px Consolas,monospace}} .en{{color:#9aa1b2;margin:4px 0}} .fr{{font-size:16px;margin:6px 0}}
.aide{{color:#9aa1b2;font-size:13px}} .grille{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:8px}}
.v{{background:#262a34;border:1px solid #333846;border-radius:8px;padding:8px}} .t{{font-weight:600;font-size:13px}}
.n{{color:#9aa1b2;font-size:12px}} audio{{width:100%;height:32px}}</style>
<h1>Émotion sans accent anglais — voix « {html.escape(nom_voix)} »</h1>
<p class="aide">L'extrait en colère donné en exemple pour E (ta prise de Con1-3_00, convertie dans la voix du narrateur) :</p>
<audio controls preload="none" src="exemple_colere.wav" style="width:400px"></audio>
{''.join(blocs)}</html>"""
    open(os.path.join(SORTIE, "ecoute.html"), "w", encoding="utf-8").write(page)
    print("Page d'écoute :", os.path.join(SORTIE, "ecoute.html"), flush=True)


if __name__ == "__main__":
    main()
