"""Abre uma conversa na IA da pessoa, já com o pedido do Estúdio escrito.

O botão "Modelar vídeo" abre o aplicativo que ela já usa (Antigravity, Claude ou Codex) pelo link do próprio aplicativo. A conversa
aparece lá com o texto pronto e a pessoa aperta Enter para começar: os aplicativos não deixam um link enviar sozinho.
Sem o aplicativo, o Claude Code, o Codex e o Gemini CLI abrem em uma janela de terminal. O Radar não lê senha nem chave dessas contas.
"""
import glob
import os
import shlex
import shutil
import subprocess
import sys
import time
from urllib.parse import quote

from . import config, db

HOME = os.path.expanduser("~")
# id: nome, protocolo do aplicativo, comando de terminal, opções antes do texto
IAS = {
    "antigravity": ("Antigravity", "antigravity", None, []),
    "claude": ("Claude", "claude", "claude", []),
    "codex": ("Codex", "codex", "codex", []),
    "gemini": ("Gemini CLI", None, "gemini", ["-i"]),
    "outra": ("Outra IA", None, None, []),  # qualquer IA que rode comandos: recebe pelo "estudio.py esperar" ou colando o pedido
}
SCHEMA = """CREATE TABLE IF NOT EXISTS ia_pedidos (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, project_id INTEGER, etapa TEXT, frase TEXT,
  status TEXT, ia TEXT, entregue_ts REAL)"""


def init():
    db.x(SCHEMA)


def _app(ia):
    """O aplicativo está instalado e aceita links?"""
    nome, scheme, *_ = IAS[ia]
    if not scheme:
        return False
    if os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, scheme + r"\shell\open\command") as k:
                return bool(winreg.QueryValueEx(k, "")[0])
        except OSError:
            return False
    return sys.platform == "darwin" and os.path.isdir(f"/Applications/{nome}.app")


def _cli(ia):
    cmd = IAS[ia][2]
    if not cmd:
        return None
    local = os.path.join(HOME, ".local", "bin", cmd + ".exe")
    return shutil.which(cmd) or (local if os.path.isfile(local) else None)


def find(ia):
    """"app", "terminal", "chat" (a pessoa cola o pedido) ou None."""
    if ia == "outra":
        return "chat"
    return "app" if _app(ia) else "terminal" if os.name == "nt" and _cli(ia) else None


def esperando():
    """Há uma conversa aberta rodando "estudio.py esperar"? Ela renova este sinal a cada 2 segundos."""
    try:
        return time.time() - float(db.setting("ia_esperando") or 0) < 8
    except ValueError:
        return False


def esperar(minutos, dizer=print):
    """Segura a conversa da IA até a pessoa clicar em Modelar vídeo. Devolve o pedido, ou None se o tempo acabar."""
    inicio = time.time()
    fim = inicio + minutos * 60
    dizer("Esperando a pessoa clicar em Modelar vídeo no Radar...")
    try:
        while time.time() < fim:
            db.set_setting("ia_esperando", str(time.time()))
            r = db.q("SELECT id, frase FROM ia_pedidos WHERE status='novo' AND ts>? ORDER BY id DESC LIMIT 1", (inicio,), one=True)
            if r:
                db.x("UPDATE ia_pedidos SET status='repetido' WHERE status='novo' AND id<>?", (r["id"],))  # cliques a mais
                db.x("UPDATE ia_pedidos SET status='entregue', entregue_ts=? WHERE id=?", (time.time(), r["id"]))
                return r["frase"]
            time.sleep(2)
    finally:
        db.set_setting("ia_esperando", "0")
    return None


def choose(ia):
    if ia not in IAS:
        raise ValueError("IA desconhecida. Use uma destas: " + ", ".join(IAS))
    db.set_setting("ia_escolhida", ia)


def status(pid=None):
    lista = [{"id": k, "nome": v[0], "modo": find(k)} for k, v in IAS.items()]
    prontas = [i["id"] for i in lista if i["modo"]]
    esc = db.setting("ia_escolhida")
    out = {"ias": lista, "escolhida": esc if esc in IAS else prontas[0], "esperando": esperando()}
    if pid is not None:
        ped = db.q("SELECT ts, ia, frase, status FROM ia_pedidos WHERE project_id=? ORDER BY id DESC LIMIT 1", (pid,), one=True)
        if ped:
            ia = next((i for i in lista if i["nome"] == ped["ia"]), None)
            frase = ped.pop("frase")
            ped["texto"] = frase
            ped["modo"] = ia["modo"] if ia else None
            ped["link"] = _link(ia["id"], frase) if ped["modo"] == "app" else None
            if ped["status"] == "entregue" or ped["status"] == "novo" and time.time() - ped["ts"] < 12:
                ped["modo"], ped["link"] = "espera", None  # a conversa aberta começa sozinha
        out["pedido"] = ped
    return out


