"""Studio d'enregistrement local — serveur (V2 : conversion + version IA).

Lancer : studio\\lancer_studio.bat   (ou : outil_tts\\cosyvoice\\.venv\\Scripts\\python.exe studio\\serveur.py)
Puis ouvrir http://localhost:8765

Données :
  lecture seule : SousTitres_FR\\index_repliques.csv, Analyse_EN\\fiches.json, voix anglaises de l'export AssetRipper
  écriture      : Studio_donnees\\studio.sqlite (textes modifiés, notes, prise finale, liste des prises)
                  Studio_donnees\\prises\\<réplique>\\prise_XXX.wav (+ prise_XXX_brut.wav = original avant coupe)
                  Studio_donnees\\versions\\<réplique>\\conversion_priseN_XXX.wav / ia_<émotion>_XXX.wav
                  Studio_donnees\\corbeille\\ (prises et versions supprimées : récupérables)
"""
import csv, io, json, os, re, shutil, sqlite3, sys, time, wave
from contextlib import closing

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

PROJET = r"D:\SousTitresSTANLEY"
INDEX = os.path.join(PROJET, r"SousTitres_FR\index_repliques.csv")
FICHES = os.path.join(PROJET, r"Analyse_EN\fiches.json")
VOIX_EN = os.path.join(PROJET, r"AssetRipper_export_20261123_085409\ExportedProject\Assets\_TSP_UD_Release\audio\voice")
DONNEES = os.path.join(PROJET, "Studio_donnees")
PRISES = os.path.join(DONNEES, "prises")
VERSIONS = os.path.join(DONNEES, "versions")
OUTIL_TTS = os.path.join(PROJET, "outil_tts")
REPO_COSY = os.path.join(OUTIL_TTS, "cosyvoice")
MODELE_COSY = os.path.join(OUTIL_TTS, "modeles", "Fun-CosyVoice3-0.5B")
REF_WAV = os.path.join(OUTIL_TTS, "voix_reference", "narrateur_FR.wav")
REF_TXT = os.path.join(OUTIL_TTS, "voix_reference", "narrateur_FR.txt")
CORBEILLE = os.path.join(DONNEES, "corbeille")
BASE = os.path.join(DONNEES, "studio.sqlite")
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

CARS_PAR_SECONDE = 13.0     # calibré : médiane des caractères FR par seconde de réplique EN (1 861 répliques)
PAUSE_PONCTUATION = 0.0    # déjà inclus dans la calibration ci-dessus
SEUIL_SILENCE_DB = 38

os.makedirs(PRISES, exist_ok=True)
os.makedirs(VERSIONS, exist_ok=True)
os.makedirs(CORBEILLE, exist_ok=True)


# ---------------------------------------------------------------- base de données
def db():
    c = sqlite3.connect(BASE)
    c.row_factory = sqlite3.Row
    return c


