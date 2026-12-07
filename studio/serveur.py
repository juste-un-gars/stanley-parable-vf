"""Studio d'enregistrement local — serveur (V2 : conversion + version IA).

Lancer : studio\\lancer_studio.bat   (ou : outil_tts\\cosyvoice\\.venv\\Scripts\\python.exe studio\\serveur.py)
Puis ouvrir http://localhost:8765

Données :
  lecture seule : SousTitres_FR\\index_repliques.csv, Analyse_EN\\fiches.json, voix anglaises de l'export AssetRipper
  écriture      : Studio_donnees\\studio.sqlite (textes modifiés, notes, prise finale, liste des prises)
                  Studio_donnees\\prises\\<réplique>\\prise_XXX.wav (+ prise_XXX_brut.wav = original avant coupe)
                  Studio_donnees\\versions\\<réplique>\\conversion_priseN_XXX.wav / ia_<émotion>_XXX.wav
                  Studio_donnees\\corbeille\\ (prises et versions supprimées : récupérables)
                  Studio_donnees\\voix\\v<id>\\reference.wav/.txt (+ tests\\) : bibliothèque des voix du narrateur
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
REF_WAV_ORIGINE = os.path.join(OUTIL_TTS, "voix_reference", "narrateur_FR.wav")   # voix « design_A » d'origine
REF_TXT_ORIGINE = os.path.join(OUTIL_TTS, "voix_reference", "narrateur_FR.txt")
PYTHON_QWEN = os.path.join(OUTIL_TTS, ".venv", "Scripts", "python.exe")
SCRIPT_CREER_VOIX = os.path.join(OUTIL_TTS, "creer_voix.py")
BIBLIO_VOIX = os.path.join(DONNEES, "voix")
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
    # Bibliothèque de voix : la voix « active » sert à toutes les conversions et versions IA
    c.executescript("""
    CREATE TABLE IF NOT EXISTS voix (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        description TEXT,               -- description donnée à VoiceDesign (voix inventée, jamais clonée)
        graine INTEGER,
        cree_le TEXT NOT NULL,
        note TEXT
    );
    CREATE TABLE IF NOT EXISTS voix_test (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        voix_id INTEGER NOT NULL,
        nom TEXT NOT NULL,              -- réplique témoin
        type TEXT NOT NULL,             -- 'conversion' ou 'ia'
        emotion TEXT,
        fichier TEXT NOT NULL,
        duree REAL,
        fin_parole REAL
    );
    CREATE TABLE IF NOT EXISTS reglage (cle TEXT PRIMARY KEY, valeur TEXT);
    """)
    if "voix_id" not in [r[1] for r in c.execute("PRAGMA table_info(version)")]:
        c.execute("ALTER TABLE version ADD COLUMN voix_id INTEGER")
    if not c.execute("SELECT 1 FROM voix").fetchone():
        # première fois : la voix d'origine (design_A) devient la voix n°1 et la voix active
        d = os.path.join(BIBLIO_VOIX, "v1")
        os.makedirs(d, exist_ok=True)
        shutil.copy2(REF_WAV_ORIGINE, os.path.join(d, "reference.wav"))
        shutil.copy2(REF_TXT_ORIGINE, os.path.join(d, "reference.txt"))
        c.execute("INSERT INTO voix (id, nom, description, cree_le, note) VALUES (1, ?, ?, ?, ?)",
                  ("design_A (voix d'origine)",
                   "Voix d'homme d'une cinquantaine d'années, très grave et chaude, posée et élégante, ton de narrateur "
                   "de documentaire, légèrement ironique et pince-sans-rire, diction claire.",
                   time.strftime("%Y-%m-%d %H:%M:%S"), ""))
        c.execute("INSERT OR REPLACE INTO reglage VALUES ('voix_active', '1')")
    c.execute("UPDATE version SET voix_id = 1 WHERE voix_id IS NULL")   # versions faites avant la bibliothèque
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
        active = voix_active(c)
    brut =e["texte_fr_modifie"] if e["texte_fr_modifie"] is not None else rep["fr_officiel"]
    i = ORDRE.index(nom)
    return {
        "nom": nom, "cle": rep["cle"], "scene": rep["scene"], "motifs": rep["motifs"], "didascalies": rep["didascalies"],
        "en_brut": rep["en"], "en_segments": segments(rep["en"]),
        "fr_officiel_brut": rep["fr_officiel"], "fr_officiel_segments": segments(rep["fr_officiel"]),
        "fr_brut": brut, "fr_segments": segments(brut), "modifie": e["texte_fr_modifie"] is not None, "modifie_le": e["modifie_le"],
        "estimation_fr": estimer_duree(brut), "duree_en": duree_en(rep), "fin_parole_en": fin_parole_en(rep),
        "fiche": rep["fiche"], "notes": e["notes"] or "", "finale": e["finale"], "prises": prises, "versions": versions,
        "voix_active": active["id"], "voix_active_nom": active["nom"],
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


# ---------------------------------------------------------------- aide au raccourcissement (Ollama, IA de texte locale)
OLLAMA = "http://127.0.0.1:11434/api/generate"
MODELE_TEXTE = "qwen3:8b"          # Apache 2.0, tourne en local avec Ollama
SEUIL_TROP_LONG = 1.15             # au-delà de +15 % sur la durée anglaise, la voix IA sonne précipitée

CONSIGNE_RACCOURCIR = """Tu es adaptateur de doublage pour le jeu vidéo The Stanley Parable. Le narrateur est un conteur britannique
pince-sans-rire, ironique et posé ; il vouvoie Stanley. On double en français une réplique dont la traduction est trop longue
pour la durée de la voix anglaise. Propose deux versions plus courtes.

