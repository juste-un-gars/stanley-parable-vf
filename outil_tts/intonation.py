"""Essai « fiche d'intonation » : garder le jeu de l'anglais dans une version IA française (sans cloner la voix).

Trois étapes, dans l'environnement CosyVoice (outil_tts\\cosyvoice\\.venv) :
  1. analyser : sur la voix ANGLAISE, mots horodatés (Whisper), hauteur et volume par mot (librosa)
                -> mots appuyés, pauses, débit, ambitus, fin de phrase montante ou descendante ;
  2. annoter  : une IA de texte locale (Ollama, qwen3:8b) reporte les mots appuyés et les pauses sur le texte
                FRANÇAIS officiel (balises CosyVoice <strong>, [breath], ponctuation) et choisit l'émotion ;
  3. generer  : avec la voix du projet (voix active du studio), trois versions par réplique :
                A = simple (comme le bouton « Version IA » du studio, neutre)
                B = avec la fiche (émotion + texte balisé)
                C = avec la fiche, 4 tirages, on garde celui dont le rythme et la mélodie ressemblent le plus à l'anglais.
  Puis une page d'écoute : Test_Voix\\Intonation\\ecoute.html

  outil_tts\\cosyvoice\\.venv\\Scripts\\python.exe outil_tts\\intonation.py tout [répliques…]
  (ou une seule étape : analyser / annoter / generer, qui reprend Test_Voix\\Intonation\\fiches.json)
La voix anglaise sert seulement de MESURE (rythme, appuis, pauses) : elle n'est jamais donnée au modèle de voix.
"""
import csv, html, json, os, re, shutil, sys, time, urllib.request

import numpy as np

PROJET = r"D:\SousTitresSTANLEY"
OUTIL_TTS = os.path.join(PROJET, "outil_tts")
INDEX = os.path.join(PROJET, r"SousTitres_FR\index_repliques.csv")
VOIX_EN = os.path.join(PROJET, r"AssetRipper_export_20261123_085409\ExportedProject\Assets\_TSP_UD_Release\audio\voice")
SORTIE = os.path.join(PROJET, r"Test_Voix\Intonation")
MODELES = os.path.join(OUTIL_TTS, "modeles")
REPO_COSY = os.path.join(OUTIL_TTS, "cosyvoice")
BASE_STUDIO = os.path.join(PROJET, r"Studio_donnees\studio.sqlite")
OLLAMA = "http://127.0.0.1:11434/api/generate"
MODELE_TEXTE = "qwen3:8b"

REPLIQUES_ESSAI = [
    "voice_Countdown_07",                          # ironie
    "voice_Countdown_02",                          # calme, condescendant
    "voice_Con1-2_00",                             # se reprend
    "voice_Con1-3_00",                             # colère, panique
    "voice_Con1-4_04",                             # ordre sec
    "voice_Countdown_06",                          # hésitations « hmm »
    "voice_Apartment_1_01",                        # moqueur
    "voice_Apartment_1_02",                        # posé
    "voice_Broomcloset_1_extrabucket_part1_03",    # encourageant
    "voice_Broomcloset_1_extrabucket_part5_00",    # enjoué
]

MOTS_VIDES = set("""a an the to of and or but is are was were be been it its it's i i'm you you're your he she we they
 me my him her us them this that these those in on at for with as by from so do does did not no yes oh ah um uh
 will would can could should have has had just there here what which who""".split())

SR = 16000
HOP = 160                   # 10 ms


def emotions():
    """Mêmes consignes d'émotion que le studio (CosyVoice3), lues dans studio\\serveur.py pour ne pas les recopier."""
    src = open(os.path.join(PROJET, "studio", "serveur.py"), encoding="utf-8").read()
    bloc = src[src.index("EMOTIONS = {"):]
    bloc = bloc[:bloc.index("\n}") + 2]
    espace = {}
    exec(bloc, espace)
    return espace["EMOTIONS"]


EMOTIONS = emotions()


