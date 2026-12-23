"""Générateur de couvertures de mémoire SYNTHÉTIQUES (Axe 1 · sous-axe 1.1).

Tout est fictif : noms, thèmes, établissements. Aucune donnée réelle.
Sortie, pour chaque document (identifiant de la chaîne, lot 10 par défaut : MNM-210001, MNM-210002…) :
  images/MNM-210001.png        page 1240 x 1754 px, RGB, portrait (A4 ~150 dpi)
  labels/MNM-210001.txt        boîtes YOLO (classe cx cy w h, normalisées)
  fields/MNM-210001.json       texte de chaque champ + boîtes en pixels
  index.csv                    doc_id, source_kind=synthetic, fichiers
Un autre lot (--lot, 0 à 99, voir commun/corpus.py) donne une autre plage : deux lots ne partagent
jamais un identifiant.

Classes YOLO : 0=THEME 1=AUTEURS 2=ENCADRANTS 3=ANNEE

Usage :
  python couvertures_synthetiques.py --n 60 --seed 42 --out ../data_synthetique [--lot 10]
  python couvertures_synthetiques.py --check ../data_synthetique
"""
import argparse, csv, json, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from commun.corpus import LOTS, MOTIF_DOC_ID, id_lot

W, H = 1240, 1754
CLASSES = ["THEME", "AUTEURS", "ENCADRANTS", "ANNEE"]
PAD = 8  # marge autour du texte dans les boîtes (px)

FONT_DIRS = ["/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/truetype/liberation/",
             "C:/Windows/Fonts/", "/Library/Fonts/", "/System/Library/Fonts/Supplemental/"]
FAMILIES = {
    "serif": (["DejaVuSerif.ttf", "LiberationSerif-Regular.ttf", "times.ttf", "Times New Roman.ttf"],
              ["DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf", "timesbd.ttf", "Times New Roman Bold.ttf"]),
    "serif_i": (["DejaVuSerif-Italic.ttf", "LiberationSerif-Italic.ttf", "timesi.ttf", "Times New Roman Italic.ttf"],
                ["DejaVuSerif-BoldItalic.ttf", "LiberationSerif-BoldItalic.ttf", "timesbi.ttf", "Times New Roman Bold Italic.ttf"]),
    "sans": (["DejaVuSans.ttf", "LiberationSans-Regular.ttf", "arial.ttf", "Arial.ttf"],
             ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"]),
}

def load_font(family, bold, size):
    for name in FAMILIES[family][1 if bold else 0]:
        for d in FONT_DIRS:
            p = Path(d) / name
            if p.exists():
                return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size=size)  # Pillow >= 10.1

# ---------------- données fictives ----------------
PRENOMS = ["Nerlande", "Cyrille", "Aïcha", "Brice", "Fabrice", "Sandrine", "Yannick", "Mireille",
           "Derrick", "Grace", "Linda", "Patrick", "Estelle", "Arnaud", "Clarisse", "Joël",
           "Mathieu", "Sophie", "Ruth", "Valdez", "Prisca", "Hervé", "Ornella", "Landry"]
NOMS = ["TCHOUAMENI", "BIYONG", "FOTSO", "NKENG", "MBARGA", "TAGNE", "ESSOMBA", "DJOUMESSI",
        "KAMGA", "OWONA", "NGASSA", "WAMBA", "ATEBA", "FOKOU", "MENGUE", "BELLA",
        "TCHINDA", "NJOYA", "ABENA", "SIMO", "KENFACK", "MVOGO", "LEKANE", "TALLA"]
FEMININ = {"Nerlande", "Aïcha", "Sandrine", "Mireille", "Grace", "Linda", "Estelle", "Clarisse", "Sophie", "Ruth", "Prisca", "Ornella"}