Règles :
- garde TOUT le sens (chaque information et chaque intention de l'original doit rester), le ton, l'humour et le registre
  du narrateur ; n'ajoute aucune idée ; garde les noms propres et le vouvoiement ; ne change pas le sens d'un verbe ;
- un français naturel, à l'oral, qu'un comédien dirait ;
- le texte est découpé en morceaux (un morceau = un sous-titre, calé sur un moment de la voix anglaise) : rends EXACTEMENT
  le même nombre de morceaux, dans le même ordre, chacun traduisant le même passage que l'original ;
- recopie tels quels les passages entre astérisques (*...*) ou entre chevrons (<...>) ;
- version "legere" : on enlève juste ce qu'il faut (mots superflus, tournures plus courtes) pour tenir à peu près dans la cible ;
- version "courte" : plus resserrée, nettement sous la cible.

Réponds en JSON : {"propositions": [{"type": "legere", "morceaux": ["...", "..."], "explication": "..."},
                                    {"type": "courte", "morceaux": ["...", "..."], "explication": "..."}]}
"explication" : une phrase courte en français sur ce qui a été coupé."""


def _ollama_json(prompt, temperature=0.4, reflechir=False):
    import urllib.request, urllib.error
    corps = json.dumps({"model": MODELE_TEXTE, "prompt": prompt, "format": "json", "stream": False, "think": reflechir,
                        "options": {"temperature": temperature, "num_ctx": 4096}, "keep_alive": "2m"}).encode()
    try:
        r = urllib.request.urlopen(urllib.request.Request(OLLAMA, data=corps, headers={"Content-Type": "application/json"}),
                                   timeout=300)
    except urllib.error.URLError:
        raise HTTPException(503, "Ollama ne répond pas : lance-le (application Ollama) et vérifie que le modèle "
                                 f"{MODELE_TEXTE} est installé (ollama pull {MODELE_TEXTE})")
    return json.loads(json.loads(r.read())["response"])


@app.post("/api/replique/{nom}/raccourcir")
def raccourcir(nom: str, reflechir: int = 0):   # ?reflechir=1 : mode réflexion de qwen3 (3 à 4 fois plus lent, pas mieux à l essai)
    """Propose deux versions plus courtes du texte actuel (même découpage en sous-titres). Rien n'est enregistré :
    la page remplit les champs, l'utilisateur relit et clique sur « Enregistrer le texte »."""
    rep = rep_ou_404(nom)
    with closing(db()) as c:
        brut = texte_courant(c, nom)
    segs = segments(brut)
    d_en = duree_en(rep) or 5.0
    cible_cars = int(d_en * CARS_PAR_SECONDE)
    bornes = [s["debut"] for s in segs[1:]] + [d_en]
    lignes = []
    for k, s in enumerate(segs):
        duree_seg = max(0.3, bornes[k] - s["debut"])
        cars = len(re.sub(r"[^\wÀ-ÿ]", "", a_lire(s["texte"])))
        lignes.append(f"  morceau {k + 1} ({duree_seg:.1f} s en anglais, {cars} lettres, cible ≈ {int(duree_seg * CARS_PAR_SECONDE)}) : {s['texte']}")
    en = [a_lire(s["texte"]) for s in segments(rep["en"])]
    cars_actuels = len(re.sub(r"[^\wÀ-ÿ]", "", a_lire(brut)))
    prompt = (CONSIGNE_RACCOURCIR
              + f"\n\nVoix anglaise : {d_en:.1f} s. Texte anglais : {' / '.join(en)}"
              + f"\nCible totale : environ {cible_cars} lettres (le français actuel en a {cars_actuels})."
              + f"\nFrançais actuel, {len(segs)} morceau(x) :\n" + "\n".join(lignes))
    propositions = []
    for essai in range(2):
        res = _ollama_json(reflechir=bool(reflechir), prompt=prompt if not essai else prompt + f"\nATTENTION : chaque proposition doit avoir exactement {len(segs)} morceau(x).")
        for p in res.get("propositions", []):
            m = p.get("morceaux")
            if isinstance(m, list) and len(m) == len(segs) and all(isinstance(x, str) for x in m):
                b = "".join((f"<split={segs[k]['debut']:g}>" if k else "") + x.strip() for k, x in enumerate(m))
                est = estimer_duree(b)
                propositions.append({"type": p.get("type", ""), "segments": [x.strip() for x in m],
                                     "texte": a_lire(b), "estimation": est, "explication": p.get("explication", "")})
        if propositions:
            break
    if not propositions:
        raise HTTPException(502, "L'IA de texte n'a pas rendu de proposition utilisable : réessaie")
    return {"duree_en": d_en, "estimation_actuelle": estimer_duree(brut), "seuil": SEUIL_TROP_LONG,
            "propositions": sorted(propositions, key=lambda p: -p["estimation"])}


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


def voix_active(c):
    """La voix du narrateur utilisée pour toutes les conversions et versions IA."""
    r = c.execute("SELECT valeur FROM reglage WHERE cle='voix_active'").fetchone()
    v = c.execute("SELECT * FROM voix WHERE id=?", (int(r["valeur"]) if r else 1,)).fetchone()
    return dict(v)


def ref_voix(vid):
    d = os.path.join(BIBLIO_VOIX, f"v{vid}")
    return os.path.join(d, "reference.wav"), open(os.path.join(d, "reference.txt"), encoding="utf-8").read().strip()


def decharger_moteur():
    """Libère la mémoire graphique de CosyVoice (avant de lancer Qwen pour créer des voix)."""
    if _moteur["cv"] is not None:
        import gc, torch
        _moteur["cv"] = None
        gc.collect()
        torch.cuda.empty_cache()
        print("CosyVoice3 déchargé.", flush=True)


def _convertir_wav(src, ref_wav):
    """Fichier audio (ta voix) -> voix de référence, intonation conservée. Retourne (wav numpy, sr)."""
    import subprocess, tempfile, torch
    with _verrou_gpu:
        cv = moteur()
        with tempfile.TemporaryDirectory() as d:
            s16 = os.path.join(d, "source_16k.wav")       # même préparation que convertir_voix.py (volume normalisé)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "16000",
                            "-af", "loudnorm=I=-20:TP=-2", s16], check=True)
            out = torch.cat([o["tts_speech"] for o in cv.inference_vc(s16, ref_wav, stream=False)], dim=1)
        return out.squeeze(0).cpu().numpy(), cv.sample_rate


