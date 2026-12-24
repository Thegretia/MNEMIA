"""API de RÉFÉRENCE du contrat testé (tâches 17 et 18).

Ce n'est PAS le vrai backend de la plateforme : c'est une implémentation minimale
(Flask, état en mémoire) du comportement attendu, qui sert à :
  1. valider que les tests automatisés sont corrects et exécutables dès maintenant ;
  2. servir de spécification exécutable à l'équipe backend (sous-axe 2.1).
Les tests visent le vrai backend en définissant API_BASE_URL (voir README).
"""
import copy
import datetime as dt
import re
from functools import wraps

import jwt
from flask import Flask, jsonify, make_response, request, g
from werkzeug.security import check_password_hash, generate_password_hash

SECRET = "cle-de-test-uniquement"
VALID_ROLES = ("etudiant", "enseignant", "personnel_administratif", "administrateur")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_FAILS = 5
YEAR_RE = re.compile(r"^\d{4}$")


def create_app(seed):
    app = Flask(__name__)
    seed = copy.deepcopy(seed)
    pwd_hash = generate_password_hash(seed["password"], method="pbkdf2:sha256:1000")
    users = {}
    for u in seed["users"]:
        users[u["id"]] = {**u, "password_hash": pwd_hash, "fails": 0, "last_login": None}
    registrations = {r["id"]: r for r in seed["registrations"]}
    memoires = {m["id"]: m for m in seed["memoires"]}
    audit = []
    counters = {"user": max(users) + 1}

    def now():
        return dt.datetime.now(dt.timezone.utc).isoformat()

    def err(code, message, status):
        return make_response(jsonify({"error": {"code": code, "message": message}}), status)

    def log(action, target, result="succes"):
        actor = g.user["email"] if getattr(g, "user", None) else "anonyme"
        audit.append({"at": now(), "actor": actor, "action": action, "target": target, "result": result})

    def public(u):
        return {"id": u["id"], "name": u["name"], "email": u["email"], "roles": list(u["roles"]),
                "status": u["status"], "last_login": u["last_login"]}

    def require(*allowed):
        def deco(fn):
            @wraps(fn)
            def wrapper(*a, **kw):
                token = request.cookies.get("access_token")
                if not token:
                    return err("non_authentifie", "Connexion requise.", 401)
                try:
                    claims = jwt.decode(token, SECRET, algorithms=["HS256"])
                except jwt.PyJWTError:
                    return err("session_invalide", "Session expirée ou invalide.", 401)
                user = users.get(int(claims.get("sub", 0)) if str(claims.get("sub", "")).isdigit() else None)
                if user is None:
                    return err("session_invalide", "Compte introuvable.", 401)
                if user["status"] == "desactive":
                    return err("compte_desactive", "Ce compte est désactivé.", 403)
                g.user = user
                # Les rôles sont relus en base à chaque requête : un retrait de rôle est immédiat.
                if allowed and not set(allowed) & set(user["roles"]):
                    log("acces_refuse", request.path, "echec")
                    return err("acces_refuse", "Vous n'avez pas le droit d'accéder à cette page.", 403)
                return fn(*a, **kw)
            return wrapper
        return deco

    # ---------------------------------------------------------------- auth
    @app.post("/api/auth/login")
    def login():
        body = request.get_json(silent=True) or {}
        email = str(body.get("email", "")).strip().lower()
        user = next((u for u in users.values() if u["email"].lower() == email), None)
        if user and user["status"] == "bloque_temporairement":
            return err("compte_bloque", "Compte bloqué temporairement. Réessayez plus tard.", 423)
        if user is None or not check_password_hash(user["password_hash"], str(body.get("password", ""))):
            if user:
                user["fails"] += 1
                if user["fails"] >= MAX_FAILS:
                    user["status"] = "bloque_temporairement"
            return err("identifiants_invalides", "E-mail ou mot de passe incorrect.", 401)
        if user["status"] == "desactive":
            return err("compte_desactive", "Ce compte est désactivé.", 403)
        user["fails"] = 0
        user["last_login"] = now()
        token = jwt.encode({"sub": str(user["id"]),
                            "exp": dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)},
                           SECRET, algorithm="HS256")
        resp = make_response(jsonify({"user": public(user)}))
        resp.set_cookie("access_token", token, httponly=True, secure=True, samesite="Strict", max_age=3600)
        return resp

    @app.get("/api/auth/me")
    @require()
    def me():
        return jsonify({"user": public(g.user)})

    # --------------------------------------------------------- tâche 17
    @app.get("/api/admin/stats")
    @require("personnel_administratif", "administrateur")
    def stats():
        published = [m for m in memoires.values() if m["status"] == "publie"]
        yf, yt = request.args.get("year_from"), request.args.get("year_to")
        for v in (yf, yt):
            if v is not None and not YEAR_RE.match(v):
                return err("parametre_invalide", "Les années doivent comporter 4 chiffres.", 400)
        years_all = [m["year"] for m in published] or [dt.date.today().year]
        yf = int(yf) if yf else min(years_all)
        yt = int(yt) if yt else max(years_all)
        if yf > yt:
            return err("periode_invalide", "L'année de début dépasse l'année de fin.", 400)
        sel = [m for m in published if yf <= m["year"] <= yt]
        by_year = [{"year": y, "count": sum(1 for m in sel if m["year"] == y)} for y in range(yf, yt + 1)]
        fil, enc = {}, {}
        for m in sel:
            fil[m["filiere"]] = fil.get(m["filiere"], 0) + 1
            for e in m["encadrants"]:
                enc[e] = enc.get(e, 0) + 1
        order = lambda d, k: [{k: n, "count": c} for n, c in sorted(d.items(), key=lambda t: (-t[1], t[0]))]
        by_encadrant = order(enc, "encadrant")
        return jsonify({
            "period": {"year_from": yf, "year_to": yt},
            "totals": {"published": len(sel),
                       "to_review": sum(1 for m in memoires.values() if m["status"] == "a_verifier"),
                       "filieres": len(fil), "encadrants": len(by_encadrant)},
            "by_year": by_year, "by_filiere": order(fil, "filiere"), "by_encadrant": by_encadrant})

    @app.post("/api/admin/memoires/<int:mid>/publish")
    @require("personnel_administratif", "administrateur")
    def publish(mid):
        m = memoires.get(mid)
        if not m:
            return err("introuvable", "Mémoire introuvable.", 404)
        m["status"] = "publie"
        log("memoire_publie", f"memoire:{mid}")
        return jsonify({"id": mid, "status": "publie"})

    # --------------------------------------------------------- tâche 18
    @app.get("/api/admin/registrations")
    @require("administrateur")
    def list_registrations():
        return jsonify({"items": list(registrations.values())})

    @app.post("/api/admin/registrations/<int:rid>/validate")
    @require("administrateur")
    def validate(rid):
        r = registrations.get(rid)
        if not r:
            return err("introuvable", "Inscription introuvable ou déjà traitée.", 404)
        if not r["email_confirmed"]:
            log("inscription_validee", f"inscription:{rid}", "echec")
            return err("email_non_confirme", "L'adresse e-mail n'est pas confirmée.", 409)
        uid = counters["user"]; counters["user"] += 1
        users[uid] = {"id": uid, "name": r["name"], "email": r["email"], "roles": [r["profil"]],
                      "status": "actif", "password_hash": pwd_hash, "fails": 0, "last_login": None}
        del registrations[rid]
        log("inscription_validee", f"compte:{uid}")
        return make_response(jsonify({"account": public(users[uid])}), 201)

    @app.post("/api/admin/registrations/<int:rid>/refuse")
    @require("administrateur")
    def refuse(rid):
        if rid not in registrations:
            return err("introuvable", "Inscription introuvable ou déjà traitée.", 404)
        del registrations[rid]
        log("inscription_refusee", f"inscription:{rid}")
        return jsonify({"refused": rid})

    @app.get("/api/admin/accounts")
    @require("administrateur")
    def list_accounts():
        q = request.args.get("q", "").strip().lower()
        items = [public(u) for u in users.values() if not q or q in u["name"].lower() or q in u["email"].lower()]
        return jsonify({"items": items})

    def clean_roles(value):
        if not isinstance(value, list) or not value or not all(isinstance(r, str) for r in value):
            return None
        if any(r not in VALID_ROLES for r in value):
            return None
        return list(dict.fromkeys(value))

    @app.post("/api/admin/accounts")
    @require("administrateur")
    def create_account():
        b = request.get_json(silent=True) or {}
        name, email = str(b.get("name", "")).strip(), str(b.get("email", "")).strip()
        roles = clean_roles(b.get("roles", ["personnel_administratif"]))
        if not name or not EMAIL_RE.match(email) or roles is None:
            return err("donnees_invalides", "Nom, e-mail ou rôles invalides.", 400)
        if any(u["email"].lower() == email.lower() for u in users.values()):
            return err("email_deja_utilise", "Cette adresse e-mail est déjà utilisée.", 409)
        uid = counters["user"]; counters["user"] += 1
        users[uid] = {"id": uid, "name": name, "email": email, "roles": roles, "status": "actif",
                      "password_hash": pwd_hash, "fails": 0, "last_login": None}
        log("compte_cree", f"compte:{uid}")
        return make_response(jsonify({"account": public(users[uid]), "activation_link_sent": True}), 201)

    def target_or_404(uid):
        return users.get(uid)

    def protects_last_admin(target, new_roles):
        """Interdit de retirer le dernier administrateur actif ou de se retirer soi-même."""
        losing = "administrateur" in target["roles"] and (new_roles is None or "administrateur" not in new_roles)
        if not losing:
            return False
        if target["id"] == g.user["id"]:
            return True
        others = [u for u in users.values() if u["id"] != target["id"]
                  and "administrateur" in u["roles"] and u["status"] == "actif"]
        return not others

    @app.put("/api/admin/accounts/<int:uid>/roles")
    @require("administrateur")
    def set_roles(uid):
        t = target_or_404(uid)
        if not t:
            return err("introuvable", "Compte introuvable.", 404)
        roles = clean_roles((request.get_json(silent=True) or {}).get("roles"))
        if roles is None:
            return err("roles_invalides", "Au moins un rôle valide est requis.", 400)
        if protects_last_admin(t, roles):
            log("roles_modifies", f"compte:{uid}", "echec")
            return err("retrait_admin_interdit", "Retrait du rôle administrateur refusé.", 409)
        t["roles"] = roles
        log("roles_modifies", f"compte:{uid}")
        return jsonify({"account": public(t)})

    @app.post("/api/admin/accounts/<int:uid>/deactivate")
    @require("administrateur")
    def deactivate(uid):
        t = target_or_404(uid)
        if not t:
            return err("introuvable", "Compte introuvable.", 404)
        if protects_last_admin(t, None):
            log("compte_desactive", f"compte:{uid}", "echec")
            return err("operation_interdite", "Désactivation refusée pour ce compte.", 409)
        t["status"] = "desactive"
        log("compte_desactive", f"compte:{uid}")
        return jsonify({"account": public(t)})

    @app.delete("/api/admin/accounts/<int:uid>")
    @require("administrateur")
    def delete_account(uid):
        t = target_or_404(uid)
        if not t:
            return err("introuvable", "Compte introuvable.", 404)
        if protects_last_admin(t, None):
            log("compte_supprime", f"compte:{uid}", "echec")
            return err("operation_interdite", "Suppression refusée pour ce compte.", 409)
        del users[uid]
        log("compte_supprime", f"compte:{uid}")
        return jsonify({"deleted": uid})

    @app.get("/api/admin/audit-log")
    @require("administrateur")
    def audit_log():
        return jsonify({"items": list(reversed(audit))})

    return app
