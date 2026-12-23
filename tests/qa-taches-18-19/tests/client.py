"""Client HTTP minimal, identique pour l'API de référence (Flask test client) et le vrai backend (requests)."""
import sys
from dataclasses import dataclass, field

from . import config as C

sys.path.insert(0, str(C.ROOT))


@dataclass
class Resp:
    status: int
    data: object
    set_cookies: list = field(default_factory=list)
    elapsed_ms: float = 0.0

    @property
    def error_code(self):
        return (self.data or {}).get("error", {}).get("code") if isinstance(self.data, dict) else None


class ApiClient:
    def __init__(self, open_fn, set_cookie_fn=None):
        self._open = open_fn
        self.set_cookie = set_cookie_fn or (lambda name, value: None)

    def request(self, method, route, params=None, json=None, **fmt):
        path = C.ROUTES.get(route, route).format(**fmt)
        return self._open(method, path, params, json)

    def get(self, route, params=None, **fmt):
        return self.request("GET", route, params=params, **fmt)

    def post(self, route, json=None, **fmt):
        return self.request("POST", route, json=json, **fmt)

    def put(self, route, json=None, **fmt):
        return self.request("PUT", route, json=json, **fmt)

    def delete(self, route, **fmt):
        return self.request("DELETE", route, **fmt)

    def login(self, email, password=C.PASSWORD):
        return self.post("login", {"email": email, "password": password})


class Environment:
    """Une instance d'application par test (état isolé) ; chaque client a son propre jeu de cookies."""

    def __init__(self):
        self.remote = bool(C.BASE_URL)
        if not self.remote:
            from reference_api.app import create_app
            self.app = create_app(C.SEED)
        elif C.RESET_URL:
            import requests
            requests.post(C.RESET_URL, timeout=10).raise_for_status()

    def new_client(self):
        import time
        if self.remote:
            import requests
            session = requests.Session()

            def open_fn(method, path, params, json):
                t0 = time.perf_counter()
                r = session.request(method, C.BASE_URL.rstrip("/") + path, params=params, json=json, timeout=15)
                try:
                    data = r.json()
                except ValueError:
                    data = None
                cookies = r.raw.headers.getlist("Set-Cookie") if hasattr(r.raw.headers, "getlist") else []
                return Resp(r.status_code, data, cookies, (time.perf_counter() - t0) * 1000)
            return ApiClient(open_fn, lambda n, v: session.cookies.set(n, v))

        tc = self.app.test_client()

        def open_fn(method, path, params, json):
            t0 = time.perf_counter()
            r = tc.open(path, method=method, query_string=params, json=json)
            return Resp(r.status_code, r.get_json(silent=True), r.headers.getlist("Set-Cookie"),
                        (time.perf_counter() - t0) * 1000)
        return ApiClient(open_fn, lambda n, v: tc.set_cookie(n, v, domain="localhost"))

    def logged(self, key):
        c = self.new_client()
        r = c.login(C.user(key)["email"])
        assert r.status == 200, f"Connexion de test impossible pour '{key}' : {r.status} {r.data}"
        return c
