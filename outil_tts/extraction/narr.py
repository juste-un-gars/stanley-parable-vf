import json, os, re, sys, collections
mb_dir, i2_json, voices_txt, out_json = sys.argv[1:5]
d = json.load(open(i2_json, encoding="utf-8"))
TL = {t.lower(): t for t in d["order"]}
V = [l.strip() for l in open(voices_txt, encoding="utf-8") if l.strip()]
VL = {v.lower(): v for v in V}

narr = []
for fn in os.listdir(mb_dir):
    if not (fn.startswith("narration.") and fn.endswith(".asset")):
        continue
    txt = open(os.path.join(mb_dir, fn), encoding="utf-8").read()
    g = lambda k: (re.search(r"^  %s: ?(.*)$" % k, txt, re.M) or [None, ""])[1].strip()
    name = g("m_Name")
    variations = re.findall(r"^    tag: (.*)$", txt, re.M)
    narr.append({"file": fn, "name": name, "clip": g("AudioClipBasename"), "folder": g("AudioClipFolder"),
                 "bucket": g("HasBucketClip") == "1", "variations": variations})
print("narration assets:", len(narr))
key = lambda n: n["name"][len("narration."):].lower() if n["name"].lower().startswith("narration.") else n["name"].lower()
print("name->term matches:", sum(1 for n in narr if key(n) in TL))
print("clip->voice matches:", sum(1 for n in narr if n["clip"].lower() in VL))
print("clip->term matches:", sum(1 for n in narr if n["clip"].lower() in TL))
print("exemples sans term:", [n["name"] for n in narr if key(n) not in TL][:10])
print("exemples clip sans voix:", [(n["name"], n["clip"]) for n in narr if n["clip"].lower() not in VL][:10])
print("variations ex:", [(n["clip"], n["variations"]) for n in narr if n["variations"]][:8])
used = {n["clip"].lower() for n in narr}
unused = [v for v in V if v.lower() not in used]
print("voix non référencées:", len(unused), unused[:15])
json.dump(narr, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