ETABS = [  # (université, faculté/école, ville, couleur)
    ("Université de Kribilanga", "Faculté des Sciences", "Kribilanga", (20, 60, 120)),
    ("Université Nord-Mbalé", "Faculté des Sciences et Techniques", "Mbalé", (120, 30, 40)),
    ("Institut Supérieur de Technologie d'Eboloa", "Département Informatique", "Eboloa", (20, 100, 70)),
    ("École Nationale Polytechnique de Bafoulan", "Génie Logiciel", "Bafoulan", (90, 50, 120)),
    ("University of Lakewood Bay", "Faculty of Science", "Lakewood", (160, 90, 20)),
    ("Université Libre du Wouri-Est", "Faculté des Sciences Économiques", "Douala-Est", (30, 30, 30)),
]
SUJETS = [
    ("Conception et réalisation d'une application web de gestion des", ["stocks d'une pharmacie", "inscriptions d'un lycée", "rendez-vous d'une clinique", "stocks d'une coopérative agricole"]),
    ("Analyse et prédiction de", ["la consommation électrique", "la production de cacao", "la fréquentation des transports urbains", "l'évolution des prix du marché"]),
    ("Étude de l'impact des", ["réseaux sociaux sur la réussite scolaire", "énergies renouvelables en zone rurale", "paiements mobiles sur le commerce informel"]),
    ("Mise en place d'un système de", ["détection d'intrusions dans un réseau local", "suivi GPS de flottes de taxis", "télésurveillance de cultures par capteurs"]),
    ("Application de l'apprentissage automatique à", ["la classification de documents administratifs", "la reconnaissance de plantes médicinales", "la détection de fraudes bancaires"]),
]
SUFFIXES = ["", "", " : cas de la ville de {v}", " : cas de {v}", " dans le contexte camerounais", " en milieu universitaire"]
DIPLOMES = ["MÉMOIRE DE FIN D'ÉTUDES", "MÉMOIRE DE MASTER", "MÉMOIRE DE LICENCE PROFESSIONNELLE", "MÉMOIRE DE FIN DE CYCLE"]
VILLES = ["Yaoundé", "Douala", "Garoua", "Bamenda", "Bertoua"]

def wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if draw.textlength(t, font=font) <= max_w:
            cur = t
        else:
            lines.append(cur); cur = word
    if cur: lines.append(cur)
    return lines

def make_content(rng):
    a, b = rng.choice(SUJETS)
    theme = a + " " + rng.choice(b) + rng.choice(SUFFIXES).format(v=rng.choice(VILLES))
    n_aut = rng.choice([1, 1, 2, 2, 3])
    auteurs = [f"{rng.choice(PRENOMS)} {rng.choice(NOMS)}" for _ in range(n_aut)]
    encad = []
    for _ in range(rng.choice([1, 2, 2])):
        pre = rng.choice(PRENOMS)
        t = rng.choice(["Pr.", "Dr.", "Mme" if pre in FEMININ else "M."])
        encad.append(f"{t} {pre} {rng.choice(NOMS)}")
    y = rng.randint(2015, 2026)
    annee = rng.choice([f"{y}", f"Année académique {y-1}-{y}", f"{y-1}/{y}"])
    return theme, auteurs, encad, annee

