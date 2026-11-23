"""Normalisation du texte FR avant synthèse vocale (abréviations que le modèle lit mal)."""
import re

REMPLACEMENTS = [
    (r"\b[nN]°\s*", lambda m: ("Numéro " if m.group(0)[0] == "N" else "numéro ")),
    (r"(\d+)\s*°\s*Celsius", r"\1 degrés Celsius"),
    (r"(\d+)\s*°", r"\1 degrés"),
    (r"\b(\d+)e\b", lambda m: m.group(1) + "ième"),          # 295e -> 295ième
    (r"\b1er\b", "premier"),
    (r"\b3D\b", "3 D"),
    (r"\s*\(x\d+\)", ""),                                     # (x5) = indication de répétition
]

NOMS_PROPRES = ["Stanley", "Mariella", "Stanley Parable"]


def majuscules_en_minuscules(t: str) -> str:
    """Phrases criées EN MAJUSCULES -> minuscules (les modèles les lisent mal) ; garde OK et sigles courts."""
    def phrase(p):
        mots = re.findall(r"[A-Za-zÀ-ÿ]{2,}", p)
        maj = [m for m in mots if m.isupper() and m != "OK"]
        if not mots or len(maj) / len(mots) <= 0.5:
            return p
        p = re.sub(r"[A-Za-zÀ-ÿ'’-]+", lambda m: m.group(0) if m.group(0) == "OK" else m.group(0).lower(), p)
        p = re.sub(r"^(\s*)([a-zà-ÿ])", lambda m: m.group(1) + m.group(2).upper(), p)
        for nom in NOMS_PROPRES:
            p = re.sub(rf"\b{nom.lower()}\b", nom, p)
        return p
    morceaux = re.split(r"(?<=[.!?…])(\s+)", t)      # phrase par phrase
    return "".join(phrase(m) for m in morceaux)


def normaliser(texte: str) -> str:
    t = texte
    for motif, remplacement in REMPLACEMENTS:
        t = re.sub(motif, remplacement, t)
    t = majuscules_en_minuscules(t)
    return re.sub(r"\s+", " ", t).strip()


def nettoyer_brut(texte: str) -> str:
    """Texte brut du jeu (balises, *didascalies*) -> texte à lire, normalisé."""
    s = re.sub(r"<split=[\d.]+>", " ", texte)
    s = re.sub(r"<[^>]*>", "", s)
    s = re.sub(r"\*[^*\n]+\*", "", s)
    s = s.replace(" ", " ").replace(" ", " ")
    return normaliser(s)

if __name__ == "__main__":
    for s in ["l'Employé n° 427.", "24° Celsius", "le 295e jour", "impression 3D d'un seau", "réussi ! (x5)"]:
        print(s, "->", normaliser(s))
