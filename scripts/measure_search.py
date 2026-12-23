"""Mesure du temps de réponse de la recherche (objectif O4 : < 3 s, p95).

Données 100 % FICTIVES, générées ici. ATTENTION : le script VIDE la base ciblée (TRUNCATE ... CASCADE) avant de la remplir.
À lancer uniquement sur une base PostgreSQL locale jetable, déjà migrée :
    BENCHMARK_DATABASE_URL=postgresql+psycopg://...@localhost/mnemia_bench \
    MNEMIA_BENCHMARK_CONFIRM=WIPE python scripts/measure_search.py

DATABASE_URL n'est jamais lu : un .env de production chargé par erreur ne peut pas être visé.
"""

from __future__ import annotations

import os
import platform
import random
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urlsplit

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

sys.path.insert(0, os.getcwd())
from backend.db.models.identity import User  # noqa: E402
from backend.services.search.params import SearchRequest  # noqa: E402
from backend.services.search.service import search_memories  # noqa: E402
from backend.tests.search_factories import make_memory, make_program, make_user  # noqa: E402

TODAY = date(2026, 12, 16)
N_MEMORIES, N_CLIENTS, REPEATS = 1000, 50, 20
WORDS = ("détection fissures béton réseau neuronal image santé énergie solaire agriculture "
         "mobile sécurité données prévision traitement signal capteur robot langage graphe "
         "cloud blockchain routage antenne eau climat transport").split()
SURNAMES = ("Ngassa", "Kamga", "Mbarga", "Biya", "Tchoua", "Fotso", "Nkoulou", "Essomba")
QUERIES = {
    "phrase libre": dict(q="mémoires de 2025 sur la détection de fissures, filière SDIA"),
    "mot seul": dict(q="réseau"),
    "encadrant+année": dict(q="travaux encadrés par Ngassa en 2024"),
    "critères seuls": dict(annee="2025", filiere="GI"),
    "faute de frappe": dict(q="detectoin fisures"),
}

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}


def benchmark_url() -> str:
    """Renvoie l'URL de la base jetable, ou arrête le script si la cible n'est pas sûre."""
    url = os.environ.get("BENCHMARK_DATABASE_URL", "").strip()
    if not url:
        sys.exit("Refusé : définis BENCHMARK_DATABASE_URL (DATABASE_URL n'est volontairement pas lu).")
    if os.environ.get("MNEMIA_BENCHMARK_CONFIRM") != "WIPE":
        sys.exit("Refusé : ce script vide la base. Confirme avec MNEMIA_BENCHMARK_CONFIRM=WIPE.")
    if os.environ.get("APP_ENV", "").strip().casefold() == "production":
        sys.exit("Refusé : APP_ENV=production.")
    host = (urlsplit(url).hostname or "").casefold()
    if host not in LOCAL_HOSTS:
        sys.exit(f"Refusé : l'hôte {host or '(vide)'} n'est pas local. Utilise une base PostgreSQL locale jetable.")
    return url


url = benchmark_url()
engine = create_engine(url, pool_size=N_CLIENTS, max_overflow=0)
rng = random.Random(42)

with Session(engine) as s:
    s.execute(text("TRUNCATE memories, people, programs, users, user_roles, roles RESTART IDENTITY CASCADE"))
    s.commit()
    sdia = make_program(s, "SDIA", "Sciences des Données et Intelligence Artificielle")
    gi = make_program(s, "GI", "Génie Informatique")
    user = make_user(s, ("student",))
    for i in range(N_MEMORIES):
        theme = " ".join(rng.sample(WORDS, 4))
        make_memory(
            s, f"{theme} (fictif {i})", abstract=" ".join(rng.choices(WORDS, k=40)),
            year=rng.choice((2022, 2023, 2024, 2025, 2026)), program=rng.choice((sdia, gi)),
            authors=(f"{rng.choice(SURNAMES)} Auteur{i}",),
            supervisors=(f"{rng.choice(SURNAMES)} Encadrant{i % 15}",), commit=False,
        )
    s.commit()
    s.execute(text("ANALYZE"))
    s.commit()
    user_id = user.id


def timed(params: dict) -> float:
    with Session(engine) as session:
        u = session.get(User, user_id)
        start = time.perf_counter()
        page = search_memories(session, u, SearchRequest(**params), TODAY)
        for hit in page.hits:  # inclut le chargement des relations utilisées par l'API
            _ = hit.memory.program, [p.person.full_name for p in hit.memory.participants]
        return time.perf_counter() - start


def pct(values, p):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(p * (len(ordered) - 1))))]


with engine.connect() as c:
    version = c.scalar(text("show server_version"))
print(f"Configuration : {platform.platform()} | {os.cpu_count()} CPU | PostgreSQL {version} | "
      f"{N_MEMORIES} mémoires fictives | PDF : aucun (liste seule)")
print(f"{'requête':<18}{'mode':<22}{'p50 ms':>8}{'p95 ms':>8}{'max ms':>8}")
worst_p95 = 0.0
for name, params in QUERIES.items():
    timed(params)  # chauffe : cache froid exclu, précisé dans le rapport
    seq = [timed(params) for _ in range(REPEATS)]
    with ThreadPoolExecutor(N_CLIENTS) as pool:
        conc = list(pool.map(lambda _: timed(params), range(N_CLIENTS * 4)))
    for mode, values in (("séquentiel (20)", seq), (f"{N_CLIENTS} simultanés (200)", conc)):
        p95 = pct(values, 0.95)
        worst_p95 = max(worst_p95, p95)
        print(f"{name:<18}{mode:<22}{statistics.median(values)*1000:8.1f}{p95*1000:8.1f}{max(values)*1000:8.1f}")
print(f"\nPire p95 observé : {worst_p95*1000:.1f} ms — objectif O4 (< 3000 ms) : "
      f"{'ATTEINT' if worst_p95 < 3 else 'NON ATTEINT'} sur ce jeu et cette machine.")