def render(doc_id, rng, box_mode="value", style="classique"):
    if style == "enspd":
        seed = rng.random()
        for g in (1.0, 0.8, 0.6, 0.5):
            out = render_enspd(random.Random(seed), box_mode, g)
            if out is not None:
                return out
    """Retourne (image, champs). Les blocs sont empilés verticalement : pas de chevauchement possible."""
    fam = rng.choice(["serif", "sans"])
    align = rng.choice(["center", "center", "left"])
    color = ETABS[rng.randrange(len(ETABS))]
    univ, fac, ville, accent = color
    bg = rng.choice([(255, 255, 255), (255, 255, 255), (252, 250, 244), (250, 250, 252)])
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    theme, auteurs, encad, annee = make_content(rng)
    margin = rng.choice([110, 130, 150])
    cw = W - 2 * margin

    # décor
    deco = rng.choice(["cadre", "bande", "double", "aucun"])
    if deco == "cadre":
        d.rectangle([50, 50, W - 50, H - 50], outline=accent, width=6)
    elif deco == "double":
        d.rectangle([45, 45, W - 45, H - 45], outline=accent, width=3)
        d.rectangle([62, 62, W - 62, H - 62], outline=accent, width=8)
    elif deco == "bande":
        d.rectangle([0, 0, 60, H], fill=accent)
    left = margin + (40 if deco == "bande" else 0)
    cw = W - left - margin

    def x_for(text, font):
        tw = d.textlength(text, font=font)
        return left + (cw - tw) / 2 if align == "center" else left

    # logo fictif (cercle + initiales) + en-tête
    y = 120
    ini = "".join(w[0] for w in univ.split() if w[0].isupper())[:3]
    r = 70
    cx = W // 2 if align == "center" else left + r
    d.ellipse([cx - r, y, cx + r, y + 2 * r], fill=accent)
    fl = load_font("sans", True, 42)
    d.text((cx, y + r), ini, font=fl, fill="white", anchor="mm")
    y += 2 * r + 30
    for text, size, bold in [(univ.upper(), 38, True), (fac, 32, False)]:
        f = load_font(fam, bold, size)
        for ln in wrap(d, text, f, cw):
            d.text((x_for(ln, f), y), ln, font=f, fill=(30, 30, 30)); y += size + 10
    y += 40
    d.line([left, y, left + cw, y], fill=accent, width=4)
    y += 70

    # type de diplôme
    f = load_font(fam, True, 40)
    dip = rng.choice(DIPLOMES)
    d.text((x_for(dip, f), y), dip, font=f, fill=accent); y += 130

    boxes, fields = {}, {}

    def block(name, lines, font, fill, gap_after, spacing=14, prefix=None, pfont=None):
        nonlocal y
        lx0 = ly0 = lx1 = None
        if prefix:  # étiquette (ex. "Présenté par :") ; dans la boîte seulement si box_mode == "label"
            xp = x_for(prefix, pfont)
            d.text((xp, y), prefix, font=pfont, fill=(90, 90, 90))
            lb = d.textbbox((xp, y), prefix, font=pfont)
            lx0, ly0, lx1 = lb[0], lb[1], lb[2]
            y += pfont.size + 16
        x0, y0, x1, y1 = W, y, 0, y
        for ln in lines:
            xx = x_for(ln, font)
            d.text((xx, y), ln, font=font, fill=fill)
            bb = d.textbbox((xx, y), ln, font=font)
            x0, x1, y1 = min(x0, bb[0]), max(x1, bb[2]), max(y1, bb[3])
            y += font.size + spacing
        if box_mode == "label" and lx0 is not None:
            x0, x1, y0 = min(x0, lx0), max(x1, lx1), ly0
        boxes[name] = (max(0, x0 - PAD), max(0, y0 - PAD), min(W, x1 + PAD), min(H, y1 + PAD))
        y += gap_after

    ft = load_font(fam, True, rng.choice([46, 52, 58]))
    block("THEME", wrap(d, theme, ft, cw), ft, (15, 15, 15), 110, spacing=18)
    fp, fn = load_font(fam, False, 30), load_font(fam, True, 38)
    block("AUTEURS", auteurs, fn, (25, 25, 25), 90, prefix="Présenté par :" if rng.random() < .8 else "Réalisé par :", pfont=fp)
    block("ENCADRANTS", encad, fn, (25, 25, 25), 90, prefix="Sous la direction de :" if rng.random() < .8 else "Encadré par :", pfont=fp)
    # année en bas de page (position fixe, séparée du reste)
    fa = load_font(fam, True, 40)
    ya = max(y + 30, H - 230)
    y = ya
    block("ANNEE", [annee], fa, accent, 0)
    d.text((x_for(ville, fp), ya + 70), ville, font=fp, fill=(90, 90, 90)) if ya + 70 + 30 < H - 70 else None

    for name, texts in zip(CLASSES, [[theme], auteurs, encad, [annee]]):
        fields[name] = {"text": " ".join(texts) if name == "THEME" else texts if name != "ANNEE" else annee,
                        "box_px": list(boxes[name])}
    return img, fields


# ---------------- gabarit « école d'ingénieurs » (inspiré de vraies couvertures, contenu fictif) ----------------
ECOLES = [  # (université, école, université EN, école EN, ville, domaine, sigle)
    ("Université de Kribilanga", "École Nationale Supérieure Polytechnique de Kribilanga",
     "THE UNIVERSITY OF KRIBILANGA", "NATIONAL HIGH POLYTECHNIC SCHOOL OF KRIBILANGA", "Kribilanga", "enspk-ukr.cm", "ENSPK"),
    ("Université Nord-Mbalé", "École Nationale Supérieure d'Ingénierie de Mbalé",
     "THE UNIVERSITY OF NORTH MBALE", "NATIONAL HIGHER SCHOOL OF ENGINEERING OF MBALE", "Mbalé", "ensim-unm.cm", "ENSIM"),
    ("Université de Bafoulan", "Institut Polytechnique de Bafoulan",
     "THE UNIVERSITY OF BAFOULAN", "POLYTECHNIC INSTITUTE OF BAFOULAN", "Bafoulan", "ipb-ubf.cm", "IPB"),
]
FILIERES = [("Génie Informatique et Télécommunications (GIT)", ["Génie Logiciel (GLO)", "Réseaux et Systèmes (RES)", "Data Science et IA (DSIA)"]),
            ("Génie Informatique et Numérique (GIN)", ["Systèmes d'information (SI)", "Cybersécurité (CYB)"])]
