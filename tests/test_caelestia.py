"""The installer of the Caelestia tab, on a made-up shell: python3 -m unittest tests/test_caelestia.py"""
import importlib.util, os, subprocess, sys, tempfile, unittest
from pathlib import Path
SCRIPT = Path(__file__).resolve().parents[1] / "caelestia/install.py"
spec = importlib.util.spec_from_file_location("install", SCRIPT)
tab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tab)
PANEL = "Item {\n" + tab.CHANGES[0][0] + "}\nItem {\n" + tab.CHANGES[1][0] + "}\n"


@unittest.skipIf(sys.platform == "win32", "Caelestia is Linux only")
class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = self.t = Path(self.tmp.name)
        self.stock, self.copy = t / "xdg/quickshell/caelestia", t / "home/.config/quickshell/caelestia"
        (self.stock / "modules/dashboard").mkdir(parents=True)
        (self.stock / "services").mkdir()
        (self.stock / "shell.qml").write_text("ShellRoot {}\n")
        (self.stock / tab.PANEL).write_text(PANEL)
        (t / "home").mkdir()
        (t / "bin").mkdir()
        for n in ("systemctl", "notify-send"):
            (t / "bin" / n).write_text(f'#!/bin/sh\necho "{n} $*" >> "{t}/calls"\n')
            (t / "bin" / n).chmod(0o755)
        self.env = {"HOME": str(t / "home"), "PATH": f"{t}/bin:/usr/bin:/bin", "XDG_CONFIG_DIRS": str(t / "xdg"), "DRIFT_PACMAN_LOCK": str(t / "lock")}

    def run_it(self, *args, script=SCRIPT):
        return subprocess.run([sys.executable, str(script), *args], env=self.env, capture_output=True, text=True, timeout=30)

    def test_in_and_out(self):
        self.assertEqual(self.run_it().returncode, 0)
        panel = (self.copy / tab.PANEL).read_text()
        self.assertIn('text: "Screen time"', panel)
        self.assertNotIn("eather", panel)
        for f in ("services/ScreenTime.qml", "modules/dashboard/ScreenTimeTab.qml", "modules/dashboard/ScreenTimeLoader.qml", "shell.qml"):
            self.assertTrue((self.copy / f).is_file(), f)
        self.assertEqual((self.stock / tab.PANEL).read_text(), PANEL)      # the shell itself stays as it was
        self.assertEqual(self.run_it("--remove").returncode, 0)
        self.assertFalse(self.copy.exists())
        self.assertEqual([p for p in (self.t / "home").rglob("*") if p.is_file()], [])

    def test_renewed_only_after_an_update(self):
        self.run_it()
        kept = self.t / "home/.local/share/drift/caelestia/install.py"      # what the service runs
        before = self.copy.stat().st_ino
        self.assertEqual(self.run_it("--renew", script=kept).returncode, 0)
        self.assertEqual(self.copy.stat().st_ino, before)
        (self.stock / "shell.qml").write_text("ShellRoot { /* new version */ }\n")
        self.assertEqual(self.run_it("--renew", script=kept).returncode, 0)
        self.assertIn("new version", (self.copy / "shell.qml").read_text())
        self.assertIn("Screen time", (self.copy / tab.PANEL).read_text())

    def test_normal_shell_when_it_no_longer_fits(self):
        self.run_it()
        for change in (lambda: (self.stock / tab.PANEL).write_text("Item {}\n"), lambda: (self.stock / "services/ScreenTime.qml").write_text("")):
            change()
            r = self.run_it("--renew")
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(self.copy.exists())
            self.assertIn("notify-send", (self.t / "calls").read_text())
            (self.stock / tab.PANEL).write_text(PANEL)
            self.assertEqual(sorted(p.name for p in self.copy.parent.iterdir()), [])

    def test_someone_elses_copy_is_left_alone(self):
        self.copy.mkdir(parents=True)
        (self.copy / "shell.qml").write_text("mine")
        self.assertNotEqual(self.run_it().returncode, 0)
        self.run_it("--remove")
        self.assertEqual((self.copy / "shell.qml").read_text(), "mine")

    def test_waits_for_a_running_update(self):
        (self.t / "lock").touch()
        p = subprocess.Popen([sys.executable, str(SCRIPT)], env=self.env, stdout=subprocess.DEVNULL)
        with self.assertRaises(subprocess.TimeoutExpired):
            p.wait(1.5)
        self.assertFalse(self.copy.exists())
        (self.t / "lock").unlink()
        self.assertEqual(p.wait(10), 0)
        self.assertTrue(self.copy.exists())


if __name__ == "__main__":
    unittest.main()
