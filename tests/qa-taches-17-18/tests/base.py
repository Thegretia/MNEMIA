import unittest

from .client import Environment


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.env = Environment()
        self.anon = self.env.new_client()

    def as_(self, key):
        return self.env.logged(key)

    def assertStatus(self, resp, expected, msg=""):
        expected = expected if isinstance(expected, (tuple, list, set)) else (expected,)
        self.assertIn(resp.status, expected, f"{msg} -> HTTP {resp.status}, corps : {resp.data}")

    def account_by_email(self, client, email):
        items = client.get("accounts").data["items"]
        return next((a for a in items if a["email"].lower() == email.lower()), None)