def _synthese_ia(brut, emotion, cible, ref_wav, ref_txt):
    """Synthèse CosyVoice3 ; vitesse ajustée (4 essais max) pour viser la durée cible. Retourne (wav, sr, vitesse)."""
    import torch
    if OUTIL_TTS not in sys.path:
        sys.path.insert(0, OUTIL_TTS)
    from texte_tts import nettoyer_brut
    texte = nettoyer_brut(brut)
    if not texte:
        raise HTTPException(400, "Pas de texte à dire")
    with _verrou_gpu:
        cv = moteur()
        sr = cv.sample_rate

        def gen(vitesse):
            if EMOTIONS[emotion]:
                it = cv.inference_instruct2(texte, EMOTIONS[emotion], ref_wav, stream=False, speed=vitesse, text_frontend=False)
            else:
                it = cv.inference_zero_shot(texte, f"You are a helpful assistant.<|endofprompt|>{ref_txt}", ref_wav,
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
    return wav, sr, round(vitesse, 3)


def _sauver_version(c, nom, type_, wav, sr, prise_id=None, emotion=None, vitesse=None, texte=None, voix_id=None):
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
    cur = c.execute("""INSERT INTO version (nom, type, prise_id, emotion, vitesse, fichier, cree_le, duree, debut_parole, fin_parole, texte_fr, voix_id)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (nom, type_, prise_id, emotion, vitesse, os.path.relpath(f, DONNEES), time.strftime("%Y-%m-%d %H:%M:%S"),
                     round(len(wav) / sr, 3), debut, fin, texte, voix_id))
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
    return _convertir_et_remplacer(pid)


def _convertir_et_remplacer(pid):
    with closing(db()) as c:
        p = c.execute("SELECT * FROM prise WHERE id=?", (pid,)).fetchone()
        if not p:
            raise HTTPException(404)
        src = os.path.join(DONNEES, p["fichier"])
        if (p["duree"] or 0) > 29.5:
            raise HTTPException(400, "Prise de plus de 30 s : trop longue pour la conversion (à découper)")
        vid = voix_active(c)["id"]
    ref_wav, _ = ref_voix(vid)
    wav, sr = _convertir_wav(src, ref_wav)
    with closing(db()) as c:
        anciennes = [v["id"] for v in c.execute("SELECT id FROM version WHERE prise_id=?", (pid,)).fetchall()]
        ancienne_finale = etat_ligne(c, p["nom"])["finale"] in {f"version:{i}" for i in anciennes}
        for i in anciennes:
            _supprimer_version(c, i)
        v = _sauver_version(c, p["nom"], "conversion", wav, sr, prise_id=pid, texte=p["texte_fr"], voix_id=vid)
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
    with closing(db()) as c:
        vid = voix_active(c)["id"]
    ref_wav, ref_txt = ref_voix(vid)
    wav, sr, vitesse = _synthese_ia(brut, emotion, duree_en(rep) or 5.0, ref_wav, ref_txt)
    with closing(db()) as c:
        return _sauver_version(c, nom, "ia", wav, sr, emotion=emotion, vitesse=vitesse, texte=brut, voix_id=vid)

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


# ---------------------------------------------------------------- bibliothèque de voix (page « Voix »)
# Voix candidates INVENTÉES par description (Qwen3-TTS VoiceDesign, script outil_tts\creer_voix.py), testées sur des
# répliques témoins, puis choisies pour tout le projet. Jamais d'import de voix existante (pas de clonage).
TESTS_IA = [   # (réplique témoin, émotion) : calme et ironique, en colère, enjoué, posé
    ("voice_Countdown_07", "neutre"),
    ("voice_Con1-3_00", "colere"),
    ("voice_Broomcloset_1_extrabucket_part5_00", "joyeux"),
    ("voice_Apartment_1_02", "doux"),
]
TESTS_CONVERSION = ["voice_Intro_1_00", "voice_Intro_2_06"]   # tes prises (celle validée, sinon la dernière)
SECONDES_PAR_VERSION = 18                                       # estimation affichée avant « Tout refaire »

_taches, _verrou_taches = {}, threading.Lock()


def lancer_tache(type_, fonction, *args):
    """Lance un travail long en arrière-plan ; la page suit sa progression via /api/tache/<id>."""
    with _verrou_taches:
        tid = max(_taches, default=0) + 1
        _taches[tid] = {"id": tid, "type": type_, "etat": "en_cours", "fait": 0, "total": 0, "message": "En attente…",
                        "debut": time.time()}
    t = _taches[tid]

    def maj(fait=None, total=None, message=None):
        if fait is not None: t["fait"] = fait
        if total is not None: t["total"] = total
        if message is not None: t["message"] = message

    def corps():
        try:
            fonction(maj, *args)
            t["etat"] = "fini"
        except Exception as e:                      # l'erreur est montrée sur la page
            t["etat"], t["message"] = "erreur", getattr(e, "detail", None) or str(e)
            print(f"Tâche {tid} ({type_}) en erreur : {t['message']}", flush=True)
        t["fin"] = time.time()
    threading.Thread(target=corps, daemon=True).start()
    return t


@app.get("/api/tache/{tid}")
def etat_tache(tid: int):
    if tid not in _taches:
        raise HTTPException(404)
    return _taches[tid]


def taille(chemin):
    if os.path.isfile(chemin):
        return os.path.getsize(chemin)
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(chemin) for f in fs) if os.path.isdir(chemin) else 0


def dossier_voix(vid):
    return os.path.join(BIBLIO_VOIX, f"v{vid}")


def versions_a_refaire(c, active):
    """Conversions et versions IA faites avec une autre voix que la voix active (et encore refaisables)."""
    return [dict(v) for v in c.execute(
        """SELECT v.* FROM version v WHERE v.voix_id IS NOT ? AND
           (v.type = 'ia' OR v.prise_id IN (SELECT id FROM prise)) ORDER BY v.id""", (active,))]


@app.get("/api/voix")
def liste_voix():
    with closing(db()) as c:
        active = voix_active(c)["id"]
        voix = [dict(v) for v in c.execute("SELECT * FROM voix ORDER BY id")]
        tests = [dict(t) for t in c.execute("SELECT * FROM voix_test ORDER BY id")]
        nb = {r["voix_id"]: r["n"] for r in c.execute("SELECT voix_id, COUNT(*) n FROM version GROUP BY voix_id")}
        nbf = {r["voix_id"]: r["n"] for r in c.execute(
            "SELECT v.voix_id, COUNT(*) n FROM version v JOIN replique r ON r.finale = 'version:' || v.id GROUP BY v.voix_id")}
        a_refaire = versions_a_refaire(c, active)
        nb_a_refaire_validees = sum(1 for v in a_refaire if etat_ligne(c, v["nom"])["finale"] == f"version:{v['id']}")
        prises_test = {n: _prise_test(c, n) for n in TESTS_CONVERSION}
    for v in voix:
        v["active"] = v["id"] == active
        v["taille"] = taille(dossier_voix(v["id"]))
        v["nb_versions"], v["nb_validees"] = nb.get(v["id"], 0), nbf.get(v["id"], 0)
        v["tests"] = {f"{t['type']}:{t['nom']}": t for t in tests if t["voix_id"] == v["id"]}
    temoins = [{"cle": f"ia:{n}", "nom": n, "type": "ia", "emotion": e, "texte": a_lire(REPLIQUES[n]["fr_officiel"]),
                "duree_en": duree_en(REPLIQUES[n])} for n, e in TESTS_IA if n in REPLIQUES]
    temoins += [{"cle": f"conversion:{n}", "nom": n, "type": "conversion", "prise_id": prises_test[n],
                 "texte": a_lire(REPLIQUES[n]["fr_officiel"]), "duree_en": duree_en(REPLIQUES[n])}
                for n in TESTS_CONVERSION if n in REPLIQUES]
    return {"active": active, "voix": voix, "temoins": temoins,
            "a_refaire": len(a_refaire), "a_refaire_validees": nb_a_refaire_validees,
            "estimation_refaire_s": len(a_refaire) * SECONDES_PAR_VERSION,
            "taille_corbeille": taille(CORBEILLE), "taille_bibliotheque": taille(BIBLIO_VOIX),
            "taches": [t for t in _taches.values() if t["etat"] == "en_cours"]}


def _prise_test(c, nom):
    fin = etat_ligne(c, nom)["finale"] or ""
    m = re.fullmatch(r"(prise|version):(\d+)", fin)
    if m and m.group(1) == "prise":
        return int(m.group(2))
    if m:
        v = c.execute("SELECT prise_id FROM version WHERE id=?", (int(m.group(2)),)).fetchone()
        if v and v["prise_id"]:
            return v["prise_id"]
    p = c.execute("SELECT id FROM prise WHERE nom=? ORDER BY id DESC", (nom,)).fetchone()
    return p["id"] if p else None


@app.post("/api/voix/creer")
async def creer_voix(request: Request):
    """Corps : {"nom": "...", "description": "...", "nombre": 3}. Crée N voix candidates (Qwen VoiceDesign)."""
    data = await request.json()
    desc = (data.get("description") or "").strip()
    if len(desc) < 10:
        raise HTTPException(400, "Décris la voix en quelques mots (au moins une phrase)")
    if not os.path.exists(PYTHON_QWEN):
        raise HTTPException(500, "Environnement Qwen introuvable (outil_tts\\.venv) : voir le guide")
    nombre = min(max(int(data.get("nombre", 3)), 1), 6)
    nom = (data.get("nom") or "").strip()[:60] or "Voix"
    return lancer_tache("creer_voix", _tache_creer_voix, nom, desc, nombre, bool(data.get("tester", True)))


def _tache_creer_voix(maj, nom, desc, nombre, tester):
    import subprocess, tempfile
    texte_ref = open(REF_TXT_ORIGINE, encoding="utf-8").read().strip()     # même phrase pour toutes les voix
    with tempfile.TemporaryDirectory() as tmp:
        ftxt = os.path.join(tmp, "texte.txt")
        open(ftxt, "w", encoding="utf-8").write(texte_ref)
        crees = []
        with _verrou_gpu:
            decharger_moteur()                        # Qwen (≈ 5 Go) et CosyVoice ne tiennent pas bien ensemble sur 12 Go
            maj(0, nombre, "Chargement de Qwen3-TTS VoiceDesign…")
            pr = subprocess.Popen([PYTHON_QWEN, SCRIPT_CREER_VOIX, "--description", desc, "--texte", ftxt,
                                   "--sortie", tmp, "--nombre", str(nombre)],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                  env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            journal = []
            for ligne in pr.stdout:
                ligne = ligne.strip()
                journal.append(ligne)
                if ligne.startswith("PROGRES "):
                    k = int(ligne.split()[1].split("/")[0])
                    if k < nombre:
                        maj(k, nombre, f"Création de la voix {k + 1} / {nombre}…")
                elif ligne.startswith("FICHIER "):
                    _, f, graine, *_ = ligne.split()
                    crees.append((f, int(graine)))
            pr.wait()
            if pr.returncode != 0 or not crees:
                raise RuntimeError("Échec de Qwen : " + " | ".join(journal[-4:]))
        ids = []
        with closing(db()) as c:
            for k, (f, graine) in enumerate(crees, 1):
                cur = c.execute("INSERT INTO voix (nom, description, graine, cree_le, note) VALUES (?,?,?,?,?)",
                                (f"{nom} n°{k}" if len(crees) > 1 else nom, desc, graine, time.strftime("%Y-%m-%d %H:%M:%S"), ""))
                vid = cur.lastrowid
                d = dossier_voix(vid)
                os.makedirs(d, exist_ok=True)
                shutil.move(f, os.path.join(d, "reference.wav"))
                open(os.path.join(d, "reference.txt"), "w", encoding="utf-8").write(texte_ref)
                ids.append(vid)
            c.commit()
    maj(nombre, nombre, f"{len(ids)} voix créée(s)")
    if tester:
        for vid in ids:
            _tache_tester(maj, vid)
    maj(message=f"{len(ids)} voix créée(s)" + (" et testée(s)" if tester else ""))


@app.post("/api/voix/{vid}/tester")
def tester_voix(vid: int):
    with closing(db()) as c:
        if not c.execute("SELECT 1 FROM voix WHERE id=?", (vid,)).fetchone():
            raise HTTPException(404)
    return lancer_tache("tester_voix", _tache_tester, vid)


def _tache_tester(maj, vid):
    """Fait dire les répliques témoins à une voix (IA) et convertit tes prises témoins. Remplace ses anciens tests."""
    import soundfile as sf
    ref_wav, ref_txt = ref_voix(vid)
    d = os.path.join(dossier_voix(vid), "tests")
    with closing(db()) as c:
        nom_voix = c.execute("SELECT nom FROM voix WHERE id=?", (vid,)).fetchone()["nom"]
        travaux = [("ia", n, e, None) for n, e in TESTS_IA if n in REPLIQUES]
        travaux += [("conversion", n, None, _prise_test(c, n)) for n in TESTS_CONVERSION if n in REPLIQUES]
    travaux = [t for t in travaux if t[0] == "ia" or t[3]]
    _effacer_tests(vid)
    os.makedirs(d, exist_ok=True)
    for k, (type_, nom, emo, pid) in enumerate(travaux):
        maj(k, len(travaux), f"Tests de « {nom_voix} » : {k + 1} / {len(travaux)} ({nom.replace('voice_', '')})")
        if type_ == "ia":
            wav, sr, _ = _synthese_ia(REPLIQUES[nom]["fr_officiel"], emo, duree_en(REPLIQUES[nom]) or 5.0, ref_wav, ref_txt)
        else:
            with closing(db()) as c:
                src = os.path.join(DONNEES, c.execute("SELECT fichier FROM prise WHERE id=?", (pid,)).fetchone()["fichier"])
            wav, sr = _convertir_wav(src, ref_wav)
        f = os.path.join(d, f"{type_}_{nom}.wav")
        sf.write(f, wav, sr, subtype="PCM_16")
        _, fin = parole_prise(wav.astype(np.float32), sr)
        with closing(db()) as c:
            c.execute("INSERT INTO voix_test (voix_id, nom, type, emotion, fichier, duree, fin_parole) VALUES (?,?,?,?,?,?,?)",
                      (vid, nom, type_, emo, os.path.relpath(f, DONNEES), round(len(wav) / sr, 3), fin))
            c.commit()
    maj(len(travaux), len(travaux), f"Tests de « {nom_voix} » terminés")


def _effacer_tests(vid):
    """Supprime définitivement les tests d'une voix (fichiers légers, refaisables à tout moment)."""
    with closing(db()) as c:
        c.execute("DELETE FROM voix_test WHERE voix_id=?", (vid,))
        c.commit()
    shutil.rmtree(os.path.join(dossier_voix(vid), "tests"), ignore_errors=True)


@app.delete("/api/voix/{vid}/tests")
def supprimer_tests(vid: int):
    _effacer_tests(vid)
    return {"ok": True}


@app.put("/api/voix/{vid}")
async def modifier_voix(vid: int, request: Request):
    """Corps : {"nom": "..."} et/ou {"note": "..."}."""
    data = await request.json()
    with closing(db()) as c:
        if not c.execute("SELECT 1 FROM voix WHERE id=?", (vid,)).fetchone():
            raise HTTPException(404)
        for champ in ("nom", "note"):
            if champ in data:
                c.execute(f"UPDATE voix SET {champ}=? WHERE id=?", ((data[champ] or "").strip()[:500], vid))
        c.commit()
    return {"ok": True}


@app.post("/api/voix/{vid}/activer")
def activer_voix(vid: int):
    """Choisit cette voix pour tout le projet. Les versions déjà faites restent telles quelles (marquées « ancienne voix »)."""
    with closing(db()) as c:
        if not c.execute("SELECT 1 FROM voix WHERE id=?", (vid,)).fetchone():
            raise HTTPException(404)
        c.execute("INSERT OR REPLACE INTO reglage VALUES ('voix_active', ?)", (str(vid),))
        c.commit()
    return liste_voix()


@app.delete("/api/voix/{vid}")
def supprimer_voix(vid: int):
    """Supprime DÉFINITIVEMENT une voix (référence + tests) pour libérer de la place. Impossible pour la voix active.
    Les versions déjà faites avec elle gardent leur son, mais ne pourront plus être refaites avec cette voix."""
    with closing(db()) as c:
        if voix_active(c)["id"] == vid:
            raise HTTPException(400, "C'est la voix du projet : choisis-en une autre avant de la supprimer")
        if not c.execute("SELECT 1 FROM voix WHERE id=?", (vid,)).fetchone():
            raise HTTPException(404)
        c.execute("DELETE FROM voix_test WHERE voix_id=?", (vid,))
        c.execute("DELETE FROM voix WHERE id=?", (vid,))
        c.commit()
    shutil.rmtree(dossier_voix(vid), ignore_errors=True)
    return {"ok": True}


@app.post("/api/voix/refaire")
def refaire_tout():
    """Refait avec la voix active toutes les conversions et versions IA faites avec une autre voix.
    Les prises (ta voix) ne bougent pas ; les anciennes versions partent dans la corbeille ; la validation suit."""
    return lancer_tache("refaire", _tache_refaire)


def _tache_refaire(maj):
    with closing(db()) as c:
        active = voix_active(c)["id"]
        liste = versions_a_refaire(c, active)
    ref_wav, ref_txt = ref_voix(active)
    for k, v in enumerate(liste):
        maj(k, len(liste), f"{k + 1} / {len(liste)} : {v['nom'].replace('voice_', '')}")
        if v["type"] == "conversion":
            _convertir_et_remplacer(v["prise_id"])
            continue
        rep = REPLIQUES.get(v["nom"])
        if not rep:
            continue
        wav, sr, vitesse = _synthese_ia(v["texte_fr"] or rep["fr_officiel"], v["emotion"] or "neutre",
                                        duree_en(rep) or 5.0, ref_wav, ref_txt)
        with closing(db()) as c:
            etait_finale = etat_ligne(c, v["nom"])["finale"] == f"version:{v['id']}"
            n = _sauver_version(c, v["nom"], "ia", wav, sr, emotion=v["emotion"], vitesse=vitesse, texte=v["texte_fr"],
                                voix_id=active)
            _supprimer_version(c, v["id"])
            if etait_finale:
                maj_etat(c, v["nom"], finale=f"version:{n['id']}")
    maj(len(liste), len(liste), f"{len(liste)} version(s) refaite(s) avec la nouvelle voix")


@app.delete("/api/corbeille")
def vider_corbeille():
    """Supprime DÉFINITIVEMENT le contenu de Studio_donnees\\corbeille (prises et versions supprimées)."""
    libere = taille(CORBEILLE)
    for x in os.listdir(CORBEILLE):
        p = os.path.join(CORBEILLE, x)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    return {"ok": True, "libere": libere}


@app.get("/audio/voix/{vid}")
def audio_voix(vid: int):
    f = os.path.join(dossier_voix(vid), "reference.wav")
    if not os.path.exists(f):
        raise HTTPException(404)
    return FileResponse(f, media_type="audio/wav")


@app.get("/audio/voix_test/{tid}")
def audio_voix_test(tid: int):
    with closing(db()) as c:
        t = c.execute("SELECT fichier FROM voix_test WHERE id=?", (tid,)).fetchone()
    if not t:
        raise HTTPException(404)
    return FileResponse(os.path.join(DONNEES, t["fichier"]), media_type="audio/wav")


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
