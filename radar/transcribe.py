"""Tempo de cada palavra da narração com o Whisper (local, grátis, sem internet depois do 1º uso).

Opcional. O Whisper fica num Python separado (pasta .venv-whisper do projeto) para não mexer no Radar.
Outro caminho: WHISPER_PYTHON no .env. O resultado fica salvo ao lado do áudio
(<audio>.palavras.json) e é reaproveitado enquanto o áudio não mudar.
"""
import json
import os
import subprocess

from . import config

DEFAULT_PY = os.path.join(config.ROOT, ".venv-whisper", *(("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")))

_SCRIPT = r"""
import json, sys, whisper
m = whisper.load_model(sys.argv[2])
r = m.transcribe(sys.argv[1], language=sys.argv[3] or None, word_timestamps=True, fp16=False)
ws = [{"word": w["word"].strip(), "start": round(w["start"], 3), "end": round(w["end"], 3)}
      for s in r["segments"] for w in s.get("words", [])]
sys.stdout.write(json.dumps({"language": r.get("language"), "words": ws}))  # ASCII: sem problema de acento no Windows
"""


class TranscribeError(Exception):
    pass


def python_path():
    return config.get("WHISPER_PYTHON") or os.environ.get("WHISPER_PYTHON") or DEFAULT_PY


def available():
    return os.path.isfile(python_path())


def words(audio, language="pt", model="base", timeout=3600):
    """Lista de {"word","start","end"} da narração. Usa o cache se o áudio não mudou."""
    if not available():
        raise TranscribeError("Whisper não instalado (esperado em " + python_path() + ").")
    cache = audio + ".palavras.json"
    st = os.stat(audio)
    key = f"{st.st_size}:{int(st.st_mtime)}:{model}:{language}"
    if os.path.isfile(cache):
        try:
            with open(cache, encoding="utf-8") as f:
                c = json.load(f)
            if c.get("key") == key and c.get("words"):
                return c["words"]
        except Exception:  # noqa
            pass
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    p = subprocess.run([python_path(), "-c", _SCRIPT, os.path.abspath(audio), model, language or ""],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       stdin=subprocess.DEVNULL, creationflags=flags)
    if p.returncode != 0:
        raise TranscribeError("O Whisper falhou: " + (p.stderr or "")[-400:])
    try:
        data = json.loads(p.stdout)
    except ValueError:
        raise TranscribeError("Resposta inesperada do Whisper.")
    if not data.get("words"):
        raise TranscribeError("O Whisper não encontrou fala no áudio.")
    with open(cache, "w", encoding="utf-8") as f:
        json.dump({"key": key, **data}, f, ensure_ascii=False)
    return data["words"]