ENTREPRISES = ["Kamtech Solutions", "AfriData Services", "Nexor Digital", "Horizon Bank Africa", "Delta Conseil SARL", "Orbis Telecom"]
ROLES = ["Chargé de cours", "Responsable académique", "Assistant chargé de cours", "Chef de département", "Directeur général", "Ingénieur senior"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre"]


def render_enspd(rng, box_mode="value", g=1.0):
    """g < 1 resserre les espaces verticaux (utilisé quand le contenu est trop long)."""
    univ, ecole, univ_en, ecole_en, ville, dom, sigle = rng.choice(ECOLES)
    navy = rng.choice([(24, 64, 140), (20, 50, 120), (40, 90, 160)])
    bg = rng.choice([(222, 222, 218), (214, 219, 226), (232, 228, 214), (246, 246, 246)])
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    F = lambda fam, b, sz: load_font(fam, b, sz)
    ink = (20, 20, 20)

    # double cadre bleu avec motif de tirets
    d.rectangle([36, 36, W - 36, H - 36], outline=navy, width=4)
    d.rectangle([62, 62, W - 62, H - 62], outline=navy, width=3)
    for t in range(70, W - 70, 20):
        d.line([t, 49, t + 10, 49], fill=navy, width=8); d.line([t, H - 49, t + 10, H - 49], fill=navy, width=8)
    for t in range(70, H - 70, 20):
        d.line([49, t, 49, t + 10], fill=navy, width=8); d.line([W - 49, t, W - 49, t + 10], fill=navy, width=8)

    # en-tête bilingue sur deux colonnes + deux logos
    hf, step = F("serif", False, 18), 23
    tel = f"(237) 6{rng.randint(0, 99):02d} {rng.randint(10, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)}"
    bp = rng.randint(1000, 4999)
    col1 = ["RÉPUBLIQUE DU CAMEROUN", "Paix-Travail-Patrie", "*********", univ.upper(), "*********", ecole.upper(), "*********",
            f"B.P. {bp} {ville}", f"Tél. : {tel}", f"Site web : www.{dom}"]
    col2 = ["REPUBLIC OF CAMEROON", "Peace-Work-Fatherland", "*********", univ_en, "*********", ecole_en, "*********",
            f"P.O. Box {bp} {ville}", f"Phone : {tel}", f"Web site : www.{dom}"]
    yend = 0
    for cx, col in ((475, col1), (805, col2)):
        yy = 100
        for ln in col:
            for sub in wrap(d, ln, hf, 295):
                d.text((cx, yy), sub, font=hf, fill=ink, anchor="ma"); yy += step
        yend = max(yend, yy)
    c1, c2 = rng.choice([(navy, (240, 150, 40)), (navy, (200, 60, 50)), ((30, 100, 70), (230, 190, 40))])
    d.ellipse([130, 130, 260, 260], fill=c1); d.ellipse([145, 145, 245, 245], fill=bg); d.ellipse([160, 160, 230, 230], fill=c2)
    d.text((195, 195), sigle[:2], font=F("sans", True, 28), fill="white", anchor="mm")
    d.rounded_rectangle([985, 130, 1115, 260], radius=22, fill=navy)
    d.text((1050, 195), "Σ" + sigle[-1], font=F("sans", True, 56), fill="white", anchor="mm")
    y = max(yend, 280) + 30
    d.line([110, y, W - 110, y], fill=navy, width=5)
    y += int(40 * g)

    def tb(x, yy, text, font):
        return d.textbbox((x, yy), text, font=font)

    def inline(label, value, yy, fl, fv, under=True, fill=ink):
        """Écrit « label valeur » centré ; retourne (bbox_label, bbox_valeur)."""
        wl, wv = d.textlength(label + " ", font=fl), d.textlength(value, font=fv)
        x0 = (W - (wl + wv)) / 2
        d.text((x0, yy), label, font=fl, fill=fill)
        if under:
            d.line([x0, yy + fl.size + 4, x0 + d.textlength(label, font=fl), yy + fl.size + 4], fill=fill, width=2)
        d.text((x0 + wl, yy), value, font=fv, fill=fill)
        return tb(x0, yy, label, fl), tb(x0 + wl, yy, value, fv)

    # mention du diplôme (cadre ou non)
    ft = F("serif", True, 28)
    dip = f"Mémoire de fin d'études en vue de l'obtention du Diplôme d'Ingénieur de Conception à l'{ecole} ({sigle}) de l'{univ}."
    lines = wrap(d, dip, ft, 880)
    if rng.random() < .6:
        d.rectangle([110, y - 18, W - 110, y + len(lines) * 38 + 12], outline=navy, width=4)
    for ln in lines:
        d.text((W / 2, y), ln, font=ft, fill=ink, anchor="ma"); y += 38
    y += int(50 * g)

    fil, axes = rng.choice(FILIERES)
    fl, fv = F("serif", False, 28), F("serif", True, 28)
    inline("Filière :", fil, y, fl, fv, under=rng.random() < .5); y += 48
    if rng.random() < .6:
        inline("Axe :", rng.choice(axes), y, fl, fv, under=rng.random() < .5); y += 48
    y += int(40 * g)

    theme, auteurs, _enc, _an = make_content(rng)
    yr = rng.randint(2016, 2026)
    boxes, fields = {}, {}

    def finish(name, vb, lb):
        x0, y0, x1, y1 = vb
        if box_mode == "label" and lb is not None:
            x0, y0, x1, y1 = min(x0, lb[0]), min(y0, lb[1]), max(x1, lb[2]), max(y1, lb[3])
        boxes[name] = (max(0, x0 - PAD), max(0, y0 - PAD), min(W, x1 + PAD), min(H, y1 + PAD))

    def union(bbs):
        return (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs))

    # THÈME (étiquette « THÈME : » sur la première ligne, comme sur les vraies couvertures)
    fth = F("serif", True, 36)
    ttl = theme.upper() if rng.random() < .5 else theme
    tlines = wrap(d, "THÈME : " + ttl, fth, 860)
    blue = rng.random() < .4
    tcol = "white" if blue else ink
    if blue:
        d.rectangle([100, y - 22, W - 100, y + len(tlines) * 52 + 4], fill=(60, 110, 190), outline=navy, width=3)
    vbs, lbs = [], []
    for i, ln in enumerate(tlines):
        if i == 0:
            lab = "THÈME :"
            lb, vb = inline(lab, ln[len(lab):].strip(), y, fth, fth, under=True, fill=tcol)
            lbs.append(lb); vbs.append(vb)
        else:
            d.text((W / 2, y), ln, font=fth, fill=tcol, anchor="ma")
            vbs.append(tb(W / 2 - d.textlength(ln, font=fth) / 2, y, ln, fth))
        y += 52
    finish("THEME", union(vbs), union(lbs))
    y += int(40 * g)
    fe = F("serif_i", False, 27)
    entr = rng.choice(ENTREPRISES)
    m1, m2 = rng.sample(MOIS[:5], 1)[0], rng.choice(MOIS[5:])
    d.text((W / 2, y), f"Effectué du {rng.randint(1, 20):02d} {m1} au {rng.randint(1, 28):02d} {m2} {yr} à {entr}", font=fe, fill=ink, anchor="ma")
    y += int(80 * g)

    # AUTEURS (« Par : » + nom ; matricule / option hors boîte)
    fa, fp = F("serif", True, 36), F("serif", True, 30)
    names = [a.upper() for a in auteurs[:rng.choice([1, 1, 1, 2])]]
    mat = f"{rng.randint(17, 25)}G{rng.randint(0, 999):05d}"
    inline_mat = rng.random() < .3
    lab_bb = None
    wl = d.textlength("Par :", font=fp)
    d.text((W / 2 - wl / 2, y), "Par :", font=fp, fill=ink)
    lab_bb = tb(W / 2 - wl / 2, y, "Par :", fp)
    d.line([W / 2 - wl / 2, y + 34, W / 2 + wl / 2, y + 34], fill=ink, width=2)
    y += 56
    vbs = []
    for i, nm in enumerate(names):
        txt = nm + (f" - {mat}" if inline_mat and i == 0 else "")
        x0 = (W - d.textlength(txt, font=fa)) / 2
        d.text((x0, y), txt, font=fa, fill=ink); vbs.append(tb(x0, y, txt, fa)); y += 46
    finish("AUTEURS", union(vbs), lab_bb)
    if not inline_mat and rng.random() < .6:
        y += 14
        inline("Matricule :", mat, y, fl, fv); y += 46
    if rng.random() < .5:
        inline("Option :", rng.choice(axes).split(" (")[0], y, fl, fv); y += 46
    y += int(50 * g)

    # ENCADRANTS : une ou deux colonnes
    fn, fr, flb = F("serif", True, 28), F("serif_i", False, 25), F("serif", True, 27)

    def person():
        pre = rng.choice(PRENOMS)
        t = rng.choice(["Pr.", "Dr.", "Mme" if pre in FEMININ else "M."])
        return f"{t} {pre} {rng.choice(NOMS)}", rng.choice(ROLES)

    left = [person() for _ in range(rng.choice([1, 2]))]
    right = [person()] if rng.random() < .7 else []
    cols = [(W * (0.30 if right else 0.5), rng.choice(["Encadrants académiques :", "Encadrants pédagogiques :"]) if len(left) > 1 else "Encadrant académique :", left)]
    if right:
        cols.append((W * 0.70, rng.choice(["Encadrant professionnel :", "Encadrant industriel :"]), right))
    vbs, lbs, yend = [], [], y
    for cx, lab, people in cols:
        yy = y
        wl = d.textlength(lab, font=flb)
        d.text((cx - wl / 2, yy), lab, font=flb, fill=ink)
        d.line([cx - wl / 2, yy + 32, cx + wl / 2, yy + 32], fill=ink, width=2)
        lbs.append(tb(cx - wl / 2, yy, lab, flb)); yy += 52
        for nm, role in people:
            d.text((cx, yy), nm, font=fn, fill=ink, anchor="ma"); vbs.append(tb(cx - d.textlength(nm, font=fn) / 2, yy, nm, fn)); yy += 38
            d.text((cx, yy), role, font=fr, fill=(50, 50, 50), anchor="ma"); vbs.append(tb(cx - d.textlength(role, font=fr) / 2, yy, role, fr)); yy += 52
        yend = max(yend, yy)
    finish("ENCADRANTS", union(vbs), union(lbs))
    y = yend + int(40 * g)
    if y + 30 > H - 125 and g > 0.5:
        return None  # trop long : on recommence avec des espaces réduits

    # ANNÉE (en bas, parfois dans un bandeau bleu)
    fy = F("serif", True, 32)
    txt = f"Année académique : {yr - 1}-{yr}"
    ya = max(y + 30, H - 215)
    tw = d.textlength(txt, font=fy)
    if rng.random() < .5:
        d.rectangle([(W - tw) / 2 - 24, ya - 14, (W + tw) / 2 + 24, ya + 52], fill=(60, 110, 190), outline=navy, width=3)
        d.text((W / 2, ya), txt, font=fy, fill="white", anchor="ma")
    else:
        d.text((W / 2, ya), txt, font=fy, fill=ink, anchor="ma")
    boxes["ANNEE"] = (max(0, (W - tw) / 2 - PAD), max(0, ya - PAD), min(W, (W + tw) / 2 + PAD), min(H, ya + 40 + PAD))

    out_txt = {"THEME": theme, "AUTEURS": names, "ENCADRANTS": [n for n, _ in left + right], "ANNEE": txt}
    for name in CLASSES:
        fields[name] = {"text": out_txt[name], "box_px": list(boxes[name])}
    return img, fields


