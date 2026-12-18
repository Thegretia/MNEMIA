"""Usage : python lots.py manifest.csv registre_lots.csv  (colonnes : document_id, split)
Le manifeste doit contenir uniquement les couvertures de mémoires.
v2 (correctif) - même ligne de commande, mêmes colonnes de sortie, même graine. Changements :
  1. REFUSE de tourner si une ligne a un split vide ou inconnu (avant : tout partait dans le pool commun,
     donc le test scellé n'était plus réservé à 1.1 sans aucun message) ;
  2. exclut d'abord les fichiers illisibles (etat_lecture != ok) et les doublons de document_id (garde le 1er nom de fichier
     par ordre alphabétique) ; la liste est écrite dans <sortie>_exclus.csv avec le motif. Le contrôle du split ne porte
     ensuite que sur les lignes retenues.
v3 (18/12) : un document_id hors contrat (autre que MNM-XXXXXX) est exclu avec le motif identifiant_hors_contrat."""
import csv, re, sys, random
A11 = ["HALIMATOU","MENEHENOUE","KWARISSA","TSAGUE","DASSI","KONO"]
A13 = ["TCHAKOENG","TCHATCHOUANG","DILANGUE","DJONTU"]
SPLITS_OK = ("train", "val", "test")
src, dst = sys.argv[1], sys.argv[2]
tous = list(csv.DictReader(open(src, encoding="utf-8-sig")))
exclus, vus, rows = [], set(), []
for r in sorted(tous, key=lambda r: (r["document_id"], r.get("nom_fichier", ""))):
    if not re.fullmatch(r"MNM-[0-9]{6}", r["document_id"]):
        exclus.append([r["document_id"], r.get("nom_fichier", ""), "identifiant_hors_contrat"]); continue
    if r.get("etat_lecture", "ok") != "ok":
        exclus.append([r["document_id"], r.get("nom_fichier", ""), "illisible"]); continue
    if r["document_id"] in vus:
        exclus.append([r["document_id"], r.get("nom_fichier", ""), "doublon"]); continue
    vus.add(r["document_id"]); rows.append(r)
vides = [r for r in rows if (r.get("split") or "").strip() == "" or not r["split"].strip().startswith(SPLITS_OK)]
if vides:
    sys.exit(f"ARRET : {len(vides)} ligne(s) sur {len(rows)} sans split valide (attendu : train, val ou test*). "
             "Sans split, le test scellé ne peut pas être réservé à 1.1. Faire compléter le manifeste par 1.1 (DASSI).")
if not rows:
    sys.exit("ARRET : aucune ligne exploitable après exclusions.")
rng = random.Random(42); rng.shuffle(rows)
charge = {n: 0 for n in A11 + A13}
# le test scellé d'abord, réservé à 1.1 (1.3 entraîne le détecteur)
rows.sort(key=lambda r: not r["split"].startswith("test"))
nb_double = max(1, -(-len(rows) // 10))
doubles = {r["document_id"] for r in rng.sample(rows, nb_double)}
out = []
for r in rows:
    pool = A11 if r["split"].startswith("test") else A11 + A13
    a = min(pool, key=charge.get); charge[a] += 1
    v = ""
    if r["document_id"] in doubles:
        v = min([n for n in pool if n != a], key=charge.get); charge[v] += 1
    out.append([r["document_id"], r["split"], a, v, "a_faire", ""])
with open(dst, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["document_id","split","annotateur","verificateur","statut","anomalie"]); w.writerows(out)
if exclus:
    with open(dst.rsplit(".", 1)[0] + "_exclus.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["document_id","nom_fichier","motif"]); w.writerows(exclus)
print(charge)
print(f"{len(out)} documents répartis, {len(exclus)} exclus")
