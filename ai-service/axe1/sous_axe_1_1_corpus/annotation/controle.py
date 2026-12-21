"""Usage : python controle.py dossier_annotateur dossier_reference [seuil_iou=0.8]
Vérifie le format YOLO et liste les boîtes à corriger (IoU < seuil, absentes ou en trop).
v2 (correctif) - même ligne de commande. Changements :
  1. un fichier invalide ne fait plus planter tout le lot : il est signalé et ignoré, le contrôle continue ;
  2. lecture en UTF-8 ; code de sortie 1 si au moins un fichier invalide ; seuil IoU réglable (3e argument)."""
import sys, pathlib
def lire(p):
    out = []
    for n, l in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
        if not l.strip(): continue
        try:
            c, *v = l.split(); c = int(c); x, y, w, h = map(float, v)
        except ValueError:
            raise ValueError(f"{p}:{n} ligne mal formée (attendu : 5 champs)")
        if not (c in range(4) and w > 0 and h > 0 and x-w/2 >= -1e-6 and y-h/2 >= -1e-6 and x+w/2 <= 1+1e-6 and y+h/2 <= 1+1e-6):
            raise ValueError(f"{p}:{n} invalide (classe hors 0-3, taille nulle ou boîte hors image)")
        out.append((c, x-w/2, y-h/2, x+w/2, y+h/2))
    return out
def iou(a, b):
    i = max(0, min(a[3],b[3])-max(a[1],b[1])) * max(0, min(a[4],b[4])-max(a[2],b[2]))
    s = lambda z: (z[3]-z[1])*(z[4]-z[2])
    return i / (s(a)+s(b)-i)
A, B = map(pathlib.Path, sys.argv[1:3])
seuil = float(sys.argv[3]) if len(sys.argv) > 3 else 0.8
total = faux = invalides = compares = manquants = 0
if not (A.is_dir() and B.is_dir()):
    sys.exit("ARRET : dossier introuvable")
noms = sorted({p.name for d in (A, B) for p in d.glob("*.txt") if p.name != "classes.txt"})
for n in noms:
    if not (A/n).exists() or not (B/n).exists():
        print(n, ": fichier manquant d'un côté"); manquants += 1; continue
    try:
        a, b = lire(A/n), lire(B/n)
    except ValueError as e:
        print("INVALIDE ignoré :", e); invalides += 1; continue
    compares += 1
    paires = sorted(((iou(x,y), i, j) for i,x in enumerate(a) for j,y in enumerate(b) if x[0]==y[0]), reverse=True)
    ua, ub, ok = set(), set(), 0
    for s, i, j in paires:
        if i in ua or j in ub: continue
        ua.add(i); ub.add(j)
        if s >= seuil: ok += 1
        else: print(n, f": classe {a[i][0]} IoU={s:.2f}")
    t = len(a) + len(b) - len(ua)
    if len(a) != len(ua) or len(b) != len(ub): print(n, ": boîtes absentes, en trop ou de classe différente")
    total += t; faux += t - ok
if not compares:
    sys.exit("ARRET : aucune page comparée, vérifier les dossiers")
print(f"Pages comparées : {compares} | manquantes d'un côté : {manquants}")
print(f"Boîtes : {total} | à corriger : {faux} | taux : {faux/total if total else 0:.1%} | seuil IoU {seuil} | fichiers invalides : {invalides}")
sys.exit(1 if invalides or manquants else 0)