def to_yolo(box):
    x0, y0, x1, y1 = box
    return ((x0 + x1) / 2 / W, (y0 + y1) / 2 / H, (x1 - x0) / W, (y1 - y0) / H)

def generate(n, seed, out, lot=LOTS["couvertures"], box_mode="value", style="mixte"):
    out = Path(out)
    for s in ("images", "labels", "fields"):
        (out / s).mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(1, n + 1):
        rng = random.Random(seed * 100000 + i)
        doc_id = id_lot(lot, i)
        st = style if style != "mixte" else ("enspd" if random.Random(seed * 7919 + i).random() < .5 else "classique")
        img, fields = render(doc_id, rng, box_mode, st)
        img.save(out / "images" / f"{doc_id}.png")
        lab = [f"{c} " + " ".join(f"{v:.6f}" for v in to_yolo(tuple(fields[name]["box_px"])))
               for c, name in enumerate(CLASSES)]
        (out / "labels" / f"{doc_id}.txt").write_text("\n".join(lab) + "\n")
        (out / "fields" / f"{doc_id}.json").write_text(json.dumps(
            {"doc_id": doc_id, "source_kind": "synthetic", "style": st, "label": "memoire", "width": W, "height": H,
             "fields": fields}, ensure_ascii=False, indent=2), encoding="utf-8")
        rows.append([doc_id, "synthetic", "memoire", st, f"images/{doc_id}.png", f"labels/{doc_id}.txt", f"fields/{doc_id}.json"])
    with open(out / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["doc_id", "source_kind", "label", "style", "image", "yolo", "fields"])
        w.writerows(rows)
    return len(rows)

