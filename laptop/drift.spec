# PyInstaller: one Windows program with everything inside
from PyInstaller.utils.hooks import collect_all
datas, binaries, hidden = collect_all("winrt")
a = Analysis(["drift/__main__.py"], pathex=["."], datas=datas + [("../web", "web")], binaries=binaries, hiddenimports=hidden, excludes=["tkinter", "gi"])
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, name="Drift", console=False, icon="drift.ico", upx=False)
