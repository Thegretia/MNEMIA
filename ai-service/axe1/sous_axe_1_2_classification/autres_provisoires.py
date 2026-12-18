"""Documents « autre » PROVISOIRES (fictifs) pour tester le code de la branche image.

À utiliser seulement tant que les « autre » de Tsague Tip ne sont pas livrés. Ne pas s'en servir pour les
résultats du rapport. Même disposition que couvertures_synthetiques.py (images/ + index.csv).
Gabarits : facture, lettre, page_de_livre, affiche, rapport_stage (négatif difficile : page de titre
qui ressemble à une couverture mais n'est PAS un mémoire : pas de jury, pas de « soutenu le »).
"""
import argparse, csv, random
from pathlib import Path
from PIL import Image, ImageDraw
from sous_axe_1_1_corpus.generateurs.couvertures_synthetiques import W, H, load_font, wrap, PRENOMS, NOMS, ETABS

MOTS = ("le la les de des un une et pour avec dans sur par plus son ses notre votre cette ces service client projet "
        "mois année équipe travail rapport données système réseau paiement livraison commande contrat article date").split()
LABEL_ART = ["Ordinateur portable", "Câble réseau", "Routeur Wi-Fi", "Clavier", "Écran 24 pouces", "Disque dur 1 To", "Onduleur"]
ENTREPRISES = ["Kamtech Solutions", "AfriData Services", "Nexor Digital", "Delta Conseil SARL", "Orbis Telecom"]


def _phrase(rng, n):
    return " ".join(rng.choice(MOTS) for _ in range(n)).capitalize() + "."


def _paragraphs(d, rng, font, y, x, w, n, step):
    for _ in range(n):
        for ln in wrap(d, _phrase(rng, rng.randint(14, 40)), font, w):
            d.text((x, y), ln, font=font, fill=(25, 25, 25)); y += step
        y += step // 2
    return y


def facture(rng):
    img = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(img)
    c = rng.choice(ETABS)[3]; ent = rng.choice(ENTREPRISES)
    d.rectangle([0, 0, W, 170], fill=c); d.text((90, 85), ent.upper(), font=load_font("sans", True, 52), fill="white", anchor="lm")
    d.text((W - 90, 85), f"FACTURE N° {rng.randint(100, 9999)}", font=load_font("sans", True, 40), fill="white", anchor="rm")
    f, fb = load_font("sans", False, 28), load_font("sans", True, 28)
    d.text((90, 230), f"Client : {rng.choice(PRENOMS).strip()} {rng.choice(NOMS)}", font=fb, fill="black")
    d.text((90, 275), f"Date : {rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(2018, 2026)}", font=f, fill="black")
    y = 380; d.rectangle([90, y, W - 90, y + 50], fill=(230, 230, 230))
    for x, t in ((100, "Désignation"), (760, "Qté"), (900, "P.U."), (1040, "Total")): d.text((x, y + 12), t, font=fb, fill="black")
    y += 60; tot = 0
    for _ in range(rng.randint(3, 9)):
        q, pu = rng.randint(1, 10), rng.randint(5, 900) * 100
        d.text((100, y), rng.choice(LABEL_ART), font=f, fill="black"); d.text((760, y), str(q), font=f, fill="black")
        d.text((900, y), f"{pu:,}".replace(",", " "), font=f, fill="black"); d.text((1040, y), f"{q * pu:,}".replace(",", " "), font=f, fill="black")
        d.line([90, y + 42, W - 90, y + 42], fill=(200, 200, 200)); y += 55; tot += q * pu
    d.text((W - 90, y + 40), f"TOTAL : {tot:,} FCFA".replace(",", " "), font=load_font("sans", True, 36), fill=c, anchor="rm")
    return img


def lettre(rng):
    img = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(img)
    f, fb = load_font("serif", False, 30), load_font("serif", True, 30)
    d.text((110, 120), f"{rng.choice(PRENOMS).strip()} {rng.choice(NOMS)}", font=fb, fill="black")
    d.text((110, 165), f"BP {rng.randint(100, 9999)} {rng.choice(['Douala', 'Yaoundé', 'Garoua'])}", font=f, fill="black")
    d.text((W - 110, 260), f"{rng.choice(['Douala', 'Yaoundé'])}, le {rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(2018, 2026)}", font=f, fill="black", anchor="ra")
    d.text((W - 110, 340), "À Monsieur le Directeur", font=fb, fill="black", anchor="ra")
    d.text((110, 460), "Objet : " + rng.choice(["Demande de stage", "Lettre de motivation", "Demande d'attestation", "Réclamation"]), font=fb, fill="black")
    y = _paragraphs(d, rng, f, 540, 110, W - 220, rng.randint(3, 5), 42)
    d.text((W - 110, y + 60), "Veuillez agréer mes salutations distinguées.", font=f, fill="black", anchor="ra")
    return img