# ---------------------------------------------------------------- données
def charger_index():
    reps = {}
    for r in csv.DictReader(open(INDEX, encoding="utf-8-sig"), delimiter=";"):
        nom = os.path.splitext(os.path.basename(r["fichier_txt"]))[0]
        dossier = os.path.dirname(r["fichier_txt"]).replace("/", os.sep)
        reps[nom] = {"audio_en": os.path.join(VOIX_EN, dossier, r["fichier_audio_original"]),
                     "fr_brut": r["texte_fr_brut"], "en_brut": r["texte_en_brut"], "didascalies": r["didascalies"]}
    return reps


def propre(brut):
    s = re.sub(r"<split=[\d.]+>", " ", brut or "")
    s = re.sub(r"<[^>]*>", "", s)
    s = re.sub(r"\*[^*\n]+\*", "", s)
    return re.sub(r"\s+", " ", s.replace("\u00a0", " ")).strip()


def charger_audio(chemin):
    import librosa
    y, _ = librosa.load(chemin, sr=SR, mono=True)
    return y.astype(np.float32)


def courbes(y):
    """Volume (dB) et hauteur (demi-tons, NaN = non voisé), une valeur toutes les 10 ms."""
    import librosa
    rms = librosa.feature.rms(y=y, frame_length=640, hop_length=HOP)[0]
    db = 20 * np.log10(rms + 1e-6)
    f0, voise, _ = librosa.pyin(y, fmin=55, fmax=320, sr=SR, frame_length=1024, hop_length=HOP)
    st = 12 * np.log2(f0 / 55.0)
    st[~voise] = np.nan
    n = min(len(db), len(st))
    return db[:n], st[:n]


def zscore(v):
    v = np.asarray(v, float)
    s = np.nanstd(v)
    return (v - np.nanmean(v)) / s if s > 1e-6 else v * 0


