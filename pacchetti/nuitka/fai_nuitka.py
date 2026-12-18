"""Windows: compila tk-tv con Nuitka in una cartella (compilato/tk-tv/tk-tv.exe), base del pacchetto per lo Store.

    python -m pip install nuitka "pyside6-essentials==6.12.*" python-vlc certifi
    python pacchetti/nuitka/fai_nuitka.py
"""
import datetime
import fnmatch
import glob
import hashlib
import importlib.metadata as m
import os
import re
import shutil
import ssl
import subprocess
import sys
import sysconfig
import urllib.request
import zipfile

import certifi  # noqa: F401 - se manca una libreria ci si ferma qui
import PySide6

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FUORI = os.path.join(ROOT, "compilato")
v = re.search(r'VERSION = "(.+)"', open(os.path.join(ROOT, "tktv", "__init__.py"), encoding="utf-8").read())[1]
shutil.rmtree(FUORI, ignore_errors=True)
subprocess.run([
    sys.executable, "-m", "nuitka", "--standalone", "--msvc=latest", "--assume-yes-for-downloads",
    "--enable-plugin=pyside6", "--include-package=tktv",
    "--include-module=vlc",
    # niente installazione, disinstallazione e parti per Linux e Mac (tk_linux lo importa updater.py): nello Store ci pensa Windows
    *(f"--nofollow-import-to=tktv.{x}" for x in ("zipsetup", "uninstall", "tk_linux_qt", "macfs")),
    "--include-data-files=assets/tk-tv.ico=assets/tk-tv.ico", "--include-data-files=assets/tk-tv.png=assets/tk-tv.png",
    "--include-data-files=assets/tecnikgeek-logo.png=assets/tecnikgeek-logo.png",
    "--windows-console-mode=disable", "--windows-icon-from-ico=assets/tk-tv.ico",
    "--company-name=TecnikGeek", "--product-name=tk-tv", "--file-description=tk-tv",
    "--copyright=Copyright (C) 2026 Pietro De Filippis (TecnikGeek), AGPL-3.0",
    f"--file-version={v}.0", f"--product-version={v}.0",
    "--output-filename=tk-tv.exe", f"--output-dir={FUORI}", "run.py"], check=True, cwd=ROOT)
d = os.path.join(FUORI, "tk-tv")
os.rename(os.path.join(FUORI, "run.dist"), d)
shutil.rmtree(os.path.join(FUORI, "run.build"), ignore_errors=True)
for c in ("it", "fr", "es", "ru", "zh_CN"):  # testi delle finestre standard di Qt
    shutil.copy(os.path.join(os.path.dirname(PySide6.__file__), "translations", f"qtbase_{c}.qm"), os.path.join(d, "assets"))

# --- libVLC ufficiale di VideoLAN, controllata con l'impronta, con gli stessi plugin del pacchetto scaricabile dal sito
ps1 = open(os.path.join(ROOT, "installer", "build.ps1"), encoding="utf-8-sig").read()  # versione, impronta ed elenco stanno lì
vlc_ver, vlc_sha = re.search(r"\$vlcVer = '(.+?)'", ps1)[1], re.search(r"\$vlcSha = '(.+?)'", ps1)[1]
tieni = re.search(r"\$keep = @'\r?\n(.+?)\r?\n'@", ps1, re.S)[1].split()
zip_vlc = os.path.join(ROOT, "vendor", "vlc.zip")
if not os.path.isfile(zip_vlc):
    os.makedirs(os.path.dirname(zip_vlc), exist_ok=True)
    url = f"https://get.videolan.org/vlc/{vlc_ver}/win64/vlc-{vlc_ver}-win64.zip"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=300) as da:
        with open(zip_vlc, "wb") as a:
            shutil.copyfileobj(da, a)
with open(zip_vlc, "rb") as fh:
    assert hashlib.file_digest(fh, "sha256").hexdigest() == vlc_sha, "vendor/vlc.zip non è lo ZIP ufficiale di VLC"
estratto = os.path.join(FUORI, "vlc-ufficiale")
with zipfile.ZipFile(zip_vlc) as z:
    z.extractall(estratto)
