from PyInstaller.__main__ import run

run(["smartmic/main.py", "--name=SmartMic", "--windowed", "--onefile", "--clean", "--noconfirm", "--collect-submodules=smartmic"])
