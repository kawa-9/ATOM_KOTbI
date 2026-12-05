import unittest
import tempfile
import sqlite3
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
import main

class TestProfiles(unittest.TestCase):
    def test_create_update_and_separate_profiles(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(main, "DB", Path(folder)/"test.db"):
            client = TestClient(main.app)
            self.assertTrue(client.get("/health").json()["ok"])
            data = {"device_id": str(uuid4()), "name": "Ира", "weight": "60,5"}
            self.assertTrue(client.post("/register", json=data).json()["saved"])
            data.update(name="Ирина", weight="61")
            self.assertEqual(client.post("/register", json=data).status_code, 200)
            client.post("/register", json={"device_id":str(uuid4()), "name":"Вадим"})
            db = sqlite3.connect(main.DB)
            self.assertEqual(db.execute("SELECT count(*) FROM profiles").fetchone()[0],2)
            self.assertEqual(db.execute("SELECT name,weight FROM profiles WHERE device_id=?",
                (data["device_id"],)).fetchone(),("Ирина","61"))
            db.close()
