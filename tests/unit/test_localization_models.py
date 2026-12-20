import ast
import string
import tempfile
import unittest
from pathlib import Path
import numpy as np
from src.localization import CATALOGS,tr
from src.config import LANGUAGES,GESTURES,HANDS,ACTIONS
from src.camera import State
from src.models import verified_model,verify_all,ModelError,MANIFEST
from src.vision import label_patch,draw_label,color_lut
from src.paths import ROOT

class LocalizationTests(unittest.TestCase):
    def test_catalog_parity_and_placeholders(self):
        keys=set(CATALOGS["en"]);formatter=string.Formatter()
        for lang in LANGUAGES:
            self.assertEqual(set(CATALOGS[lang]),keys)
            for key in keys:
                self.assertTrue(CATALOGS[lang][key].strip())
                def placeholders(value):return {x[1] for x in formatter.parse(value) if x[1] is not None}
                self.assertEqual(placeholders(CATALOGS[lang][key]),placeholders(CATALOGS["en"][key]),(lang,key))
    def test_all_dynamic_keys(self):
        for lang in LANGUAGES:
            for key in [*("state."+x.value for x in State),*("hand."+x for x in (*HANDS,"UNKNOWN")),
                        *("gesture."+x for x in (*GESTURES,"UNKNOWN")),*("action."+x for x in ACTIONS)]:
                self.assertTrue(tr(lang,key))
    def test_static_key_references(self):
        keys=set(CATALOGS["en"])
        prefixes={k.split(".")[0] for k in keys}
        for path in (*((ROOT/"src").glob("*.py")), *((ROOT/"tools").glob("*.py")), ROOT/"main.py"):
            if path.name=="localization.py":continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node,ast.Constant) and isinstance(node.value,str) and "." in node.value:
                    value=node.value
                    if value.split(".")[0] in prefixes and value.replace(".","").replace("_","").isalnum() and not value.endswith(".") and value not in ("app.ico","config.json","config.json.previous","config.txt","driver.py","driver.log","install.log"):
                        self.assertIn(value,keys,(path.name,node.lineno))
    def test_no_hardcoded_visible_ui_strings(self):
        tree=ast.parse((ROOT/"src"/"ui.py").read_text())
        method_names={"setText","setTitle","setWindowTitle","setPlaceholderText","setToolTip","setSuffix","addItem","setItemText"}
        widget_names={"QLabel","QPushButton","QCheckBox","QAction","QListWidgetItem"}
        for n in ast.walk(tree):
            if not isinstance(n,ast.Call):continue
            if (isinstance(n.func,ast.Attribute) and n.func.attr in method_names or isinstance(n.func,ast.Name) and n.func.id in widget_names):
                for arg in n.args[:1]:
                    if isinstance(arg,ast.Constant) and isinstance(arg.value,str) and arg.value:
                        self.assertFalse(any(c.isalpha() for c in arg.value),(n.lineno,arg.value))
    def test_translation_keeps_runtime_state(self):
        state=State.RUNNING
        self.assertEqual([tr(lang,"state."+state.value) for lang in LANGUAGES],["Running","Працює","Работает","Em execução","Spuštěno","En marche"])
        self.assertEqual(state,State.RUNNING)
    def test_unicode_font_patches(self):
        for lang in LANGUAGES:
            patch=label_patch(tr(lang,"hand.LEFT"),24,(255,255,255))
            self.assertEqual(patch.ndim,3);self.assertTrue((patch!=patch[0,0]).any())
        frame=np.zeros((80,200,3),np.uint8)
        draw_label(frame,"Ліва рука",190,-10,24,(255,255,255));self.assertTrue(frame.any())
    def test_lut_cache_negative_brightness(self):
        lut=color_lut(1,1,-20)
        self.assertEqual(int(lut[0]),0);self.assertEqual(int(lut[10]),0);self.assertEqual(int(lut[40]),20)
        self.assertIs(lut,color_lut(1,1,-20))

class ModelTests(unittest.TestCase):
    def test_packaged_hashes(self):self.assertEqual(set(verify_all()),set(MANIFEST))
    def test_invalid_large_model_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"hand_landmarker.task";p.write_bytes(b"x"*200000)
            with self.assertRaises(ModelError):verified_model(p.name,d,download=False)
    def test_repair_uses_verified_download_only(self):
        import io
        from unittest.mock import patch
        name="face_detector.tflite";original=verified_model(name)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/name;p.write_bytes(b"bad")
            with patch("src.models.urllib.request.urlopen",return_value=io.BytesIO(b"wrong")):
                with self.assertRaises(ModelError):verified_model(name,d)
            self.assertEqual(p.read_bytes(),b"bad")
            with patch("src.models.urllib.request.urlopen",return_value=io.BytesIO(original)):
                self.assertEqual(verified_model(name,d),original)
            self.assertEqual(p.read_bytes(),original);self.assertFalse(list(Path(d).glob("*.download")))
