import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from src.actions import parse_keys,serialize_keys,unicode_units,normalized_url,registered_script,ActionError,WindowsInput,ActionWorker

class ActionTests(unittest.TestCase):
    def test_special_keys(self):
        cases={"+":("plus",),"ctrl++":("ctrl","plus"),"Ctrl+Enter":("ctrl","enter"),"lctrl+num_enter":("lctrl","num_enter"),
               "ralt+num_add":("ralt","num_add"),"shift+tab":("shift","tab"),"ctrl+esc":("ctrl","esc"),
               "delete":("delete",),"backspace":("backspace",),"win+f12":("win","f12")}
        for source,target in cases.items():
            with self.subTest(source=source):
                self.assertEqual(parse_keys(source),target);self.assertEqual(parse_keys(serialize_keys(target)),target)
    def test_invalid_keys(self):
        for bad in ("","Ctrl+not_a_key","a+b+c+d"):
            with self.assertRaises(ActionError):parse_keys(bad)
    def test_unicode(self):
        text="Привіт, мир! Português 🔑"
        raw=b"".join(u.to_bytes(2,"little") for u in unicode_units(text))
        self.assertEqual(raw.decode("utf-16-le"),text)
    def test_native_unicode_dispatch_mock(self):
        sender=WindowsInput.__new__(WindowsInput);sender.foreground=lambda:100;sender._send=Mock()
        text="Яїé😀"
        self.assertTrue(sender.text(text,lambda:False))
        calls=[c.args for c in sender._send.call_args_list]
        self.assertEqual(calls,[(0,u,f) for u in unicode_units(text) for f in (4,6)])
    def test_unicode_cancelled(self):
        sender=WindowsInput.__new__(WindowsInput);sender.foreground=lambda:100;sender._send=Mock()
        self.assertFalse(sender.text("test",lambda:True));sender._send.assert_not_called()
    def test_key_release_on_error_mock(self):
        sender=WindowsInput.__new__(WindowsInput);sender.foreground=lambda:1;sender.user=Mock()
        sender.user.MapVirtualKeyW.side_effect=lambda vk,_:0xe01d if vk==0xa3 else 0x1e
        calls=[]
        def send(vk,scan,flags):
            calls.append((vk,scan,flags))
            if vk==0x41 and flags==0:raise ActionError("error.input")
        sender._send=send
        with self.assertRaises(ActionError):sender.hotkey(("rctrl","a"),lambda:False)
        self.assertEqual(calls[-1],(0xa3,0x1d,3))
    def test_layout_plus_mock(self):
        sender=WindowsInput.__new__(WindowsInput);sender.foreground=lambda:1;sender.user=Mock()
        sender.user.VkKeyScanExW.return_value=0x1bb;sender.user.MapVirtualKeyW.return_value=0x0d
        sender._send=Mock()
        self.assertTrue(sender.hotkey(("plus",),lambda:False))
        self.assertEqual([c.args[0] for c in sender._send.call_args_list],[0x10,0xbb,0xbb,0x10])
    def test_url(self):
        self.assertEqual(normalized_url("example.com"),"https://example.com")
        self.assertEqual(normalized_url("mailto:test@example.com"),"mailto:test@example.com")
        for bad in ("https://","https://[","https://example.com\nabc"):
            with self.assertRaises(ActionError):normalized_url(bad)
    def test_script_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"тест script.cmd";p.write_text("@echo off")
            scripts=[{"name":"test","path":str(p)}]
            self.assertEqual(registered_script("test",scripts),p.resolve())
            with self.assertRaises(ActionError):registered_script(str(p),[])
            p.unlink()
            with self.assertRaises(ActionError):registered_script("test",scripts)
    def test_action_worker_cancelled_queued(self):
        import threading
        entered=threading.Event();release=threading.Event();reported=[];calls=[]
        def executor(binding,scripts,cancel):
            calls.append(binding["target"]);entered.set();release.wait(1);return not cancel()
        worker=ActionWorker(lambda k,a:reported.append(k),executor)
        try:
            worker.submit("LEFT:FIST",{"target":"first","action":"key"},[]);self.assertTrue(entered.wait(1))
            worker.submit("LEFT:FIST",{"target":"second","action":"key"},[])
            worker.cancel();release.set();time.sleep(.12)
            self.assertEqual(calls,["first"]);self.assertEqual(reported,[])
        finally:
            release.set();worker.close();worker.thread.join(1)