with closing(db()) as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS replique (
        nom TEXT PRIMARY KEY,
        texte_fr_modifie TEXT,          -- texte brut FR modifié (avec <split=..>), NULL = texte officiel
        modifie_le TEXT,
        notes TEXT,
        prise_finale INTEGER
    );
    CREATE TABLE IF NOT EXISTS prise (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        fichier TEXT NOT NULL,
        cree_le TEXT NOT NULL,
        duree REAL,
        debut_parole REAL,
        fin_parole REAL,
        texte_fr TEXT                   -- texte utilisé au moment de la prise
    );
    CREATE TABLE IF NOT EXISTS version (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        type TEXT NOT NULL,             -- 'conversion' (prise -> voix du narrateur) ou 'ia' (synthèse CosyVoice3)
        prise_id INTEGER,               -- pour une conversion : la prise d'origine
        emotion TEXT,                   -- pour l'IA : neutre / joyeux / fort / colere / triste / doux
        vitesse REAL,
        fichier TEXT NOT NULL,
        cree_le TEXT NOT NULL,
        duree REAL,
        debut_parole REAL,
        fin_parole REAL,
        texte_fr TEXT
    );
    """)
    cols = [r[1] for r in c.execute("PRAGMA table_info(replique)")]
    if "finale" not in cols:            # V2 : la version finale peut être une prise ou une version ('prise:6', 'version:3')
        c.execute("ALTER TABLE replique ADD COLUMN finale TEXT")
        c.execute("UPDATE replique SET finale = 'prise:' || prise_finale WHERE prise_finale IS NOT NULL")
    c.commit()


# ---------------------------------------------------------------- données du jeu (lecture seule)
def scene_de(cle):
    """Regroupement par scène à partir de la clé (ex. Intro_1_00 -> Intro, ud_narrator_scene4_part1_00 -> ud_narrator_scene4)."""
    k = re.sub(r"^voice_", "", cle)
    k = re.sub(r"(_part\w*|_\d+[a-z]?)(_.*)?$", "", k)
    k = re.sub(r"(_BUCKET|_extrabucket|_bucketalt)$", "", k, flags=re.I)
    k = re.sub(r"-\d+$", "", k)                     # Con1-1 / Con1-2 -> Con1
    return k or cle


def cle_naturelle(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


RE_DIFFICILE = re.compile(r"\b(ha ?ha|hé hé|hi hi|hm+|ah ah)\b", re.I)


def charger():
    rows = list(csv.DictReader(open(INDEX, encoding="utf-8-sig"), delimiter=";"))
    fiches = json.load(open(FICHES, encoding="utf-8")) if os.path.exists(FICHES) else {}
    reps = {}
    for r in rows:
        nom = os.path.splitext(os.path.basename(r["fichier_txt"]))[0]
        dossier = os.path.dirname(r["fichier_txt"]).replace("/", os.sep)
        fiche = fiches.get(nom, {})
        fr = r["texte_fr_brut"]
        motifs = []
        if RE_DIFFICILE.search(r["texte_fr_pour_tts"]) or "laugh" in r["texte_en_brut"].lower():
            motifs.append("rire / onomatopée")
        mots = re.findall(r"[A-Za-zÀ-ÿ]{3,}", r["texte_fr_pour_tts"])
        if mots and sum(m.isupper() for m in mots) / len(mots) > 0.5:
            motifs.append("cri (majuscules)")
        if r["didascalies"]:
            motifs.append("didascalie : " + r["didascalies"][:40])
        if fiche.get("duree", 0) > 30:
            motifs.append("plus de 30 s")
        reps[nom] = {
            "nom": nom, "cle": r["cle_I2"], "scene": scene_de(r["cle_I2"]),
            "audio_en": os.path.join(VOIX_EN, dossier, r["fichier_audio_original"]),
            "fr_officiel": fr, "en": r["texte_en_brut"], "didascalies": r["didascalies"],
            "fiche": fiche, "motifs": motifs,
        }
    return reps


REPLIQUES = charger()
ORDRE = sorted(REPLIQUES, key=lambda n: (cle_naturelle(REPLIQUES[n]["scene"]), cle_naturelle(n)))
print(f"{len(REPLIQUES)} répliques chargées, {sum(1 for r in REPLIQUES.values() if r['fiche'])} avec analyse anglaise.", flush=True)


# ---------------------------------------------------------------- outils texte / audio
def a_lire(brut):
    s = re.sub(r"<split=[\d.]+>", " ", brut or "")
    s = re.sub(r"<[^>]*>", "", s)
    s = re.sub(r"\*[^*\n]+\*", "", s)
    return re.sub(r"\s+", " ", s.replace("\u00a0", " ")).strip()


def estimer_duree(brut):
    t = a_lire(brut)
    if not t:
        return 0.0
    cars = len(re.sub(r"[^\wÀ-ÿ]", "", t))
    return round(cars / CARS_PAR_SECONDE + PAUSE_PONCTUATION * len(re.findall(r"[.!?…]+", t)), 2)


def segments(brut):
    """Texte brut -> [(texte, temps_debut)] selon les <split>."""
    parts = re.split(r"(<split=[\d.]+>)", brut or "")
    segs, t = [], 0.0
    for p in parts:
        m = re.match(r"<split=([\d.]+)>", p)
        if m:
            t = float(m.group(1))
        else:
            segs.append({"texte": p, "debut": t})
    return segs


def zones_parole(y, sr):
    import librosa
    iv = librosa.effects.split(y, top_db=SEUIL_SILENCE_DB, frame_length=1024, hop_length=256)
    return iv / sr


TRAME = 0.02            # s, analyse d'énergie des prises
MARGE_APRES_PAROLE = 0.30   # s de silence gardées après la dernière parole (coupe automatique)
FONDU = 0.05            # s de fondu en fin de prise coupée


def parole_prise(y, sr):
    """Début / fin de parole d'une prise au micro, robuste au bruit de fond de la pièce.
    Seuil = le plus haut de (pic - 30 dB) et (bruit de fond + 8 dB), le bruit de fond étant
    le 10e centile de l'énergie par trame de 20 ms. Les éclats isolés de moins de 60 ms sont ignorés."""
    hop = int(TRAME * sr)
    if len(y) < hop * 3:
        return None, None
    n = len(y) // hop
    rms = np.sqrt(np.mean(y[: n * hop].reshape(n, hop) ** 2, axis=1))
    db = 20 * np.log10(rms + 1e-9)
    if db.max() < -60:
        return None, None
    seuil = max(db.max() - 30.0, np.percentile(db, 10) + 8.0)
    actif = db > seuil
    # ignorer les éclats isolés (clics, souffle) de moins de 3 trames
    idx = np.flatnonzero(actif)
    if not len(idx):
        return None, None
    groupes = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
    groupes = [g for g in groupes if len(g) >= 3] or groupes
    return round(groupes[0][0] * TRAME, 3), round((groupes[-1][-1] + 1) * TRAME, 3)


