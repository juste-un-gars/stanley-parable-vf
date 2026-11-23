"""Parse I2Languages.asset (AssetRipper YAML) sans PyYAML -> JSON {term: [langs...]}, + liste des langues."""
import json, re, sys

def fold(lines):
    # YAML flow folding: lignes jointes par espace, ligne vide -> \n
    out, pending_nl = [], 0
    for i, l in enumerate(lines):
        s = l.strip() if i else l.rstrip()
        if i and s == "":
            pending_nl += 1
            continue
        if i:
            out.append("\n" * pending_nl if pending_nl else " ")
        pending_nl = 0
        out.append(s)
    return "".join(out)

def unescape_dq(s):
    res, i = [], 0
    simple = {'n': '\n', 't': '\t', '"': '"', '\\': '\\', '/': '/', '0': '\0', 'r': '\r', ' ': ' ', 'N': '\x85', '_': '\xa0', 'e': '\x1b', 'a': '\x07', 'b': '\b'}
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s):
            n = s[i + 1]
            if n in simple:
                res.append(simple[n]); i += 2; continue
            if n in 'xuU':
                ln = {'x': 2, 'u': 4, 'U': 8}[n]
                res.append(chr(int(s[i + 2:i + 2 + ln], 16))); i += 2 + ln; continue
            if n == '\n':
                i += 2; continue
        res.append(c); i += 1
    return "".join(res)

def decode(raw_lines):
    first = raw_lines[0]
    if first.startswith("'"):
        txt = fold(raw_lines)
        assert txt.endswith("'"), txt[:80]
        return txt[1:-1].replace("''", "'")
    if first.startswith('"'):
        # gérer "\" en fin de ligne (continuation sans espace)
        joined, buf = [], []
        txt = ""
        parts = []
        for i, l in enumerate(raw_lines):
            s = l.strip() if i else l.rstrip()
            parts.append(s)
        out = parts[0]
        for p in parts[1:]:
            if out.endswith('\\') and not out.endswith('\\\\'):
                out = out[:-1] + p
            elif p == "":
                out += "\n"
            else:
                out += ("" if out.endswith("\n") else " ") + p
        assert out.endswith('"'), out[:80]
        return unescape_dq(out[1:-1])
    return fold(raw_lines)

def parse(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    terms, order, langs = {}, [], []
    i, n = 0, len(lines)
    cur = None
    while i < n:
        l = lines[i]
        m = re.match(r"^    - Term: (.*)$", l)
        if m:
            cur = m.group(1).strip()
            order.append(cur)
            terms[cur] = []
            i += 1; continue
        if cur is not None and l == "      Languages:":
            i += 1
            vals = []
            while i < n and lines[i].startswith("      - "):
                item = [lines[i][8:]]
                i += 1
                while i < n and (lines[i].startswith("        ") or (lines[i].strip() == "" and i + 1 < n and lines[i + 1].startswith("        "))):
                    item.append(lines[i]); i += 1
                vals.append(decode(item) if item[0] != "" or len(item) > 1 else "")
            if i < n and lines[i].rstrip() == "      Languages: []":
                pass
            terms[cur] = vals
            continue
        if l.startswith("    mLanguages:"):
            cur = None
            j = i + 1
            while j < n and not re.match(r"^    [A-Za-z]", lines[j]):
                mm = re.match(r"^    - Name: (.*)$", lines[j])
                if mm: langs.append(mm.group(1).strip())
                j += 1
            break
        i += 1
    langs = list(dict.fromkeys(langs))
    return order, terms, langs

if __name__ == "__main__":
    order, terms, langs = parse(sys.argv[1])
    json.dump({"langs": langs, "order": order, "terms": terms}, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(len(order), "terms;", langs)
    bad = [t for t in order if len(terms[t]) != len(langs)]
    print("termes avec nb langues != ", len(langs), ":", len(bad), bad[:10])
