import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from tools.driver import register,unregister
class DriverTests(unittest.TestCase):
    def setUp(self):
        self.entries=[(Path("reg32"),Path("a.dll")),(Path("reg64"),Path("b.dll"))]
    def test_install_success_mock(self):
        run=Mock(return_value=SimpleNamespace(returncode=0));self.assertEqual(register(self.entries,run,lambda _:None),0)
        self.assertEqual(run.call_count,2);self.assertIn("/i:UnityCaptureName=Streamer Camera Control",run.call_args.args[0])
    def test_partial_install_rollback_mock(self):
        run=Mock(side_effect=[SimpleNamespace(returncode=n) for n in (0,1,0,0)])
        self.assertEqual(register(self.entries,run,lambda _:None),1)
        self.assertEqual(run.call_count,4);self.assertEqual([x.args[0][-1] for x in run.call_args_list],["a.dll","b.dll","b.dll","a.dll"])
    def test_uninstall_reports_failure_and_continues(self):
        run=Mock(side_effect=[OSError("test"),SimpleNamespace(returncode=0)])
        self.assertEqual(unregister(self.entries,run,lambda _:None),1);self.assertEqual(run.call_count,2)


class SetupTests(unittest.TestCase):
    def test_driver_and_virtual_package_are_automatic(self):
        from unittest.mock import patch
        from tools import install
        with tempfile.TemporaryDirectory() as env, patch.object(install, "VENV", Path(env)), \
                patch("tools.uninstall.register"), patch.object(install, "supported", return_value=True), \
                patch.object(install, "reusable", return_value=True), \
                patch.object(install, "require_files"), patch.object(install, "clean_legacy_logs"), \
                patch.object(install, "call") as call, patch("builtins.input",side_effect=AssertionError):
            self.assertEqual(install.main(),0)
        commands = [c.args[0] for c in call.call_args_list]
        packages = next(c for c in commands if "-r" in c)
        manifest = packages[packages.index("-r")+1]
        self.assertIn("pyvirtualcam==",manifest.read_text(encoding="utf-8"))
        self.assertIn([install.PYTHON,install.ROOT/"tools"/"driver.py","install"],commands)
        self.assertTrue(any("--virtual" in c for c in commands))
        self.assertEqual(commands[-1],["cscript.exe","//Nologo",install.ROOT/"START.vbs","/shortcut",install.__version__])

    def test_already_registered_skips_elevation(self):
        from unittest.mock import patch
        from tools import driver
        windows = SimpleNamespace(name="nt",environ={"SystemRoot":"Windows"})
        with patch.object(driver,"os",windows), patch.object(driver,"files",return_value=[("reg","driver")]), \
                patch.object(driver,"registered",return_value=True), patch.object(driver,"elevate") as elevate:
            self.assertEqual(driver.main(["install"]),0)
            elevate.assert_not_called()

    def test_shortcut_targets_and_release_version(self):
        from src import __version__
        from tools import install
        vbs = (install.ROOT / "START.vbs").read_text(encoding="utf-16")
        batch = (install.ROOT / "INSTALL.bat").read_text()
        self.assertRegex(__version__,r"^\d+\.\d+\.\d+$")
        self.assertIn('findstr /b "__version__"', batch)
        self.assertIn('shell.SpecialFolders("Desktop")', vbs)
        self.assertIn("SaveLauncher folder, WScript.Arguments(1)",vbs)
        self.assertIn("SaveLauncher desktop, WScript.Arguments(1)",vbs)
        for setting in ('link.TargetPath = pythonw','link.WorkingDirectory = folder',
                        'link.Arguments = Chr(34) & app & Chr(34)','link.IconLocation = iconPath'):
            self.assertIn(setting,vbs)
        self.assertTrue((install.ROOT / "assets/app.ico").is_file())


