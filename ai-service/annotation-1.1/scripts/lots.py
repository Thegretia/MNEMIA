"""Usage : python lots.py manifest.csv registre_lots.csv  (colonnes : document_id, split)
Le manifeste doit contenir uniquement les couvertures de mémoires."""
import csv, sys, random
A11 = ["HALIMATOU","MENEHENOUE","KWARISSA","TSAGUE","DASSI","KONO"]
A13 = ["TCHAKOENG","TCHATCHOUANG","DILANGUE","DJONTU"]
rows = sorted(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")), key=lambda r: r["document_id"])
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
with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["document_id","split","annotateur","verificateur","statut","anomalie"]); w.writerows(out)
print(charge)
