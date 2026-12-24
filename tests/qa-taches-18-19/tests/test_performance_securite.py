"""Performance et sécurité transverses pour les tâches 17 et 18."""
import statistics

from .base import ApiTestCase
from . import config as C


def p95(values):
    return sorted(values)[max(0, int(len(values) * 0.95) - 1)]


class Performance(ApiTestCase):
    def _measure(self, client, route):
        times = [client.get(route).elapsed_ms for _ in range(C.PERF_RUNS)]
        return p95(times), statistics.median(times)

    def test_TC_17_40_temps_de_reponse_statistiques(self):
        p, med = self._measure(self.as_("staff"), "stats")
        self.assertLessEqual(p, C.PERF_P95_MS, f"p95={p:.0f} ms (médiane {med:.0f} ms) > seuil {C.PERF_P95_MS} ms")

    def test_TC_18_40_temps_de_reponse_liste_des_comptes(self):
        p, med = self._measure(self.as_("admin"), "accounts")
        self.assertLessEqual(p, C.PERF_P95_MS, f"p95={p:.0f} ms (médiane {med:.0f} ms) > seuil {C.PERF_P95_MS} ms")


class SecuriteCookie(ApiTestCase):
    def test_TC_18_41_cookie_de_session_httponly_samesite_secure(self):
        r = self.env.new_client().login(C.user("admin")["email"])
        cookie = next((c for c in r.set_cookies if c.startswith(C.AUTH_COOKIE + "=")), None)
        self.assertIsNotNone(cookie, "Cookie d'authentification absent")
        low = cookie.lower()
        self.assertIn("httponly", low)
        self.assertIn("samesite=", low)
        if C.EXPECT_SECURE_COOKIE:
            self.assertIn("secure", low)

    def test_TC_18_42_jetons_falsifies_ou_sans_signature_refuses(self):
        try:
            import jwt
        except ImportError:
            self.skipTest("PyJWT non installé")
        forged = [
            jwt.encode({"sub": str(C.user("admin")["id"])}, "mauvaise-cle", algorithm="HS256"),
            jwt.encode({"sub": str(C.user("admin")["id"])}, None, algorithm="none"),
            "n.importe.quoi",
        ]
        for token in forged:
            c = self.env.new_client()
            c.set_cookie(C.AUTH_COOKIE, token)
            self.assertStatus(c.get("accounts"), 401, f"jeton {token[:20]}...")