# ---------------------------------------------------------------- 1. analyse de l'anglais
def analyser(noms, reps):
    import torch, whisper
    print("Chargement de Whisper (medium.en)…", flush=True)
    m = whisper.load_model("medium.en", download_root=os.path.join(MODELES, "whisper"))
    fiches = {}
    for nom in noms:
        r = reps[nom]
        en = propre(r["en_brut"])
        res = m.transcribe(r["audio_en"], language="en", word_timestamps=True, initial_prompt=en, condition_on_previous_text=False)
        mots = [{"mot": w["word"].strip(), "debut": round(w["start"], 2), "fin": round(w["end"], 2)}
                for s in res["segments"] for w in s.get("words", []) if w["word"].strip()]
        y = charger_audio(r["audio_en"])
        db, st = courbes(y)
        med_st = np.nanmedian(st)
        for w in mots:
            a = int(w["debut"] * 100)
            b = max(int(w["fin"] * 100), a + 1)
            w["volume"] = float(np.max(db[a:b])) if a < len(db) else np.nan
            seg = st[a:b] if a < len(st) else np.array([np.nan])
            w["hauteur"] = float(np.nanmax(seg) - med_st) if np.any(~np.isnan(seg)) else np.nan
            lettres = max(1, len(re.sub(r"[^A-Za-z]", "", w["mot"])))
            w["lenteur"] = (w["fin"] - w["debut"]) / lettres
        # score d'appui : plus fort, plus haut, plus long que le reste de la réplique (mots pleins seulement)
        sc = np.nan_to_num(zscore([w["volume"] for w in mots])) + np.nan_to_num(zscore([w["hauteur"] for w in mots])) \
            + 0.5 * np.nan_to_num(zscore([w["lenteur"] for w in mots]))
        pleins = [i for i, w in enumerate(mots) if re.sub(r"[^a-z']", "", w["mot"].lower()) not in MOTS_VIDES]
        maxi = max(1, len(mots) // 6)
        appuyes = sorted([i for i in pleins if sc[i] > 1.0], key=lambda i: -sc[i])[:maxi]
        for i, w in enumerate(mots):
            w["score"] = round(float(sc[i]), 2)
            w["appuye"] = i in appuyes
            for k in ("volume", "hauteur", "lenteur"):
                w[k] = None if w[k] is None or np.isnan(w[k]) else round(float(w[k]), 2)
        pauses = [{"apres": mots[i]["mot"], "index": i, "duree": round(mots[i + 1]["debut"] - mots[i]["fin"], 2)}
                  for i in range(len(mots) - 1) if mots[i + 1]["debut"] - mots[i]["fin"] > 0.25]
        voise = st[~np.isnan(st)]
        fin_montante = None
        if mots:
            a = int(max(mots[-1]["fin"] - 0.4, mots[-1]["debut"]) * 100)
            queue = st[a:int(mots[-1]["fin"] * 100)]
            queue = queue[~np.isnan(queue)]
            if len(queue) > 5:
                fin_montante = bool(np.polyfit(np.arange(len(queue)), queue, 1)[0] * 30 > 1.5)
        parle = sum(w["fin"] - w["debut"] for w in mots)
        fiches[nom] = {
            "nom": nom, "duree": round(len(y) / SR, 2), "en": en, "fr": propre(r["fr_brut"]), "didascalies": r["didascalies"],
            "mots": mots, "pauses": pauses,
            "debit_mots_s": round(len(mots) / parle, 2) if parle else None,
            "ambitus_demitons": round(float(np.percentile(voise, 90) - np.percentile(voise, 10)), 1) if len(voise) else None,
            "fin_montante": fin_montante,
            "rire": bool(re.search(r"laugh|ha ?ha", r["en_brut"], re.I)),
        }
        appuis = ", ".join(mots[i]["mot"] for i in sorted(appuyes))
        print(f"  {nom}: {len(mots)} mots, appuis [{appuis}], {len(pauses)} pause(s)", flush=True)
    del m
    torch.cuda.empty_cache()
    return fiches


# ---------------------------------------------------------------- 2. report sur le français (Ollama)
def en_marque(f):
    """Anglais avec *appuis* et [pause 0.6 s], pour l'IA de texte."""
    out = []
    pauses = {p["index"]: p["duree"] for p in f["pauses"]}
    for i, w in enumerate(f["mots"]):
        out.append(f"*{w['mot']}*" if w["appuye"] else w["mot"])
        if i in pauses:
            out.append(f"[pause {pauses[i]:.1f} s]")
    return " ".join(out)


def mots_de(t):
    t = re.sub(r"<[^>]*>|\[[a-z]+\]", " ", t)
    return re.findall(r"[0-9A-Za-zÀ-ÿœŒ]+", t.lower())


CONSIGNE = """Tu prépares une réplique pour une synthèse vocale française qui doit imiter le JEU d'acteur de la version anglaise.
On te donne la réplique anglaise telle qu'elle est jouée : les mots appuyés sont entre *astérisques*, les silences sont notés [pause X s].
On te donne aussi la traduction française officielle, qu'il est INTERDIT de reformuler.

Réponds en JSON : {"emotion": "...", "texte": "...", "explication": "..."}
- "emotion" : une seule valeur parmi neutre, joyeux, fort, colere, triste, doux. Choisis neutre sauf si le jeu est clairement marqué.
  Indices : %s
- "texte" : le texte français EXACT, mot pour mot, dans lequel tu peux seulement :
  * entourer de <strong></strong> le ou les mots français qui correspondent aux mots appuyés en anglais (au plus %d) ;
  * ajouter une virgule ou « … » là où l'anglais a une pause, si elle tombe au même endroit du sens ;
  * ajouter [breath] avant une pause longue (plus de 0,8 s) ;
  * ajouter [laughter] seulement si l'anglais contient un rire.
  Ne change, n'ajoute et n'enlève aucun mot.
- "explication" : une phrase courte en français sur le jeu de la réplique."""


def ollama(prompt):
    req = urllib.request.Request(OLLAMA, data=json.dumps({
        "model": MODELE_TEXTE, "prompt": prompt, "format": "json", "stream": False, "think": False,
        "options": {"temperature": 0.2, "num_ctx": 4096}, "keep_alive": "2m"}).encode(), headers={"Content-Type": "application/json"})
    return json.loads(json.loads(urllib.request.urlopen(req, timeout=300).read())["response"])


def annoter(fiches):
    for nom, f in fiches.items():
        indices = []
        if f["ambitus_demitons"] is not None:
            indices.append(f"ambitus de la voix {f['ambitus_demitons']} demi-tons (moins de 6 = posé, plus de 10 = très animé)")
        if f["debit_mots_s"]:
            indices.append(f"débit {f['debit_mots_s']} mots/s (3 = calme, plus de 4 = rapide)")
        if f["fin_montante"] is not None:
            indices.append("fin de phrase montante" if f["fin_montante"] else "fin de phrase descendante")
        if f["didascalies"]:
            indices.append("didascalie : " + f["didascalies"])
        nb = max(1, sum(w["appuye"] for w in f["mots"]))
        prompt = (CONSIGNE % ("; ".join(indices) or "aucun", nb)
                  + f"\n\nAnglais joué : {en_marque(f)}\nFrançais officiel : {f['fr']}\n")
        res, ok = {}, False
        for essai in range(3):
            try:
                res = ollama(prompt + ("" if not essai else "\nATTENTION : ta réponse précédente changeait des mots. Garde EXACTEMENT les mots du français officiel."))
            except Exception as e:
                print(f"  {nom}: Ollama a échoué ({e})", flush=True)
                continue
            if mots_de(res.get("texte", "")) == mots_de(f["fr"]):
                ok = True
                break
        emo = res.get("emotion") if res.get("emotion") in EMOTIONS else "neutre"
        texte = res.get("texte") if ok else f["fr"]
        texte = re.sub(r"<(?!/?strong>)[^>]*>", "", texte)                     # seules balises admises
        if not f["rire"]:
            texte = texte.replace("[laughter]", "")
        f["annotation"] = {"emotion": emo, "texte": re.sub(r"\s+", " ", texte).strip(), "explication": res.get("explication", ""),
                           "texte_respecte": ok}
        print(f"  {nom}: [{emo}] {f['annotation']['texte']}" + ("" if ok else "  (texte non respecté : texte officiel gardé)"), flush=True)
    urllib.request.urlopen(urllib.request.Request(OLLAMA, data=json.dumps(
        {"model": MODELE_TEXTE, "keep_alive": 0}).encode(), headers={"Content-Type": "application/json"}))   # libère la carte graphique


# ---------------------------------------------------------------- 3. génération et choix
def voix_active():
    import sqlite3
    c = sqlite3.connect(BASE_STUDIO)
    r = c.execute("SELECT valeur FROM reglage WHERE cle='voix_active'").fetchone()
    vid = int(r[0]) if r else 1
    nom = c.execute("SELECT nom FROM voix WHERE id=?", (vid,)).fetchone()[0]
    d = os.path.join(PROJET, r"Studio_donnees\voix", f"v{vid}")
    return nom, os.path.join(d, "reference.wav"), open(os.path.join(d, "reference.txt"), encoding="utf-8").read().strip()


def charger_cosyvoice():
    import logging
    for p in (OUTIL_TTS, REPO_COSY, os.path.join(REPO_COSY, "third_party", "Matcha-TTS")):
        if p not in sys.path:
            sys.path.insert(0, p)
    ici = os.getcwd()
    os.chdir(REPO_COSY)
    try:
        from cosyvoice.cli.cosyvoice import AutoModel
        logging.disable(logging.INFO)
        return AutoModel(model_dir=os.path.join(MODELES, "Fun-CosyVoice3-0.5B"))
    finally:
        os.chdir(ici)


def preparer_texte(t):
    """Même normalisation que le studio, en protégeant les balises CosyVoice."""
    if OUTIL_TTS not in sys.path:
        sys.path.insert(0, OUTIL_TTS)
    from texte_tts import nettoyer_brut
    gardes = {}

    def garde(m):
        k = f"QQ{len(gardes)}QQ"
        gardes[k] = m.group(0)
        return f" {k} "
    t = re.sub(r"</?strong>|\[(breath|laughter)\]", garde, t)
    t = nettoyer_brut(t)
    for k, v in gardes.items():
        # garder un espace entre la balise et les mots voisins : sinon « <strong>n'est-ce</strong>pas » fait un seul mot
        t = re.sub(rf"\s*{k}\s*", " <strong>" if v == "<strong>" else "</strong> " if v == "</strong>" else f" {v} ", t, flags=re.I)
    t = re.sub(r"<strong>\s+", "<strong>", t)
    t = re.sub(r"\s+</strong>", "</strong>", t)
    return re.sub(r"\s+", " ", t).strip()


def ressemblance(y_fr, db_en, st_en):
    """Note : rythme, pauses et mélodie de la version française comparés à l'anglais (durées ramenées à 100 points)."""
    db_fr, st_fr = courbes(y_fr)

    def zone(db):
        actif = np.flatnonzero(db > db.max() - 35)
        return (actif[0], actif[-1] + 1) if len(actif) else (0, len(db))

    def norm(v, a, b, n=100):
        v = np.asarray(v[a:b], float)
        x = np.arange(len(v))
        ok = ~np.isnan(v)
        if ok.sum() < 5:
            return None
        v = np.interp(x, x[ok], v[ok])
        v = np.convolve(v, np.ones(9) / 9, mode="same")
        return zscore(np.interp(np.linspace(0, len(v) - 1, n), x, v))

    def corr(a, b):
        return 0.0 if a is None or b is None else float(np.clip(np.corrcoef(a, b)[0, 1], -1, 1))

    def silences(db, a, b):
        bas = db[a:b] < db[a:b].max() - 30
        out, k = [], 0
        while k < len(bas):
            if bas[k]:
                j = k
                while j < len(bas) and bas[j]:
                    j += 1
                if j - k >= 20:                         # silences de 200 ms et plus
                    out.append((k + j) / 2 / (b - a))
                k = j
            else:
                k += 1
        return out

    ae, be = zone(db_en)
    af, bf = zone(db_fr)
    c_vol = corr(norm(db_en, ae, be), norm(db_fr, af, bf))
    c_mel = corr(norm(st_en, ae, be), norm(st_fr, af, bf))
    pe, pf = silences(db_en, ae, be), silences(db_fr, af, bf)
    if not pe and not pf:
        c_pau = 1.0
    else:
        manque = sum(min([abs(p - q) for q in pf] or [0.5]) for p in pe) + sum(min([abs(p - q) for q in pe] or [0.5]) for p in pf)
        c_pau = max(0.0, 1 - manque / max(1, len(pe) + len(pf)) * 3)
    ecart_duree = abs(len(y_fr) - len(db_en) * HOP) / (len(db_en) * HOP)
    note = 0.35 * (c_mel + 1) / 2 + 0.35 * (c_vol + 1) / 2 + 0.3 * c_pau - 0.8 * max(0, ecart_duree - 0.05)
    return round(float(note), 3), {"melodie": round(c_mel, 2), "volume": round(c_vol, 2), "pauses": round(c_pau, 2),
                                   "ecart_duree": round(ecart_duree, 3)}


def generer(fiches, reps):
    import soundfile as sf, torch, librosa
    nom_voix, ref_wav, ref_txt = voix_active()
    print(f"Voix : {nom_voix}. Chargement de CosyVoice3…", flush=True)
    cv = charger_cosyvoice()
    sr = cv.sample_rate

    def dire(texte, emotion, vitesse, graine):
        torch.manual_seed(graine)
        if EMOTIONS[emotion]:
            it = cv.inference_instruct2(texte, EMOTIONS[emotion], ref_wav, stream=False, speed=vitesse, text_frontend=False)
        else:
            it = cv.inference_zero_shot(texte, f"You are a helpful assistant.<|endofprompt|>{ref_txt}", ref_wav,
                                        stream=False, speed=vitesse, text_frontend=False)
        return torch.cat([o["tts_speech"] for o in it], dim=1).squeeze(0).cpu().numpy()

    def calee(texte, emotion, cible, graine=1):
        """Comme le studio : jusqu'à 4 essais de vitesse pour viser la durée anglaise."""
        essais, v = [], 1.0
        for k in range(4):
            try:
                w = dire(texte, emotion, v, graine + k)
            except RuntimeError:
                continue
            d = len(w) / sr
            essais.append((abs(d - cible), v, w))
            if abs(d - cible) / cible < 0.05:
                break
            v = min(max(v * d / cible, 0.8), 1.3)
        _, v, w = min(essais, key=lambda e: e[0])
        return w, v

    for nom, f in fiches.items():
        t0 = time.time()
        d = os.path.join(SORTIE, nom)
        os.makedirs(d, exist_ok=True)
        shutil.copy2(reps[nom]["audio_en"], os.path.join(d, "anglais.ogg"))
        db_en, st_en = courbes(charger_audio(reps[nom]["audio_en"]))
        cible = f["duree"]
        res = {}

        def note_de(w):
            return ressemblance(librosa.resample(w.astype(np.float32), orig_sr=sr, target_sr=SR), db_en, st_en)

        def garder(cle, w, v, extra=None):
            note, det = note_de(w)
            sf.write(os.path.join(d, f"{cle}.wav"), w, sr, subtype="PCM_16")
            res[cle] = {"note": note, "detail": det, "vitesse": round(v, 3), "duree": round(len(w) / sr, 2), **(extra or {})}

        w, v = calee(preparer_texte(f["fr"]), "neutre", cible)
        garder("A_simple", w, v)
        a = f["annotation"]
        tb = preparer_texte(a["texte"])
        w, vb = calee(tb, a["emotion"], cible, graine=11)
        garder("B_fiche", w, vb)
        tirages = []
        for g in (101, 202, 303, 404):
            try:
                w = dire(tb, a["emotion"], vb, g)
            except RuntimeError:
                continue
            tirages.append((note_de(w)[0], g, w))
        _, g, w = max(tirages, key=lambda x: x[0])
        garder("C_meilleure", w, vb, {"tirages": [round(t[0], 3) for t in tirages]})
        f["resultats"] = res
        f["texte_genere"] = tb
        print(f"  {nom}: A {res['A_simple']['note']}  B {res['B_fiche']['note']}  C {res['C_meilleure']['note']}"
              f"  ({time.time() - t0:.0f} s)", flush=True)
    return nom_voix


# ---------------------------------------------------------------- page d'écoute
def page(fiches, nom_voix):
    e = html.escape
    lignes = []
    for nom, f in fiches.items():
        a, r = f["annotation"], f.get("resultats", {})
        pauses = {p["index"]: p["duree"] for p in f["pauses"]}
        en = " ".join((f"<b class='appui'>{e(w['mot'])}</b>" if w["appuye"] else e(w["mot"]))
                      + (f" <span class='pause'>‖{pauses[i]:.1f}s</span>" if i in pauses else "")
                      for i, w in enumerate(f["mots"]))
        fr = e(f.get("texte_genere", a["texte"])).replace("&lt;strong&gt;", "<b class='appui'>").replace("&lt;/strong&gt;", "</b>")
        meilleur = max(r, key=lambda k: r[k]["note"]) if r else None

        def lecteur(cle, titre):
            x = r.get(cle)
            if not x:
                return ""
            dt = x["detail"]
            return (f"<div class='v {'top' if cle == meilleur else ''}'><div class='t'>{titre}</div>"
                    f"<audio controls preload='none' src='{e(nom)}/{cle}.wav'></audio>"
                    f"<div class='n'>ressemblance {x['note']:.2f} · mélodie {dt['melodie']:+.2f} · volume {dt['volume']:+.2f} · pauses {dt['pauses']:.2f}"
                    f"<br>{x['duree']:.2f} s · vitesse ×{x['vitesse']:.2f}</div></div>")
        fin = "montante" if f["fin_montante"] else "descendante" if f["fin_montante"] is not None else "?"
        alerte = "" if a["texte_respecte"] else "<p class='aide'>⚠ l'IA de texte a modifié des mots : texte officiel gardé, sans balises</p>"
        lignes.append(f"""<section><h2>{e(nom.replace('voice_', ''))} <span class='emo'>{e(a['emotion'])}</span></h2>
          <p class='en'>{en}</p><p class='aide'>{e(a['explication'])} · débit {f['debit_mots_s']} mots/s · ambitus {f['ambitus_demitons']} demi-tons · fin {fin}</p>
          <p class='fr'>{fr}</p>{alerte}
          <div class='grille'><div class='v'><div class='t'>Anglais (référence)</div><audio controls preload='none' src='{e(nom)}/anglais.ogg'></audio>
          <div class='n'>{f['duree']:.2f} s</div></div>
          {lecteur('A_simple', 'A · simple (comme le studio)')}{lecteur('B_fiche', 'B · avec la fiche')}{lecteur('C_meilleure', 'C · fiche + meilleur de 4')}</div></section>""")
    doc = f"""<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><title>Essai fiche d'intonation</title>
<style>body{{background:#15171c;color:#e6e8ee;font:15px/1.5 "Segoe UI",sans-serif;max-width:1300px;margin:0 auto;padding:20px}}
section{{background:#1e2129;border:1px solid #333846;border-radius:10px;padding:12px 16px;margin:14px 0}}
h2{{margin:0 0 6px;font:600 16px Consolas,monospace}} .emo{{font:12px "Segoe UI";background:#262a34;border:1px solid #333846;border-radius:9px;padding:1px 8px;color:#f2c14e}}
.en{{color:#9aa1b2;margin:4px 0}} .fr{{font-size:16px;margin:6px 0}} .appui{{color:#f2c14e}} .pause{{color:#e5534b;font-size:12px}}
.aide{{color:#9aa1b2;font-size:12.5px;margin:2px 0}} .grille{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:8px}}
.v{{background:#262a34;border:1px solid #333846;border-radius:8px;padding:8px}} .v.top{{border-color:#57ab5a}} .t{{font-weight:600;font-size:13px}}
.n{{color:#9aa1b2;font-size:12px}} audio{{width:100%;height:32px}}</style>
<h1>Essai « fiche d'intonation » — voix « {e(nom_voix)} »</h1>
<p class="aide">Mots en jaune = appuis mesurés sur l'anglais (et reportés sur le français) · ‖ = pause mesurée.
La « ressemblance » est une note automatique (rythme, volume, mélodie, pauses comparés à l'anglais) : c'est ton oreille qui décide.
Encadré vert = meilleure note des trois.</p>
{''.join(lignes)}</html>"""
    f = os.path.join(SORTIE, "ecoute.html")
    open(f, "w", encoding="utf-8").write(doc)
    return f


def main():
    etape = sys.argv[1] if len(sys.argv) > 1 else "tout"
    noms = sys.argv[2:] or REPLIQUES_ESSAI
    reps = charger_index()
    os.makedirs(SORTIE, exist_ok=True)
    fj = os.path.join(SORTIE, "fiches.json")
    fiches = json.load(open(fj, encoding="utf-8")) if os.path.exists(fj) and etape != "tout" else {}
    if etape in ("tout", "analyser"):
        fiches = analyser(noms, reps)
        json.dump(fiches, open(fj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if etape in ("tout", "annoter"):
        annoter(fiches)
        json.dump(fiches, open(fj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if etape in ("tout", "generer"):
        nom_voix = generer(fiches, reps)
        json.dump(fiches, open(fj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("Page d'écoute :", page(fiches, nom_voix), flush=True)


if __name__ == "__main__":
    main()