def page_de_livre(rng):
    img = Image.new("RGB", (W, H), (252, 250, 244)); d = ImageDraw.Draw(img)
    f = load_font("serif", False, 31)
    d.text((W / 2, 150), f"Chapitre {rng.randint(1, 20)}", font=load_font("serif", True, 40), fill="black", anchor="mm")
    _paragraphs(d, rng, f, 260, 150, W - 300, rng.randint(6, 9), 44)
    d.text((W / 2, H - 100), str(rng.randint(2, 300)), font=f, fill="black", anchor="mm")
    return img


def affiche(rng):
    c = rng.choice(ETABS)[3]
    img = Image.new("RGB", (W, H), c); d = ImageDraw.Draw(img)
    big = load_font("sans", True, 110)
    y = 260
    for ln in wrap(d, rng.choice(["JOURNÉE PORTES OUVERTES", "CONFÉRENCE SUR L'INNOVATION", "FESTIVAL DE MUSIQUE", "FORUM DES MÉTIERS"]), big, W - 200):
        d.text((W / 2, y), ln, font=big, fill="white", anchor="ma"); y += 135
    d.rectangle([140, 900, W - 140, 1300], fill="white")
    f = load_font("sans", True, 46)
    d.text((W / 2, 1000), f"Le {rng.randint(1, 28)} / {rng.randint(1, 12)} / {rng.randint(2024, 2026)}", font=f, fill=c, anchor="mm")
    d.text((W / 2, 1100), "Entrée libre", font=f, fill="black", anchor="mm")
    d.text((W / 2, 1200), f"Contact : (237) 6{rng.randint(10, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)}", font=load_font("sans", False, 34), fill="black", anchor="mm")
    return img


def rapport_stage(rng):
    """NÉGATIF DIFFICILE : page de titre qui ressemble à une couverture mais n'est pas un mémoire."""
    bg = rng.choice([(255, 255, 255), (244, 244, 248)])
    img = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(img)
    univ, fac, _, c = rng.choice(ETABS)
    if rng.random() < .6: d.rectangle([60, 60, W - 60, H - 60], outline=c, width=6)
    fam = rng.choice(["serif", "sans"]); y = 150
    d.text((W / 2, y), univ.upper(), font=load_font(fam, True, 40), fill="black", anchor="ma"); y += 60
    d.text((W / 2, y), fac, font=load_font(fam, False, 32), fill="black", anchor="ma"); y += 180
    d.text((W / 2, y), rng.choice(["RAPPORT DE STAGE", "RAPPORT DE PROJET TUTORÉ", "RAPPORT D'ACTIVITÉS"]), font=load_font(fam, True, 56), fill=c, anchor="ma"); y += 150
    ft = load_font(fam, True, 40)
    for ln in wrap(d, _phrase(rng, rng.randint(6, 12))[:-1], ft, W - 300):
        d.text((W / 2, y), ln, font=ft, fill="black", anchor="ma"); y += 56
    y += 120; fn = load_font(fam, False, 34)
    d.text((W / 2, y), f"Stagiaire : {rng.choice(PRENOMS).strip()} {rng.choice(NOMS)}", font=fn, fill="black", anchor="ma"); y += 60
    d.text((W / 2, y), f"Entreprise d'accueil : {rng.choice(ENTREPRISES)}", font=fn, fill="black", anchor="ma"); y += 60
    d.text((W / 2, y), f"Période : {rng.choice(['juillet', 'août', 'juin'])} {rng.randint(2018, 2026)}", font=fn, fill="black", anchor="ma")
    return img


GABARITS = [facture, lettre, page_de_livre, affiche, rapport_stage]


def generate_others(n, seed, out, lot=None):
    """Documents « autre » provisoires, identifiants du lot 11 (MNM-211001…) ou du lot donné."""
    from commun.corpus import LOTS, id_lot

    lot = LOTS["autres_provisoires"] if lot is None else lot
    out = Path(out); (out / "images").mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(1, n + 1):
        rng = random.Random(seed * 100003 + i)
        g = GABARITS[(i - 1) % len(GABARITS)]
        did = id_lot(lot, i)
        g(rng).save(out / "images" / f"{did}.png")
        rows.append([did, "synthetic", "autre", g.__name__, f"images/{did}.png", "true"])
    with open(out / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["doc_id", "source_kind", "label", "style", "image", "provisional"]); w.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=100); ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="../autre_provisoire"); a = ap.parse_args()
    print(f"{generate_others(a.n, a.seed, a.out)} documents « autre » PROVISOIRES générés dans {a.out}")
