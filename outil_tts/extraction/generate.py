"""Génère un .txt FR par fichier voix + index CSV. Usage: generate.py voice_root i2.json narr.json out_dir"""
import csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapping import build

voice_root, i2_json, narr_json, out = sys.argv[1:5]
d, res = build(voice_root, i2_json, narr_json)
L = d["langs"]; FR = L.index("FRENCH"); EN = L.index("ENGLISH")
T = d["terms"]

def splits(s):
    return " | ".join(re.findall(r"<split=([\d.]+)>", s))

def didascalies(s):
    return " | ".join(m.strip() for m in re.findall(r"\*([^*\n]+)\*", s))

def tts(s):
    s = re.sub(r"<split=[\d.]+>", "\n", s)
    s = re.sub(r"<[^>]*>", "", s)              # autres balises (couleur, italique, br...)
    s = re.sub(r"\*[^*\n]+\*", "", s)          # didascalies *Raclement de gorge*
    s = s.replace(" ", " ").replace(" ", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\s*\n\s*", " ", s)
    return s.strip()

os.makedirs(out, exist_ok=False)
rep = os.path.join(out, "repliques")
rows, nofile = [], []
for r in res:
    if not r["term"]:
        nofile.append(r); continue
    fr = T[r["term"]][FR]; en = T[r["term"]][EN]
    txt = tts(fr)
    sub = os.path.join(rep, r["dossier"]) if r["dossier"] else rep
    os.makedirs(sub, exist_ok=True)
    name = os.path.splitext(r["fichier"])[0] + ".txt"
    with open(os.path.join(sub, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(txt + "\n")
    rows.append([os.path.join(r["dossier"], name).replace("\\", "/").lstrip("/"), r["fichier"], r["term"], r["methode"],
                 txt, didascalies(fr), splits(fr), fr, en, "" if txt else "VIDE"])

def write_csv(path, header, data):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        w.writerow(header); w.writerows(data)

write_csv(os.path.join(out, "index_repliques.csv"),
          ["fichier_txt", "fichier_audio_original", "cle_I2", "association", "texte_fr_pour_tts", "didascalies", "splits_secondes", "texte_fr_brut", "texte_en_brut", "remarque"], rows)

write_csv(os.path.join(out, "voix_sans_texte.csv"), ["dossier", "fichier_audio_original"],
          [[r["dossier"], r["fichier"]] for r in nofile])

used = {r["term"] for r in res if r["term"]}
others = [[t, tts(T[t][FR]), T[t][FR], T[t][EN]] for t in d["order"] if t not in used]
write_csv(os.path.join(out, "autres_textes_sans_voix.csv"), ["cle_I2", "texte_fr_nettoye", "texte_fr_brut", "texte_en_brut"], others)

print("repliques .txt:", len(rows), "| vides:", sum(1 for x in rows if not x[4]))
print("voix sans texte:", len(nofile), "| autres textes sans voix:", len(others))
