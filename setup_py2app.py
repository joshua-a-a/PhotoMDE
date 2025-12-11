from pathlib import Path

from setuptools import setup

APP = ["PhotoMDE.py"]
DATA_FILES = []
ROOT = Path(__file__).parent
ICON_FILE = ROOT / "PhotoMDE.icns"

for asset_name in ["PhotoMDE.png", "splash.png"]:
    asset_path = ROOT / asset_name
    if asset_path.exists():
        DATA_FILES.append(str(asset_path))

COMMON_EXCLUDES = [
    "matplotlib",
    "scipy",
    "IPython",
    "jupyter",
    "notebook",
    "PIL.ImageQt",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "tkinter.test",
    "unittest",
    "test",
    "distutils",
    "pip",
]

PLIST = {
    "CFBundleName": "PhotoMDE",
    "CFBundleDisplayName": "PhotoMDE",
    "CFBundleShortVersionString": "1.0.0",
    "CFBundleVersion": "1.0.0",
    "CFBundleIdentifier": "com.MacMasters.PhotoMDE",
    "NSHighResolutionCapable": True,
    "LSMinimumSystemVersion": "10.13.0",
    "NSRequiresAquaSystemAppearance": False,
}

OPTIONS = {
    # Tk drives its own NSApplication; disabling argv emulation avoids menu clashes.
    "argv_emulation": False,
    "packages": ["photomde"],
    "includes": [
        "cmath",
        "tkinter",
        "PIL",
        "PIL._tkinter_finder",
        "jaraco.text",
        "jaraco.functools",
        "jaraco.context",
        "numpy",
        "pandas",
        "openpyxl",
    ],
    "excludes": COMMON_EXCLUDES,
    "plist": PLIST,
    "optimize": 0,
    "strip": False,
    # Bundle Python runtime so Finder launches don't depend on an activated venv.
    "semi_standalone": False,
}

if ICON_FILE.exists():
    OPTIONS["iconfile"] = str(ICON_FILE)
else:
    # py2app expects the key to be absent if there is no icon.
    OPTIONS.pop("iconfile", None)

setup(
    app=APP,
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
