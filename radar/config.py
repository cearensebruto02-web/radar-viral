"""Leitura do .env (relido a cada chamada, sem precisar reiniciar)."""
import glob
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(ROOT, ".env")
DATA_DIR = os.path.join(ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "radar.sqlite")
WEB_DIR = os.path.join(ROOT, "web")

DEFAULTS = {
    "YOUTUBE_API_KEY": "",
    "PORTA": "8777",
    "COTA_DIARIA": "10000",
    "INTERVALO_SNAPSHOT_HORAS": "12",
}

PLACEHOLDERS = {"", "cole_sua_chave_aqui", "COLE_SUA_CHAVE_AQUI", "sua_chave_aqui"}


def load_env():
    values = dict(DEFAULTS)
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def get(name):
    return load_env().get(name, DEFAULTS.get(name, ""))


def api_key():
    key = get("YOUTUBE_API_KEY").strip()
    return "" if key in PLACEHOLDERS else key


def has_key():
    return bool(api_key())


def set_env_value(name, value):
    """Grava/atualiza uma linha do .env preservando o resto."""
    lines = []
    found = False
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith(name + "="):
            lines[i] = f"{name}={value}"
            found = True
    if not found:
        lines.append(f"{name}={value}")
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def achar_ffmpeg():
    """Logo depois de instalar pelo winget, o FFmpeg só aparece no PATH de programas novos. Aqui ele já é achado."""
    if os.name != "nt" or shutil.which("ffmpeg"):
        return
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet")
    for p in glob.glob(os.path.join(base, "Links", "ffmpeg.exe")) + \
            glob.glob(os.path.join(base, "Packages", "Gyan.FFmpeg*", "*", "bin", "ffmpeg.exe")):
        os.environ["PATH"] = os.path.dirname(p) + os.pathsep + os.environ.get("PATH", "")
        return


achar_ffmpeg()
