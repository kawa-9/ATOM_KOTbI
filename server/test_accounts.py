import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import main

class Accounts(unittest.TestCase):
    def test_clients(self):
        with tempfile.TemporaryDirectory() as folder, patch("accounts.DB",Path(folder)/"test.db"):
            mobile = TestClient(main.app)
            desktop = TestClient(main.app)
            data = dict(login="Vadim_22",password="Example123")
            user = mobile.post("/auth/register",json=data)
            self.assertEqual(user.status_code,201)
            data["login"]="vadim_22"
            self.assertEqual(desktop.post("/auth/login",json=data).json()["id"],user.json()["id"])
            self.assertEqual(desktop.post("/auth/register",json=data).status_code,409)
            data["password"]="bad_password"
            self.assertEqual(mobile.post("/auth/login",json=data).status_code,401)
            data["login"]="Вадим"
            self.assertEqual(desktop.post("/auth/register",json=data).status_code,422)