def _antigravity_project():
    """Se a pessoa abriu a pasta do Radar como projeto no Antigravity, a conversa já nasce nele."""
    alvo = quote(config.ROOT.replace("\\", "/"), safe="/:").lower() + '"'
    for f in glob.glob(os.path.join(HOME, ".gemini", "config", "projects", "*.json")):
        try:
            with open(f, encoding="utf-8") as h:
                if alvo in h.read().lower().replace("%3a", ":"):
                    return os.path.basename(f)[:-5]
        except (OSError, ValueError):
            pass
    return None


def _link(ia, frase):
    if ia == "antigravity":
        proj = _antigravity_project()
        return "antigravity://open?prompt=" + quote(frase, safe="") + (f"&project={quote(proj, safe='')}" if proj else "")
    if ia == "codex":
        return f"codex://threads/new?prompt={quote(frase, safe='')}&path={quote(config.ROOT, safe='')}"
    return f"claude://code/new?q={quote(frase, safe='')}&folder={quote(config.ROOT, safe='')}"


def _open(link):
    if os.name == "nt":
        if link.startswith("antigravity:"):  # direto no programa, sem herdar a sessão da IA que ligou o Radar
            import winreg
            try:
                with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"antigravity\shell\open\command") as k:
                    exe = shlex.split(winreg.QueryValueEx(k, "")[0], posix=False)[0].strip('"')
                if os.path.isfile(exe):
                    env = {k: v for k, v in _env().items() if not k.startswith(("ELECTRON_", "AGY_"))}
                    subprocess.Popen([exe, link], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
            except (OSError, IndexError, ValueError):
                pass
        os.startfile(link)
    else:
        subprocess.run(["open", link], check=True, timeout=20)


def _env():
    """Se o Radar foi ligado por uma IA, a janela nova não pode herdar a sessão dela."""
    drop = ["CLAUDE", "ANTIGRAVITY_", "CODEX_", "GEMINI_CLI"] + (["ANTHROPIC_"] if os.environ.get("CLAUDECODE") else [])
    keep = {"CLAUDE_CONFIG_DIR", "CODEX_HOME"}
    return {k: v for k, v in os.environ.items() if k in keep or not k.startswith(tuple(drop))}


def send(pid, etapa=None, interno=False):
    """Abre a conversa. interno: a página está no navegador do próprio Antigravity e ela mesma abre o link. O texto é fixo: nada digitado na página vai para um comando (isso fica dentro do PEDIDO.md)."""
    ia = status()["escolhida"]
    nome, _, _, opts = IAS[ia]
    modo = find(ia)
    if esperando():
        frase = f"Modele o vídeo do projeto {pid} do Radar Viral. Leia o arquivo data/estudio/projeto_{pid:04d}/PEDIDO.md e siga tudo o que ele pede."
        db.x("INSERT INTO ia_pedidos(ts,project_id,etapa,frase,status,ia) VALUES(?,?,?,?,'novo',?)", (time.time(), pid, etapa, frase, nome))
        return nome
    if not modo:
        raise RuntimeError(f"Não encontrei o {nome} neste computador. Escolha a IA que você usa.")
    rel = f"data/estudio/projeto_{pid:04d}/PEDIDO.md"
    if modo in ("app", "chat"):
        frase = (f"Modele o vídeo do projeto {pid} do Radar Viral para mim. Leia o arquivo \"{os.path.join(config.ROOT, *rel.split('/'))}\" "
                 f"e siga tudo o que ele pede. Rode os comandos na pasta \"{config.ROOT}\".")
        if modo == "app" and not (interno and ia == "antigravity"):
            _open(_link(ia, frase))
    else:
        frase = f"Leia o arquivo {rel} e siga tudo o que ele pede."
        linha = " ".join([f'"{_cli(ia)}"', *opts, f'"{frase}"'])
        subprocess.Popen(f'cmd.exe /d /k "title Radar Viral - {nome}& {linha}"', cwd=config.ROOT, env=_env(),
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
    db.x("INSERT INTO ia_pedidos(ts,project_id,etapa,frase,status,ia) VALUES(?,?,?,?,'aberto',?)",
         (time.time(), pid, etapa, frase, nome))
    return nome
