import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.config import ConfigStore,normalize,DEFAULT,InstanceLock

class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"config.json"
        self.store=ConfigStore(self.path)
    def tearDown(self):self.temp.cleanup()
    def test_default_independent(self):
        one=normalize({});two=normalize({});one["bindings"]["LEFT:FIST"]["target"]="test"
        self.assertEqual(two["bindings"]["LEFT:FIST"]["target"],"");self.assertFalse(DEFAULT["bindings"])
    def test_migration_preserves_user_values(self):
        raw={"camera_index":5,"camera_resolution":"1920x1080","language":"ru","capture_size":"large",
             "gesture_hold_seconds":.7,"scripts":[{"name":"x","path":r"C:\Test Folder\тест.cmd"}],
             "bindings":{"LEFT:FOUR":{"action":"script","target":r"C:\Test Folder\тест.cmd","hold_seconds":1.1}},"extension":{"value":[1,2]}}
        self.path.write_text(json.dumps(raw,ensure_ascii=False),encoding="utf-8")
        migrated=self.store.load()
        for k in ("camera_index","camera_resolution","language","scripts","extension"):self.assertEqual(migrated[k],raw[k])
        self.assertEqual(migrated["bindings"]["LEFT:FOUR"],raw["bindings"]["LEFT:FOUR"])
        self.assertEqual(migrated["bindings"]["RIGHT:FIST"]["hold_seconds"],.7)
        backup=list(self.path.parent.glob("*.migration-*.bak"));self.assertEqual(len(backup),1)
        self.assertEqual(json.loads(backup[0].read_text()),raw)
        self.store.save(migrated);self.assertEqual(self.store.load(),migrated)
    def test_invalid_nested_values(self):
        config=normalize({"camera_index":"bad","camera_fps":-12,"gamma":"nan","brightness":"Infinity","language":["invalid"],
                          "bindings":{"LEFT:FIST":None,"RIGHT:FIST":{"action":[],"target":123,"hold_seconds":"bad"}},
                          "scripts":[17,None,{"path":"bad.txt"},{"path":"x.cmd"},{"path":"X.CMD"}],"virtual_camera_enabled":"false"})
        self.assertEqual(config["camera_index"],0);self.assertEqual(config["camera_fps"],5)
        self.assertEqual(config["gamma"],DEFAULT["gamma"]);self.assertEqual(config["language"],"en")
        self.assertEqual(config["bindings"]["LEFT:FIST"]["action"],"none")
        self.assertEqual(config["bindings"]["RIGHT:FIST"]["target"],"");self.assertEqual(len(config["scripts"]),1)
        self.assertFalse(config["virtual_camera_enabled"])
    def test_corruption_recovery_previous(self):
        a=normalize({"language":"ru"});b=normalize({"language":"pt"})
        self.store.save(a);self.store.save(b);self.path.write_bytes(b"not-json")
        self.assertEqual(self.store.load()["language"],"ru");self.assertTrue(list(self.path.parent.glob("*.corrupt-*.bak")))
    def test_corruption_without_previous(self):
        self.path.write_text("[]");self.assertEqual(self.store.load()["language"],"en")
    def test_atomic_save_failure_preserves_current(self):
        old=normalize({"language":"uk"});self.store.save(old);before=self.path.read_bytes()
        with patch("src.config.os.replace",side_effect=OSError("test")):
            with self.assertRaises(OSError):self.store.save(normalize({"language":"pt"}))
        self.assertEqual(self.path.read_bytes(),before);self.assertFalse(list(self.path.parent.glob("*.tmp")))
    def test_legacy_resolution(self):
        self.assertEqual(normalize({"capture_size":"large"})["camera_resolution"],"1920x1080")
    def test_czech_language_supported(self):
        self.assertEqual(normalize({"language":"cs"})["language"],"cs")
    def test_nonfinite_extension(self):
        config=normalize({"unknown":float("nan"),"nested":[float("inf")]});self.store.save(config)
        self.assertIsNone(self.store.load()["unknown"])
    def test_instance_lock(self):
        a=InstanceLock(self.path.parent/"lock");b=InstanceLock(self.path.parent/"lock")
        try:
            self.assertTrue(a.acquire());self.assertFalse(b.acquire());a.close();self.assertTrue(b.acquire())
        finally:a.close();b.close()
