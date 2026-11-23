"""Associe chaque fichier voix (.ogg de l'export) à une entrée I2 (texte)."""
import json, os, re, sys, collections

def build(voice_root, i2_json, narr_json):
    d = json.load(open(i2_json, encoding="utf-8"))
    TL = {t.lower(): t for t in d["order"]}
    narr = json.load(open(narr_json, encoding="utf-8"))
    voices = []  # (relpath_dir, basename sans voice_ ni ext)
    for root, _, files in os.walk(voice_root):
        for f in files:
            if f.lower().startswith("voice_") and not f.endswith(".meta"):
                rel = os.path.relpath(root, voice_root).replace("\\", "/")
                voices.append((("" if rel == "." else rel), os.path.splitext(f)[0][6:], f))
    by_clip = {n["clip"].lower(): n for n in narr}
    # variantes plateformes : tag "a>b" => clip.replace(a,b)
    variant = {}
    for n in narr:
        for tag in n["variations"]:
            if ">" in tag:
                a, b = tag.split(">", 1)
                variant[n["clip"].replace(a, b).lower()] = n
            else:
                variant[(n["clip"] + "_" + tag).lower()] = n

    def find(base):
        bl = base.lower()
        if bl in TL:
            return TL[bl], "exact"
        if bl in by_clip:
            k = by_clip[bl]["name"].split(".", 1)[-1].lower()
            if k in TL:
                return TL[k], "narration"
        for pat in ("_bucket_", "_bucket"):
            if pat in bl:
                b2 = bl.replace(pat, "_" if pat.endswith("_") else "", 1)
                if b2 in TL:
                    return TL[b2], "variante seau"
                if b2 + "_00" in TL:
                    return TL[b2 + "_00"], "variante seau"
        if bl in variant:
            n = variant[bl]
            for k in (bl, n["name"].split(".", 1)[-1].lower(), n["clip"].lower()):
                if k in TL:
                    return TL[k], "variante plateforme"
        return None, "introuvable"

    res = []
    for rel, base, f in sorted(voices, key=lambda x: (x[0], x[1].lower())):
        term, how = find(base)
        res.append({"dossier": rel, "fichier": f, "base": base, "term": term, "methode": how})
    return d, res

if __name__ == "__main__":
    d, res = build(*sys.argv[1:4])
    c = collections.Counter(r["methode"] for r in res)
    print(len(res), c)
    miss = [r["base"] for r in res if not r["term"]]
    print(collections.Counter(re.sub(r"\d+", "#", m) for m in miss).most_common(30))
    used = {r["term"] for r in res if r["term"]}
    print("termes utilisés:", len(used))
