"""Disinstallazione della versione installata (senza exe dedicati: compatibile con Smart App Control)."""
import ctypes
import os
import subprocess
from ctypes import wintypes

UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\tk-tv-player"
MB_YESNO, MB_ICONQUESTION, MB_ICONINFO, IDYES = 0x04, 0x20, 0x40, 6
SHORTCUT = "tk-tv.lnk"
LEGACY_SHORTCUTS = ("TK TV.lnk", "tkTV.lnk")  # nomi dei collegamenti: fino alla 1.0.12 · 1.0.13–1.0.14


def _msg(text, flags):
    return ctypes.windll.user32.MessageBoxW(None, text, "tk-tv", flags)


def _process_paths():
    """Ritorna [(pid, percorso exe)] dei processi visibili (API Win32, niente dipendenze)."""
    psapi, kernel = ctypes.windll.psapi, ctypes.windll.kernel32
    arr = (wintypes.DWORD * 4096)()
    needed = wintypes.DWORD()
    psapi.EnumProcesses(ctypes.byref(arr), ctypes.sizeof(arr), ctypes.byref(needed))
    out = []
    for pid in arr[:needed.value // ctypes.sizeof(wintypes.DWORD)]:
        h = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if kernel.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                out.append((pid, buf.value))
        finally:
            kernel.CloseHandle(h)
    return out


def kill_other_instances(root):
    prefix = os.path.normcase(os.path.join(root, ""))
    for pid, path in _process_paths():
        if pid != os.getpid() and os.path.normcase(path).startswith(prefix):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=0x08000000)


def _pulisci(root):
    """Toglie programma, collegamenti e voce in «App installate». Impostazioni (registro) e dati in %APPDATA%
    (playlist, preferiti, licenza) restano: la versione del Microsoft Store li riprende da lì."""
    import winreg

    kill_other_instances(root)
    shell = ctypes.windll.shell32
    folders = []
    for folder_id in (0x0002, 0x0010):  # CSIDL_PROGRAMS, CSIDL_DESKTOPDIRECTORY
        buf = ctypes.create_unicode_buffer(260)
        if shell.SHGetFolderPathW(None, folder_id, None, 0, buf) == 0:
            folders.append(buf.value)
    # tk-tv aggiunto alla barra delle applicazioni: senza programma resterebbe un'icona che non apre niente
    folders.append(os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar"))
    for folder in folders:
        for name in (SHORTCUT,) + LEGACY_SHORTCUTS:
            lnk = os.path.join(folder, name)
            try:
                if os.path.exists(lnk):
                    os.remove(lnk)
            except OSError:
                pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass

    # cancella solo i file di tk-tv (mai la cartella intera con /s) dopo la chiusura di questo processo
    q = lambda p: f'"{p}"'
    pulizia = (f"rmdir /s /q {q(os.path.join(root, 'python'))}"
               f" & rmdir /s /q {q(os.path.join(root, 'tktv'))} & rmdir /s /q {q(os.path.join(root, 'assets'))}"
               f" & rmdir /s /q {q(os.path.join(root, 'vlc'))} & rmdir /s /q {q(os.path.join(root, 'licenze'))}"
               f" & del /q {q(os.path.join(root, 'run.py'))}"
               f" & rmdir {q(root)}")
    # tutto l'output va in nul: cmd parte senza console e, se deve scrivere un avviso (es. «Impossibile trovare il
    # file specificato» per una cartella che manca nelle installazioni vecchie), si interrompe a metà e lascia
    # run.py e la cartella del programma
    cmd = f"(ping 127.0.0.1 -n 6 & {pulizia}) >nul 2>&1"
    # riga di comando intera (non una lista): da una lista Python passerebbe le virgolette come \" e cmd non
    # riconoscerebbe i percorsi; con /s cmd toglie solo le virgolette esterne
    subprocess.Popen(f'cmd.exe /d /s /c "{cmd}"', cwd=os.environ.get("TEMP", "C:\\"),
                     creationflags=0x08000000 | 0x00000008, close_fds=True)


def _e_installata(root):
    return any(os.path.exists(os.path.join(root, "python", n)) for n in ("tk-tv.exe", "pythonw.exe"))


def togli_in_silenzio():
    """Passaggio al Microsoft Store (tk_passa_store): come la disinstallazione, ma senza domande né avvisi."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _e_installata(root):
        _pulisci(root)


def installata():
    """True se tk-tv è installato (voce in «App installate»), False per la copia portatile."""
    import winreg
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY))
        return True
    except OSError:
        return False


def run():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not _e_installata(root):
        _msg("La disinstallazione è disponibile solo per la versione installata di tk-tv.", MB_ICONINFO)
        return 0
    if _msg("Vuoi disinstallare tk-tv?\n\nIl link della playlist e i preferiti restano salvati nel tuo profilo.",
            MB_YESNO | MB_ICONQUESTION) != IDYES:
        return 0

    _pulisci(root)
    _msg("tk-tv è stato disinstallato.", MB_ICONINFO)
    return 0