def brut_de(chemin):
    return chemin[:-4] + "_brut.wav"


def traiter_prise(chemin):
    """Garde l'original en *_brut.wav, coupe la fin après la dernière parole (+ marge, fondu).
    Le début n'est jamais touché : il reste aligné sur le top de la bande rythmo.
    Retourne (durée, début de parole, fin de parole) de la prise coupée."""
    import soundfile as sf
    brut = brut_de(chemin)
    if not os.path.exists(brut):
        shutil.copy2(chemin, brut)
    y, sr = sf.read(brut, dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    debut, fin = parole_prise(y, sr)
    if fin is not None:
        coupe = min(len(y), int((fin + MARGE_APRES_PAROLE) * sr))
        y = y[:coupe].copy()
        nf = min(int(FONDU * sr), len(y))
        y[-nf:] *= np.linspace(1, 0, nf, dtype=np.float32)
    sf.write(chemin, y, sr, subtype="PCM_16")
    return round(len(y) / sr, 3), debut, fin


def etat_ligne(c, nom):
    r = c.execute("SELECT * FROM replique WHERE nom=?", (nom,)).fetchone()
    return dict(r) if r else {"nom": nom, "texte_fr_modifie": None, "modifie_le": None, "notes": "", "prise_finale": None, "finale": None}


def texte_courant(c, nom):
    e = etat_ligne(c, nom)
    return e["texte_fr_modifie"] if e["texte_fr_modifie"] is not None else REPLIQUES[nom]["fr_officiel"]


def maj_etat(c, nom, **champs):
    e = etat_ligne(c, nom)
    e.update(champs)
    c.execute("INSERT OR REPLACE INTO replique (nom, texte_fr_modifie, modifie_le, notes, prise_finale, finale) VALUES (?,?,?,?,?,?)",
              (nom, e["texte_fr_modifie"], e["modifie_le"], e["notes"], None, e["finale"]))
    c.commit()


def statut(nb_prises, finale, probleme):
    if finale:
        return "validee"
    if nb_prises:
        return "enregistree"
    if probleme:
        return "probleme"
    return "a_faire"


def duree_en(rep):
    return rep["fiche"].get("duree")


def fin_parole_en(rep):
    z = rep["fiche"].get("zones_parole") or []
    return z[-1][1] if z else duree_en(rep)


# ---------------------------------------------------------------- API
app = FastAPI(title="Studio doublage Stanley")


def rep_ou_404(nom):
    if nom not in REPLIQUES:
        raise HTTPException(404, "Réplique inconnue")
    return REPLIQUES[nom]


@app.get("/api/repliques")
def liste():
    with closing(db()) as c:
        etats = {r["nom"]: dict(r) for r in c.execute("SELECT * FROM replique")}
        nb = {r["nom"]: r["n"] for r in c.execute("SELECT nom, COUNT(*) n FROM prise GROUP BY nom")}
        nbv = {r["nom"]: r["n"] for r in c.execute("SELECT nom, COUNT(*) n FROM version GROUP BY nom")}
    out = []
    for nom in ORDRE:
        rep = REPLIQUES[nom]
        e = etats.get(nom, {})
        brut = e.get("texte_fr_modifie") if e.get("texte_fr_modifie") is not None else rep["fr_officiel"]
        d_en, est = duree_en(rep), estimer_duree(brut)
        trop_long = bool(d_en and est > d_en * 1.15)
        probleme = bool(rep["motifs"]) or trop_long
        out.append({
            "nom": nom, "scene": rep["scene"], "texte_fr": a_lire(brut), "texte_en": a_lire(rep["en"]),
            "duree_en": d_en, "estimation_fr": est, "trop_long": trop_long, "motifs": rep["motifs"],
            "modifie": e.get("texte_fr_modifie") is not None, "nb_prises": nb.get(nom, 0), "nb_versions": nbv.get(nom, 0),
            "statut": statut(nb.get(nom, 0) + nbv.get(nom, 0), e.get("finale"), probleme),
        })
    return out


@app.get("/api/replique/{nom}")
def detail(nom: str):
    rep = rep_ou_404(nom)
    with closing(db()) as c:
        e = etat_ligne(c, nom)
        prises = [dict(p) for p in c.execute("SELECT * FROM prise WHERE nom=? ORDER BY id", (nom,))]
        versions = [dict(v) for v in c.execute("SELECT * FROM version WHERE nom=? ORDER BY id", (nom,))]
    brut = e["texte_fr_modifie"] if e["texte_fr_modifie"] is not None else rep["fr_officiel"]
    i = ORDRE.index(nom)
    return {
        "nom": nom, "cle": rep["cle"], "scene": rep["scene"], "motifs": rep["motifs"], "didascalies": rep["didascalies"],
        "en_brut": rep["en"], "en_segments": segments(rep["en"]),
        "fr_officiel_brut": rep["fr_officiel"], "fr_officiel_segments": segments(rep["fr_officiel"]),
        "fr_brut": brut, "fr_segments": segments(brut), "modifie": e["texte_fr_modifie"] is not None, "modifie_le": e["modifie_le"],
        "estimation_fr": estimer_duree(brut), "duree_en": duree_en(rep), "fin_parole_en": fin_parole_en(rep),
        "fiche": rep["fiche"], "notes": e["notes"] or "", "finale": e["finale"], "prises": prises, "versions": versions,
        "precedente": ORDRE[i - 1] if i > 0 else None, "suivante": ORDRE[i + 1] if i + 1 < len(ORDRE) else None,
    }


@app.get("/audio/en/{nom}")
def audio_en(nom: str):
    rep = rep_ou_404(nom)
    if not os.path.exists(rep["audio_en"]):
        raise HTTPException(404, "Audio anglais introuvable")
    return FileResponse(rep["audio_en"], media_type="audio/ogg")


@app.put("/api/replique/{nom}/texte")
async def modifier_texte(nom: str, request: Request):
    """Corps JSON : {"segments": ["texte 1", "texte 2", ...]} (mêmes <split> que l'officiel) ou {"revenir": true}."""
    rep = rep_ou_404(nom)
    data = await request.json()
    with closing(db()) as c:
        if data.get("revenir"):
            maj_etat(c, nom, texte_fr_modifie=None, modifie_le=None)
        else:
            segs = data["segments"]
            off = segments(rep["fr_officiel"])
            if len(segs) != len(off):
                raise HTTPException(400, "Nombre de segments différent de l'officiel")
            brut = ""
            for k, (s, o) in enumerate(zip(segs, off)):
                if k:
                    brut += f"<split={o['debut']:g}>"
                brut += s
            if brut == rep["fr_officiel"]:
                maj_etat(c, nom, texte_fr_modifie=None, modifie_le=None)
            else:
                maj_etat(c, nom, texte_fr_modifie=brut, modifie_le=time.strftime("%Y-%m-%d %H:%M:%S"))
    return detail(nom)


@app.put("/api/replique/{nom}/notes")
async def modifier_notes(nom: str, request: Request):
    rep_ou_404(nom)
    data = await request.json()
    with closing(db()) as c:
        maj_etat(c, nom, notes=data.get("notes", ""))
    return {"ok": True}


@app.post("/api/replique/{nom}/prises")
async def ajouter_prise(nom: str, request: Request):
    """Corps : fichier WAV brut (PCM 16 bits) produit par le navigateur."""
    rep_ou_404(nom)
    corps = await request.body()
    if len(corps) < 1000:
        raise HTTPException(400, "Enregistrement vide")
    dossier = os.path.join(PRISES, nom)
    os.makedirs(dossier, exist_ok=True)
    with closing(db()) as c:
        n = c.execute("SELECT COUNT(*) FROM prise WHERE nom=?", (nom,)).fetchone()[0]
        k = n + 1
        while os.path.exists(os.path.join(dossier, f"prise_{k:03d}.wav")):
            k += 1
        fichier = os.path.join(dossier, f"prise_{k:03d}.wav")
        with open(fichier, "wb") as f:
            f.write(corps)
        duree, debut, fin = traiter_prise(fichier)
        cur = c.execute("INSERT INTO prise (nom, fichier, cree_le, duree, debut_parole, fin_parole, texte_fr) VALUES (?,?,?,?,?,?,?)",
                        (nom, os.path.relpath(fichier, DONNEES), time.strftime("%Y-%m-%d %H:%M:%S"), duree, debut, fin,
                         texte_courant(c, nom)))
        c.commit()
        pid = cur.lastrowid
    return {"id": pid, "duree": duree, "debut_parole": debut, "fin_parole": fin}


@app.get("/audio/prise/{pid}")
def audio_prise(pid: int, brut: int = 0):
    """?brut=1 : l'enregistrement original, avant la coupe automatique de la fin."""
    with closing(db()) as c:
        p = c.execute("SELECT * FROM prise WHERE id=?", (pid,)).fetchone()
    if not p:
        raise HTTPException(404)
    f = os.path.join(DONNEES, p["fichier"])
    if brut and os.path.exists(brut_de(f)):
        f = brut_de(f)
    return FileResponse(f, media_type="audio/wav")


@app.delete("/api/prise/{pid}")
def supprimer_prise(pid: int):
    with closing(db()) as c:
        p = c.execute("SELECT * FROM prise WHERE id=?", (pid,)).fetchone()
        if not p:
            raise HTTPException(404)
        src = os.path.join(DONNEES, p["fichier"])
        dst = os.path.join(CORBEILLE, p["nom"])
        horo = time.strftime("%Y%m%d_%H%M%S_")
        for f in (src, brut_de(src)):              # prise coupée + original
            if os.path.exists(f):
                os.makedirs(dst, exist_ok=True)
                shutil.move(f, os.path.join(dst, horo + os.path.basename(f)))
        c.execute("DELETE FROM prise WHERE id=?", (pid,))
        # ses conversions partent avec elle
        for v in c.execute("SELECT id FROM version WHERE prise_id=?", (pid,)).fetchall():
            _supprimer_version(c, v["id"])
        e = etat_ligne(c, p["nom"])
        if e["finale"] == f"prise:{pid}":
            maj_etat(c, p["nom"], finale=None)
        c.commit()
    return {"ok": True}


@app.put("/api/replique/{nom}/finale")
async def choisir_finale(nom: str, request: Request):
    """Corps : {"finale": "prise:6"} ou {"finale": "version:3"} ou {"finale": null}."""
    rep_ou_404(nom)
    data = await request.json()
    fin = data.get("finale")
    with closing(db()) as c:
        if fin is not None:
            m = re.fullmatch(r"(prise|version):(\d+)", fin)
            if not m or not c.execute(f"SELECT 1 FROM {m.group(1)} WHERE id=? AND nom=?", (int(m.group(2)), nom)).fetchone():
                raise HTTPException(400, "Version inconnue")
        maj_etat(c, nom, finale=fin)
    return {"ok": True}


# ---------------------------------------------------------------- V2 : voix du narrateur (CosyVoice3)
import threading
_moteur = {"cv": None}
_verrou_gpu = threading.Lock()
EMOTIONS = {   # consignes apprises par CosyVoice3 (cosyvoice/utils/common.py) ; neutre = ton de la voix de référence
    "neutre": None,
    "joyeux": "You are a helpful assistant. 请非常开心地说一句话。<|endofprompt|>",
    "fort": "You are a helpful assistant. Please say a sentence as loudly as possible.<|endofprompt|>",
    "colere": "You are a helpful assistant. 请非常生气地说一句话。<|endofprompt|>",
    "triste": "You are a helpful assistant. 请非常伤心地说一句话。<|endofprompt|>",
    "doux": "You are a helpful assistant. Please say a sentence in a very soft voice.<|endofprompt|>",
}
VITESSE_MIN, VITESSE_MAX = 0.80, 1.30


def moteur():
    """Charge CosyVoice3 une seule fois (au premier besoin) : ~3-4 Go de mémoire graphique."""
    if _moteur["cv"] is None:
        import logging
        for p in (OUTIL_TTS, REPO_COSY, os.path.join(REPO_COSY, "third_party", "Matcha-TTS")):
            if p not in sys.path:
                sys.path.insert(0, p)
        ici = os.getcwd()
        os.chdir(REPO_COSY)
        try:
            from cosyvoice.cli.cosyvoice import AutoModel
            logging.disable(logging.INFO)
            print("Chargement de CosyVoice3…", flush=True)
            _moteur["cv"] = AutoModel(model_dir=MODELE_COSY)
            print("CosyVoice3 prêt.", flush=True)
        finally:
            os.chdir(ici)
    return _moteur["cv"]


def _sauver_version(c, nom, type_, wav, sr, prise_id=None, emotion=None, vitesse=None, texte=None):
    import soundfile as sf
    dossier = os.path.join(VERSIONS, nom)
    os.makedirs(dossier, exist_ok=True)
    base = f"conversion_prise{prise_id}" if type_ == "conversion" else f"ia_{emotion}"
    k = 1
    while os.path.exists(os.path.join(dossier, f"{base}_{k:03d}.wav")):
        k += 1
    f = os.path.join(dossier, f"{base}_{k:03d}.wav")
    sf.write(f, wav, sr, subtype="PCM_16")
    debut, fin = parole_prise(wav.astype(np.float32), sr)
    cur = c.execute("""INSERT INTO version (nom, type, prise_id, emotion, vitesse, fichier, cree_le, duree, debut_parole, fin_parole, texte_fr)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (nom, type_, prise_id, emotion, vitesse, os.path.relpath(f, DONNEES), time.strftime("%Y-%m-%d %H:%M:%S"),
                     round(len(wav) / sr, 3), debut, fin, texte))
    c.commit()
    return dict(c.execute("SELECT * FROM version WHERE id=?", (cur.lastrowid,)).fetchone())


def _supprimer_version(c, vid):
    v = c.execute("SELECT * FROM version WHERE id=?", (vid,)).fetchone()
    if not v:
        return
    src = os.path.join(DONNEES, v["fichier"])
    if os.path.exists(src):
        dst = os.path.join(CORBEILLE, v["nom"])
        os.makedirs(dst, exist_ok=True)
        shutil.move(src, os.path.join(dst, time.strftime("%Y%m%d_%H%M%S_") + os.path.basename(src)))
    c.execute("DELETE FROM version WHERE id=?", (vid,))
    if etat_ligne(c, v["nom"])["finale"] == f"version:{vid}":
        maj_etat(c, v["nom"], finale=None)
    c.commit()


@app.post("/api/prise/{pid}/convertir")
def convertir_prise(pid: int):
    """Ta prise -> voix du narrateur (conversion directe : ton intonation est conservée). Remplace la conversion précédente."""
    import torch
    with closing(db()) as c:
        p = c.execute("SELECT * FROM prise WHERE id=?", (pid,)).fetchone()
        if not p:
            raise HTTPException(404)
        src = os.path.join(DONNEES, p["fichier"])
        if (p["duree"] or 0) > 29.5:
            raise HTTPException(400, "Prise de plus de 30 s : trop longue pour la conversion (à découper)")
    with _verrou_gpu:
        cv = moteur()
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            s16 = os.path.join(d, "source_16k.wav")       # même préparation que convertir_voix.py (volume normalisé)
            import subprocess
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "16000",
                            "-af", "loudnorm=I=-20:TP=-2", s16], check=True)
            out = torch.cat([o["tts_speech"] for o in cv.inference_vc(s16, REF_WAV, stream=False)], dim=1)
    wav = out.squeeze(0).cpu().numpy()
    with closing(db()) as c:
        anciennes = [v["id"] for v in c.execute("SELECT id FROM version WHERE prise_id=?", (pid,)).fetchall()]
        ancienne_finale = etat_ligne(c, p["nom"])["finale"] in {f"version:{i}" for i in anciennes}
        for i in anciennes:
            _supprimer_version(c, i)
        v = _sauver_version(c, p["nom"], "conversion", wav, cv.sample_rate, prise_id=pid, texte=p["texte_fr"])
        if ancienne_finale:
            maj_etat(c, p["nom"], finale=f"version:{v['id']}")
    return v


@app.post("/api/replique/{nom}/ia")
async def generer_ia(nom: str, request: Request):
    """Synthèse CosyVoice3 avec la voix du narrateur ; vitesse ajustée pour viser la durée anglaise."""
    rep = rep_ou_404(nom)
    data = await request.json()
    emotion = data.get("emotion", "neutre")
    if emotion not in EMOTIONS:
        raise HTTPException(400, "Émotion inconnue")
    with closing(db()) as c:
        brut = texte_courant(c, nom)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_generer_ia, nom, rep, brut, emotion)


def _generer_ia(nom, rep, brut, emotion):
    import torch
    if OUTIL_TTS not in sys.path:
        sys.path.insert(0, OUTIL_TTS)
    from texte_tts import nettoyer_brut
    texte = nettoyer_brut(brut)
    if not texte:
        raise HTTPException(400, "Pas de texte à dire")
    cible = duree_en(rep) or 5.0
    ref_txt = open(REF_TXT, encoding="utf-8").read().strip()
    with _verrou_gpu:
        cv = moteur()
        sr = cv.sample_rate

        def gen(vitesse):
            if EMOTIONS[emotion]:
                it = cv.inference_instruct2(texte, EMOTIONS[emotion], REF_WAV, stream=False, speed=vitesse, text_frontend=False)
            else:
                it = cv.inference_zero_shot(texte, f"You are a helpful assistant.<|endofprompt|>{ref_txt}", REF_WAV,
                                            stream=False, speed=vitesse, text_frontend=False)
            return torch.cat([o["tts_speech"] for o in it], dim=1).squeeze(0).cpu().numpy()

        essais, vitesse = [], 1.0
        for _ in range(4):
            try:
                wav = gen(vitesse)
            except RuntimeError:          # prise vide du modèle : on recommence
                continue
            d = len(wav) / sr
            essais.append((abs(d - cible), vitesse, wav))
            if abs(d - cible) / cible < 0.05:
                break
            vitesse = min(max(vitesse * d / cible, VITESSE_MIN), VITESSE_MAX)
        if not essais:
            raise HTTPException(500, "Le modèle n'a rien produit (4 essais)")
        _, vitesse, wav = min(essais, key=lambda e: e[0])
    with closing(db()) as c:
        return _sauver_version(c, nom, "ia", wav, sr, emotion=emotion, vitesse=round(vitesse, 3), texte=brut)


@app.get("/audio/version/{vid}")
def audio_version(vid: int):
    with closing(db()) as c:
        v = c.execute("SELECT * FROM version WHERE id=?", (vid,)).fetchone()
    if not v:
        raise HTTPException(404)
    return FileResponse(os.path.join(DONNEES, v["fichier"]), media_type="audio/wav")


@app.delete("/api/version/{vid}")
def supprimer_version(vid: int):
    with closing(db()) as c:
        if not c.execute("SELECT 1 FROM version WHERE id=?", (vid,)).fetchone():
            raise HTTPException(404)
        _supprimer_version(c, vid)
    return {"ok": True}


def retraiter_prises_existantes():
    """Prises enregistrées avant la coupe automatique : on garde l'original (*_brut.wav), on coupe, on remesure."""
    with closing(db()) as c:
        for p in c.execute("SELECT * FROM prise").fetchall():
            f = os.path.join(DONNEES, p["fichier"])
            if os.path.exists(f) and not os.path.exists(brut_de(f)):
                duree, debut, fin = traiter_prise(f)
                c.execute("UPDATE prise SET duree=?, debut_parole=?, fin_parole=? WHERE id=?", (duree, debut, fin, p["id"]))
                print(f"Prise {p['nom']} #{p['id']} recoupée : {p['duree']} s -> {duree} s (fin de parole {fin} s)", flush=True)
        c.commit()


retraiter_prises_existantes()
app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    print("Studio : http://localhost:8765", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
