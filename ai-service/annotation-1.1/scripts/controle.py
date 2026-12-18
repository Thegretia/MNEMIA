"""Usage : python controle.py dossier_annotateur dossier_reference
Vérifie le format YOLO et liste les boîtes à corriger (IoU < 0,8, absentes ou en trop)."""
import sys, pathlib
def lire(p):
    out = []
    for n, l in enumerate(p.read_text().split("\n"), 1):
        if not l.strip(): continue
        c, *v = l.split(); c = int(c); x, y, w, h = map(float, v)
        assert c in range(4) and w > 0 and h > 0 and x-w/2 >= -1e-6 and y-h/2 >= -1e-6 and x+w/2 <= 1+1e-6 and y+h/2 <= 1+1e-6, f"{p}:{n} invalide"
        out.append((c, x-w/2, y-h/2, x+w/2, y+h/2))
    return out
def iou(a, b):
    i = max(0, min(a[3],b[3])-max(a[1],b[1])) * max(0, min(a[4],b[4])-max(a[2],b[2]))
    s = lambda z: (z[3]-z[1])*(z[4]-z[2])
    return i / (s(a)+s(b)-i)
A, B = map(pathlib.Path, sys.argv[1:3])
total = faux = 0
noms = sorted({p.name for d in (A, B) for p in d.glob("*.txt") if p.name != "classes.txt"})
for n in noms:
    if not (A/n).exists() or not (B/n).exists():
        print(n, ": fichier manquant d'un côté"); continue
    a, b = lire(A/n), lire(B/n)
    paires = sorted(((iou(x,y), i, j) for i,x in enumerate(a) for j,y in enumerate(b) if x[0]==y[0]), reverse=True)
    ua, ub, ok = set(), set(), 0
    for s, i, j in paires:
        if i in ua or j in ub: continue
        ua.add(i); ub.add(j)
        if s >= 0.8: ok += 1
        else: print(n, f": classe {a[i][0]} IoU={s:.2f}")
    t = len(a) + len(b) - len(ua)
    if len(a) != len(ua) or len(b) != len(ub): print(n, ": boîtes absentes, en trop ou de classe différente")
    total += t; faux += t - ok
print(f"Boîtes : {total} | à corriger : {faux} | taux : {faux/total if total else 0:.1%}")
