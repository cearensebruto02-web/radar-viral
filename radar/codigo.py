"""Vídeo feito só com código: a IA escreve as cenas em JavaScript (canvas) e o Radar transforma cada uma em um clipe MP4.

Um navegador que já existe no computador (Edge, Chrome ou Brave) roda sem janela e desenha quadro por quadro.
Cada quadro vai para o FFmpeg. Não usa internet, não baixa nada e não tem custo.
"""
import http.server
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

from . import montage as MT

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cenas.html")
CSP = "default-src 'none'; script-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data: blob:; style-src 'unsafe-inline'"
SEM_FFMPEG = "FFmpeg não encontrado. Rode: python instalar.py --ffmpeg"


def browser():
    """Um navegador da família do Chrome que já exista no computador."""
    if os.name == "nt":
        bases = [os.environ.get(v, "") for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                    r"BraveSoftware\Brave-Browser\Application\brave.exe"):
            for b in bases:
                if b and os.path.isfile(os.path.join(b, rel)):
                    return os.path.join(b, rel)
        return None
    if sys.platform == "darwin":
        for n in ("Google Chrome", "Microsoft Edge", "Brave Browser"):
            p = f"/Applications/{n}.app/Contents/MacOS/{n}"
            if os.path.isfile(p):
                return p
    return next((shutil.which(c) for c in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge") if shutil.which(c)), None)


def render(js_path, scenes, fmt, out_dir, midia_dir, previa=False, say=print):
    """Devolve {cena: arquivo}. scenes: [{n, dur, fala, tela}]."""
    exe = browser()
    if not exe:
        raise RuntimeError("Preciso do Edge, do Chrome ou do Brave instalado para desenhar as cenas.")
    if not previa and not MT.ffmpeg():
        raise RuntimeError(SEM_FFMPEG)
    with open(js_path, encoding="utf-8-sig") as f:
        js = f.read()
    with open(PAGE, encoding="utf-8") as f:
        page = f.read()
    w, h = MT.SIZES["longo" if fmt == "longo" else "short"]
    cfg = {"W": w, "H": h, "fps": MT.FPS, "previa": previa, "cenas": scenes}
    base = "/" + secrets.token_urlsafe(16) + "/"
    out, st, fim = {}, {"erro": None, "ff": None, "n": None, "visto": time.time()}, threading.Event()
    os.makedirs(out_dir, exist_ok=True)

    class Pagina(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True

        def log_message(self, *a):
            pass

        def reply(self, code=200, body=b"", ctype="text/plain; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", CSP)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            if not u.startswith(base):
                return self.reply(404)
            u = u[len(base):]
            if u == "":
                return self.reply(200, page.encode("utf-8"), "text/html; charset=utf-8")
            if u == "cenas.js":
                return self.reply(200, js.encode("utf-8"), "application/javascript; charset=utf-8")
            if u == "cfg":
                return self.reply(200, json.dumps(cfg).encode("utf-8"), "application/json")
            nome = u[6:] if u.startswith("midia/") else ""
            fp = os.path.join(midia_dir, nome)
            if nome and os.path.basename(nome) == nome and nome.lower().endswith(MT.IMG_EXT) and os.path.isfile(fp):
                with open(fp, "rb") as f:
                    return self.reply(200, f.read(), "image/" + nome.rsplit(".", 1)[1].lower().replace("jpg", "jpeg"))
            return self.reply(404)

        def do_POST(self):
            data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            u = urllib.parse.urlparse(self.path)
            if not u.path.startswith(base):
                return self.reply(404)
            st["visto"], rota = time.time(), u.path[len(base):]
            n = int(urllib.parse.parse_qs(u.query).get("n", ["0"])[0])
            try:
                if rota == "erro":
                    st["erro"] = st["erro"] or data.decode("utf-8", "replace").replace(base, "/")
                    fim.set()
                elif rota == "previa":
                    out[n] = os.path.join(out_dir, f"previa_{n:02d}.jpg")
                    with open(out[n], "wb") as f:
                        f.write(data)
                elif rota == "inicio":
                    say(f"  Desenhando a cena {n}...")
                    st["n"], out[n] = n, os.path.join(out_dir, f"codigo_{n:02d}.mp4")
                    st["ff"] = subprocess.Popen(
                        [MT.ffmpeg(), "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(MT.FPS), "-i", "-",
                         "-vf", "scale=out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", out[n]],
                        stdin=subprocess.PIPE, creationflags=NO_WINDOW)
                elif rota == "quadro":
                    st["ff"].stdin.write(data)
                elif rota == "fim":
                    st["ff"].stdin.close()
                    if st["ff"].wait(120):
                        raise RuntimeError(f"O FFmpeg falhou na cena {st['n']}.")
                    st["ff"] = None
                elif rota == "pronto":
                    fim.set()
                self.reply()
            except Exception as e:  # noqa
                st["erro"] = st["erro"] or str(e)
                fim.set()
                self.reply(500, str(e).encode("utf-8"))

    class Servidor(http.server.ThreadingHTTPServer):
        def handle_error(self, request, client_address):  # o navegador escondido é fechado no fim: conexão cortada é normal
            if not isinstance(sys.exc_info()[1], ConnectionError):
                super().handle_error(request, client_address)

    srv = Servidor(("127.0.0.1", 0), Pagina)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    perfil = tempfile.mkdtemp(prefix="radar-cenas-")
    p = subprocess.Popen([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                          "--disable-sync", "--mute-audio", "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                          "--user-data-dir=" + perfil, f"http://127.0.0.1:{srv.server_address[1]}{base}"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    try:
        while not fim.wait(0.5):
            if time.time() - st["visto"] > 60:
                st["erro"] = "O navegador parou de responder. Veja se alguma cena tem um laço sem fim."
                break
    finally:
        if st["ff"]:
            st["ff"].kill()
        if os.name == "nt":  # fecha só o navegador escondido que esta função abriu, com os processos filhos dele
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
        else:
            p.terminate()
        srv.shutdown()
        srv.server_close()
        for _ in range(8):
            shutil.rmtree(perfil, ignore_errors=True)
            if not os.path.isdir(perfil):
                break
            time.sleep(0.4)
    if st["erro"]:
        raise RuntimeError("As cenas têm um erro: " + st["erro"])
    return out


# ---------------- voz grátis do próprio Windows ----------------
VOZ_PS = r"""$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Speech
$j = [IO.File]::ReadAllText($env:RADAR_VOZ, [Text.Encoding]::UTF8) | ConvertFrom-Json
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'pt-BR' } | Select-Object -First 1
if (-not $v) { exit 3 }
$s.SelectVoice($v.VoiceInfo.Name); $s.Rate = 1
foreach ($i in $j) { $s.SetOutputToWaveFile($i.arquivo); $s.Speak([string]$i.fala); $s.SetOutputToNull() }
$s.Dispose()"""


def windows_voice(scenes, out):
    """Narra cena por cena e junta em um WAV. Devolve a duração exata de cada cena, para a imagem casar com a fala."""
    if os.name != "nt":
        raise RuntimeError("A voz do computador só funciona no Windows.")
    if not MT.ffmpeg():
        raise RuntimeError(SEM_FFMPEG)
    tmp = tempfile.mkdtemp(prefix="radar-voz-")
    try:
        falas = [{"arquivo": os.path.join(tmp, f"{i:03d}.wav"), "fala": c["fala"]} for i, c in enumerate(scenes) if c["fala"]]
        if not falas:
            raise ValueError("O storyboard não tem falas.")
        pedido = os.path.join(tmp, "falas.json")
        with open(pedido, "w", encoding="utf-8") as f:
            json.dump(falas, f, ensure_ascii=False)
        r = subprocess.run(["powershell", "-NoProfile", "-Command", VOZ_PS], env={**os.environ, "RADAR_VOZ": pedido},
                           capture_output=True, text=True, errors="replace", timeout=600, creationflags=NO_WINDOW)
        if r.returncode == 3:
            raise RuntimeError("Este Windows não tem uma voz em português do Brasil.")
        if r.returncode:
            raise RuntimeError("A voz do Windows falhou: " + r.stderr[-300:])
        cmd, filtros, tempos = [MT.ffmpeg(), "-v", "error", "-y"], [], []
        for i, c in enumerate(scenes):
            wav = os.path.join(tmp, f"{i:03d}.wav")
            if c["fala"]:
                dur = round(MT.duration(wav) + 0.25, 3)
                cmd += ["-i", wav]
            else:
                dur = float(c["dur"])
                cmd += ["-f", "lavfi", "-t", str(dur), "-i", "anullsrc=r=48000:cl=mono"]
            filtros.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,apad,atrim=0:{dur}[a{i}]")
            tempos.append(dur)
        n = len(scenes)
        cmd += ["-filter_complex", ";".join(filtros) + ";" + "".join(f"[a{i}]" for i in range(n)) +
                f"concat=n={n}:v=0:a=1,loudnorm=I=-16:TP=-1.5,aresample=48000[o]", "-map", "[o]", out]
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=600, creationflags=NO_WINDOW)
        if r.returncode:
            raise RuntimeError("O FFmpeg falhou na narração: " + r.stderr[-300:])
        return tempos
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