class UninstallTests(unittest.TestCase):
    def setUp(self):
        import shutil
        from tools import uninstall
        self.u = uninstall
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "Camera č (Мои файлы) & Test"
        self.root.mkdir()
        for name in (*uninstall.PROGRAM, *uninstall.SUPPORT, "config.json",
                     *("assets/models/" + model for model in uninstall.MODELS),
                     *("assets/virtual_camera/" + dll for _, dll, _ in uninstall.driver.DLLS)):
            dest = self.root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(uninstall.ROOT / name, dest)
        self.env = self.root / ".venv"
        self.env.mkdir()
        (self.env / "pyvenv.cfg").write_text(uninstall.OWNER + "\n")

    def cleanup(self, keep=False, shared=None, code=0):
        with patch.object(self.u.driver, "main", return_value=code), \
                patch.object(self.u.driver, "registration_state",
                             side_effect=lambda dll: "shared" if dll.name == shared else "absent"), \
                patch.object(self.u, "remove_registry") as registry, \
                patch.object(self.u.subprocess, "run") as run:
            progress = Mock()
            self.u.cleanup(self.root, keep, progress)
            registry.assert_called_once_with(self.root)
            self.assertEqual(progress.call_count, 3)
            self.assertEqual(run.call_args.args[0][-2:], [str(self.root / "START.vbs"), "/remove-shortcuts"])

    def test_complete_uninstall_and_temporary_files(self):
        for name in ("config.json.previous", "config.json.corrupt-20251230-235959-111111.bak",
                     "config.json.12345678.tmp", "assets/models/hand_landmarker.task.12345678.download",
                     "logs/crash.log.1", "src/__pycache__/ui.cpython-312.pyc"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.cleanup()
        self.assertFalse(self.root.exists())

    def test_keep_personal_files_and_shared_components(self):
        shared = self.u.driver.DLLS[0][1]
        cfg = self.env / "pyvenv.cfg"
        cfg.write_text("home = shared")
        for name in ("config.json.previous", "export.txt", "script.cmd", "src/own.py", "OBS Studio.exe"):
            (self.root / name).touch()
        self.cleanup(True, shared)
        for name in ("config.json", "config.json.previous", "export.txt", "script.cmd",
                     "src/own.py", "OBS Studio.exe", "assets/virtual_camera/" + shared):
            self.assertTrue((self.root / name).is_file(), name)
        self.assertTrue(cfg.is_file())
        self.assertFalse((self.root / "main.py").exists())

    def test_busy_or_failed_driver_stops_removal(self):
        lock = self.u.InstanceLock(self.root / ".instance.lock")
        self.assertTrue(lock.acquire())
        try:
            with self.assertRaises(RuntimeError):
                self.cleanup()
        finally:
            lock.close()
        with self.assertRaises(RuntimeError):
            self.cleanup(code=1)
        self.assertTrue((self.root / "main.py").exists())
        self.assertTrue((self.root / "config.json").exists())

    def test_linked_environment_is_not_followed(self):
        import shutil
        shutil.rmtree(self.env)
        external = self.root.parent / "other"
        external.mkdir()
        (external / "pyvenv.cfg").write_text(self.u.OWNER)
        try:
            self.env.symlink_to(external, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks not available")
        self.cleanup()
        self.assertTrue((external / "pyvenv.cfg").exists())

    def test_cancel_before_changes(self):
        windows = SimpleNamespace(name="nt", chdir=Mock())
        with patch.object(self.u, "os", windows), patch.object(self.u.sys, "prefix", self.u.sys.base_prefix), \
                patch.object(self.u, "cleanup") as cleanup, patch.object(self.u, "message", side_effect=[7, 6, 2]):
            self.assertEqual(self.u.main(), 0)
            self.assertEqual(self.u.main(), 0)
            cleanup.assert_not_called()

    def test_driver_removal_only_for_owned_view(self):
        driver = self.u.driver
        entries = [("reg32", "own"), ("reg64", "foreign")]
        windows = SimpleNamespace(name="nt", environ={"SystemRoot": "Windows"})
        with patch.object(driver, "os", windows), patch.object(driver, "files", return_value=entries), \
                patch.object(driver, "registered", side_effect=[True, False, False]), \
                patch.object(driver, "ctypes") as ct, patch.object(driver, "unregister", return_value=0) as remove:
            ct.windll.shell32.IsUserAnAdmin.return_value = True
            self.assertEqual(driver.main(["uninstall"]), 0)
            remove.assert_called_once_with([entries[0]])

    def test_per_user_registration_and_foreign_autostart(self):
        import sys
        registry = unittest.mock.MagicMock()
        registry.KEY_READ = 1
        registry.KEY_SET_VALUE = 2
        registry.QueryValueEx.side_effect = [("another program", 1), (str(self.root), 1)]
        with patch.dict(sys.modules, {"winreg": registry}):
            self.u.register(self.root)
            values = {c.args[1]: c.args[-1] for c in registry.SetValueEx.call_args_list}
            self.assertIn('"' + str(self.root / "tools/uninstall.py") + '"', values["UninstallString"])
            self.assertEqual(values["DisplayVersion"], self.u.__version__)
            self.u.remove_registry(self.root)
            registry.DeleteValue.assert_not_called()
            registry.DeleteKey.assert_called_once_with(registry.HKEY_CURRENT_USER, self.u.app_key(self.root))

    def test_driver_ownership_requires_matching_name_path_and_registry_view(self):
        import sys
        registry = unittest.mock.MagicMock()
        registry.KEY_READ = 1
        registry.KEY_WOW64_32KEY = 2
        registry.KEY_WOW64_64KEY = 4
        registry.QueryInfoKey.return_value = (1, 0, 0)
        registry.EnumKey.return_value = "device"
        for (_, name, _), view in zip(self.u.driver.DLLS, (2, 4)):
            dll = self.root / "assets/virtual_camera" / name
            for device, server, expected in (
                (self.u.APP, dll, "owned"), ("Other Camera", dll, "shared"),
                (self.u.APP, self.u.ROOT / "assets/virtual_camera" / name, "absent"),
                ("OBS Virtual Camera", self.root / "obs.dll", "absent")
            ):
                with self.subTest(view=view, name=device, path=server), patch.dict(sys.modules, {"winreg": registry}):
                    registry.QueryValueEx.side_effect = [("clsid", 1), (device, 1), (f'"{server}"', 1)]
                    self.assertEqual(self.u.driver.registration_state(dll), expected)
                    self.assertEqual(registry.OpenKey.call_args.args[-1], 1 | view)

    def test_removal_of_own_autostart_command(self):
        import sys
        registry = unittest.mock.MagicMock()
        registry.KEY_READ = 1
        registry.KEY_SET_VALUE = 2
        command = self.u.subprocess.list2cmdline([
            str(self.root / ".venv/Scripts/pythonw.exe"), str(self.root / "main.py")])
        registry.QueryValueEx.side_effect = [(command, 1), (str(self.root.parent), 1)]
        with patch.dict(sys.modules, {"winreg": registry}):
            self.u.remove_registry(self.root)
        self.assertEqual(registry.DeleteValue.call_args.args[1], self.u.RUN_NAME)
        registry.DeleteKey.assert_not_called()