def check(out):
    """Retourne la liste des erreurs (vide = OK)."""
    out, errs = Path(out), []
    idx = out / "index.csv"
    if not idx.exists():
        return ["index.csv manquant"]
    with open(idx, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        errs.append("index vide")
    seen = set()
    for r in rows:
        did = r["doc_id"]
        if did in seen: errs.append(f"{did}: doc_id en double")
        if not MOTIF_DOC_ID.match(did): errs.append(f"{did}: identifiant hors contrat (attendu MNM-XXXXXX)")
        seen.add(did)
        if r["source_kind"] != "synthetic": errs.append(f"{did}: source_kind != synthetic")
        for k in ("image", "yolo", "fields"):
            if not (out / r[k]).exists(): errs.append(f"{did}: fichier manquant {r[k]}"); break
        else:
            with Image.open(out / r["image"]) as im:
                if im.size != (W, H) or im.mode != "RGB": errs.append(f"{did}: format {im.size} {im.mode}")
            lines = (out / r["yolo"]).read_text().split("\n")
            lines = [l for l in lines if l.strip()]
            if len(lines) != 4: errs.append(f"{did}: {len(lines)} boîtes au lieu de 4"); continue
            px = []
            for c, l in enumerate(lines):
                p = l.split()
                cls, cx, cy, w, h = int(p[0]), *map(float, p[1:])
                if cls != c: errs.append(f"{did}: classe {cls} attendue {c}")
                if w <= 0 or h <= 0 or cx - w/2 < -1e-6 or cx + w/2 > 1 + 1e-6 or cy - h/2 < -1e-6 or cy + h/2 > 1 + 1e-6:
                    errs.append(f"{did}: boîte {CLASSES[c]} hors page ou vide")
                px.append(((cx - w/2) * W, (cy - h/2) * H, (cx + w/2) * W, (cy + h/2) * H))
            for a in range(4):
                for b in range(a + 1, 4):
                    A, B = px[a], px[b]
                    if min(A[2], B[2]) > max(A[0], B[0]) and min(A[3], B[3]) > max(A[1], B[1]):
                        errs.append(f"{did}: chevauchement {CLASSES[a]}/{CLASSES[b]}")
    return errs

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data_synthetique")
    ap.add_argument("--lot", type=int, default=LOTS["couvertures"],
                    help="numéro de lot 0 à 99 (défaut 10 -> MNM-210001, MNM-210002…)")
    ap.add_argument("--box-mode", choices=["value", "label"], default="value",
                    help="value = boîte sur le nom seul (défaut) ; label = inclut « Présenté par : »")
    ap.add_argument("--style", choices=["mixte", "classique", "enspd"], default="mixte",
                    help="gabarit : classique, enspd (école d'ingénieurs, 2 colonnes) ou mixte (défaut)")
    ap.add_argument("--check", metavar="DOSSIER")
    a = ap.parse_args()
    if a.check:
        e = check(a.check)
        print("\n".join(e) if e else "CONTRÔLE OK")
        sys.exit(1 if e else 0)
    print(f"{generate(a.n, a.seed, a.out, a.lot, a.box_mode, a.style)} couvertures générées dans {a.out}")