fonte, vlc = os.path.join(estratto, f"vlc-{vlc_ver}"), os.path.join(d, "vlc")
os.makedirs(vlc)
for n in ("libvlc.dll", "libvlccore.dll"):
    shutil.copy(os.path.join(fonte, n), vlc)
tenuti = 0
for dll in glob.glob(os.path.join(fonte, "plugins", "*", "lib*_plugin.dll")):
    nome = os.path.basename(dll)[3:-len("_plugin.dll")]
    if any(fnmatch.fnmatchcase(nome, k) for k in tieni):
        dove = os.path.join(vlc, "plugins", os.path.basename(os.path.dirname(dll)))
        os.makedirs(dove, exist_ok=True)
        shutil.copy(dll, dove)
        tenuti += 1
assert tenuti > 100, f"plugin di VLC: solo {tenuti}"
# date al secondo pari, come nello ZIP: l'indice dei plugin vale solo se dopo l'installazione sono le stesse
fisso = datetime.datetime(2026, 1, 1, 12).timestamp()
for a, _, fs in os.walk(vlc):
    for f in fs:
        os.utime(os.path.join(a, f), (fisso, fisso))
subprocess.run([os.path.join(fonte, "vlc-cache-gen.exe"), os.path.join(vlc, "plugins")], check=True)
assert os.path.isfile(os.path.join(vlc, "plugins", "plugins.dat")), "indice dei plugin di VLC non creato"

# licenze: gli stessi testi del pacchetto ZIP (AGPL, VLC, Qt, Python…) e le versioni esatte
subprocess.run([sys.executable, "-I", os.path.join(ROOT, "installer", "licenze.py"), os.path.join(d, "licenze"),
                "--site", sysconfig.get_paths()["purelib"], "--vlc", fonte,
                "--python-licenza", os.path.join(sys.base_prefix, "LICENSE.txt")], check=True)
for f in ("COPYING-AGPL-3.0.txt", "COMPONENTI.txt", "VLC-COPYING.txt", "LGPL-2.1.txt", "GPL-2.0.txt", "LGPL-3.0.txt", "Python-PSF.txt"):
    assert os.path.isfile(os.path.join(d, "licenze", f)), f"manca licenze/{f}"
with open(os.path.join(d, "licenze", "COMPONENTI.txt"), "a", encoding="utf-8") as f:
    f.write("\nVERSIONI ESATTE IN QUESTO PACCHETTO (Microsoft Store)\n")
    f.write(f"Python {sys.version.split()[0]}\n{ssl.OPENSSL_VERSION}\nlibVLC {vlc_ver} (file originali di VideoLAN)\n")
    for n in ("pyside6_essentials", "shiboken6", "python-vlc", "certifi"):
        f.write(f"{n} {m.version(n)}\n")
    f.write(f"Compilato con Nuitka {m.version('nuitka')} (Apache-2.0, https://github.com/Nuitka/Nuitka).\n"
            "Le librerie Qt, PySide6 e libVLC sono file separati nella cartella del programma.\n")
shutil.rmtree(estratto)

# Schermi ad alta risoluzione: Nuitka non lo dichiara nell'exe e la certificazione dello Store lo segnala.
exe = os.path.join(d, "tk-tv.exe")
letto = os.path.join(FUORI, "letto.manifest")
mt = max(glob.glob(r"C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\mt.exe"),
         key=lambda p: [int(x) for x in p.split("\\")[-3].split(".")])
subprocess.run([mt, "-nologo", f"-inputresource:{exe};#1", "-manifest",
                os.path.join(ROOT, "pacchetti", "nuitka", "schermi.manifest"), f"-outputresource:{exe};#1"], check=True)
subprocess.run([mt, "-nologo", f"-inputresource:{exe};#1", f"-out:{letto}"], check=True)
testo = open(letto, encoding="utf-8-sig").read()
os.remove(letto)
assert "PerMonitorV2" in testo and "supportedOS" in testo, "dichiarazione per gli schermi non riuscita"
print("COMPILATO", v, sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(d) for f in fs) // 1048576, "MB")
