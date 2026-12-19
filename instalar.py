"""Instalador do Radar Viral. Usa só o Python padrão, sem baixar bibliotecas.

  python instalar.py                  prepara tudo e mostra o que falta
  python instalar.py --chave          pede a chave do YouTube (digitação oculta), salva e testa
  python instalar.py --chave --stdin  lê a chave da entrada padrão (para automação)
  python instalar.py --guiado         abre as páginas do Google uma por uma e salva a chave ao ser copiada
  python instalar.py --esperar-chave  espera a chave ser copiada (Ctrl+C), salva e testa (para a IA usar)
  python instalar.py --testar         testa a chave salva (gasta 1 unidade da cota)
  python instalar.py --ia NOME        escolhe a IA que o botão Modelar vídeo abre: antigravity, claude, codex ou gemini
  python instalar.py --ffmpeg         instala o FFmpeg, que monta os vídeos do Estúdio (grátis, Windows)
  python instalar.py --atalho         cria um atalho na Área de Trabalho (Windows)

A chave nunca é mostrada na tela.
Saída: 0 = pronto, 1 = erro, 2 = instalado, mas falta a chave do YouTube.
"""
import getpass
import os
import re
import shutil
import subprocess
import sys
import time
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
MIN_PY = (3, 10)
CONSOLE = "https://console.cloud.google.com/"
# Só o formato das chaves de API do Google. Qualquer outra coisa copiada é ignorada.
CHAVE_GOOGLE = re.compile(r"AIza[A-Za-z0-9_\-]{35}")


def ok(msg):
    print("[OK]    " + msg)


def falta(msg):
    print("[FALTA] " + msg)


def opcional(msg):
    print("[OPCIONAL] " + msg)


def preparar():
    if sys.version_info < MIN_PY:
        falta(f"Python {MIN_PY[0]}.{MIN_PY[1]} ou mais novo (este é {sys.version.split()[0]}).")
        return 1
    ok("Python " + sys.version.split()[0])

    env, modelo = os.path.join(ROOT, ".env"), os.path.join(ROOT, ".env.example")
    if os.path.exists(env):
        ok("Arquivo .env já existe (não mexi nele)")
    else:
        shutil.copyfile(modelo, env)
        ok("Arquivo .env criado")

    from radar import config, db
    os.makedirs(config.DATA_DIR, exist_ok=True)
    db.init()
    ok("Banco de dados local pronto")

    if shutil.which("ffmpeg"):
        ok("FFmpeg encontrado")
    else:
        opcional("FFmpeg (grátis): necessário para o Estúdio montar vídeos")
    if not config.has_key():
        falta("Chave do YouTube. Rode: python instalar.py --chave")
        return 2
    return testar()


def testar(tentativas=1):
    from radar import config, db, youtube as yt
    if not config.has_key():
        falta("Nenhuma chave do YouTube no .env.")
        return 2
    db.init()
    for n in range(1, tentativas + 1):
        try:
            yt.test_key(yt.Meter())
            break
        except Exception as e:  # noqa
            # Chave ou API recém-criada pode levar alguns minutos para valer no Google.
            if n < tentativas and getattr(e, "reason", "") != "network":
                if n == 1:
                    print("O Google ainda está liberando a chave. Vou tentar por uns 3 minutos...", flush=True)
                time.sleep(20)
                continue
            falta("A chave do YouTube não funcionou: " + str(e).replace(config.api_key(), "***"))
            return 1
    ok("Chave do YouTube funcionando")
    print("\nPronto. Para abrir: atalho 'Radar Viral' na Área de Trabalho, 'Abrir Radar.bat' ou 'python server.py --fundo'.")
    return 0


def salvar_chave(da_entrada):
    if da_entrada:
        chave = sys.stdin.readline()
    else:
        print("Cole a chave do YouTube e aperte Enter. Ela não aparece na tela, é assim mesmo.")
        chave = getpass.getpass("Chave: ")
    return gravar(chave.strip().lstrip("\ufeff").strip("\"'"))


def gravar(chave, tentativas=1):
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{20,200}", chave):
        falta("Isso não parece uma chave. Copie de novo, inteira e sem espaços. Nada foi salvo.")
        return 1
    if not os.path.exists(os.path.join(ROOT, ".env")):
        shutil.copyfile(os.path.join(ROOT, ".env.example"), os.path.join(ROOT, ".env"))
    from radar import config
    config.set_env_value("YOUTUBE_API_KEY", chave)
    ok("Chave salva no .env")
    saida = testar(tentativas)
    if saida == 0 and os.name == "nt":
        atalho()
    return saida


def area_de_transferencia(limpar=False):
    """Lê (ou limpa) o texto copiado. Devolve "" se não conseguir."""
    if os.name == "nt":
        ps = "Set-Clipboard -Value $null" if limpar else "Get-Clipboard -Raw"
        cmds = [["powershell", "-NoProfile", "-Command", ps]]
    elif sys.platform == "darwin":
        cmds = [["pbcopy"] if limpar else ["pbpaste"]]
    else:
        cmds = [["wl-copy", "--clear"] if limpar else ["wl-paste", "-n"],
                ["xclip", "-selection", "clipboard"] + ([] if limpar else ["-o"])]
    for cmd in cmds:
        if not shutil.which(cmd[0]):
            continue
        try:
            r = subprocess.run(cmd, input="" if limpar else None, capture_output=True, text=True,
                               errors="replace", timeout=15)
            if r.returncode == 0:
                return (r.stdout or "").strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return ""


def esperar_chave(ignorar="", minutos=10):
    print(f"Esperando você copiar a chave (até {minutos} minutos). Só uma chave do Google é aceita,"
          " o resto é ignorado.", flush=True)
    fim = time.time() + minutos * 60
    while time.time() < fim:
        texto = area_de_transferencia()
        if texto != ignorar and CHAVE_GOOGLE.fullmatch(texto):
            ok("Chave copiada")
            saida = gravar(texto, tentativas=10)
            if area_de_transferencia() == texto:
                area_de_transferencia(limpar=True)
                ok("Chave apagada da área de transferência")
            return saida
        time.sleep(1)
    falta("A chave não foi copiada a tempo. Use 'Colocar chave.bat' ou rode de novo.")
    return 2


def instalar_ffmpeg():
    from radar import config
    config.achar_ffmpeg()
    if shutil.which("ffmpeg"):
        ok("FFmpeg encontrado")
        return 0
    if not shutil.which("winget"):
        falta("Instale o FFmpeg pelo site oficial: https://ffmpeg.org/download.html")
        return 1
    print("Instalando o FFmpeg. O arquivo é grande e pode levar alguns minutos...", flush=True)
    subprocess.run(["winget", "install", "-e", "--id", "Gyan.FFmpeg", "--source", "winget"])
    config.achar_ffmpeg()
    if shutil.which("ffmpeg"):
        ok("FFmpeg instalado")
        return 0
    falta("O FFmpeg não foi instalado. O Radar funciona sem ele, só não monta vídeos.")
    return 1


def guiado():
    saida = preparar()
    if saida == 0 and os.name == "nt":
        atalho()
        if not shutil.which("ffmpeg") and input("Instalar o FFmpeg, grátis, para montar vídeos? (S/N): ").strip().lower() in ("s", "sim"):
            instalar_ffmpeg()
    if saida == 1 and os.path.exists(os.path.join(ROOT, ".env")):
        print("Para trocar a chave, abra 'Colocar chave.bat'.")
    if saida != 2:
        return saida
    print("""
Agora falta a sua chave grátis do YouTube. Eu posso:
  - abrir as 3 páginas certas do Google no seu navegador;
  - olhar o que você copiar, só até achar a chave;
  - salvar a chave neste computador, testar e criar o atalho;
  - instalar o FFmpeg, se faltar (grátis), para o Estúdio montar vídeos.
Você entra na sua conta do Google e clica onde eu disser. Não precisa de cartão.
""")
    if input("Posso fazer isso? (S/N): ").strip().lower() not in ("s", "sim"):
        print("Tudo bem. Quando quiser, abra o Instalar.bat de novo.")
        return 2
    if os.name == "nt":
        instalar_ffmpeg()
    passos = (
        ("projectcreate", "1 de 3: entre na sua conta, aceite os termos se aparecerem, escreva o nome\n"
                          "radar-viral e clique em CRIAR."),
        ("apis/library/youtube.googleapis.com", "2 de 3: confira no topo se o projeto é o radar-viral e clique em ATIVAR."),
    )
    for pagina, texto in passos:
        print("\n" + texto)
        webbrowser.open(CONSOLE + pagina)
        input("Terminou? Aperte Enter para continuar: ")
    antiga = area_de_transferencia()
    print("\n3 de 3: clique em CRIAR CREDENCIAIS e em CHAVE DE API. Se aparecer Restrições de API,\n"
          "marque só YouTube Data API v3. Crie e clique no botão de COPIAR ao lado da chave.\n"
          "Não precisa colar em lugar nenhum.")
    webbrowser.open(CONSOLE + "apis/credentials")
    return esperar_chave(ignorar=antiga)


def atalho():
    if os.name != "nt":
        falta("O atalho automático só funciona no Windows.")
        return 1
    ps = ("$w=New-Object -ComObject WScript.Shell;"
          "$s=$w.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Radar Viral.lnk'));"
          "$s.TargetPath=(Join-Path $env:RADAR_DIR 'Abrir Radar.bat');$s.WorkingDirectory=$env:RADAR_DIR;"
          "$s.IconLocation=(Join-Path $env:RADAR_DIR 'web\\radar.ico');$s.WindowStyle=7;$s.Save()")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env={**os.environ, "RADAR_DIR": ROOT})
    if r.returncode:
        falta("Não consegui criar o atalho.")
        return 1
    ok("Atalho 'Radar Viral' criado na Área de Trabalho")
    return 0


def ligar_ia(nome):
    from radar import db, ponte
    db.init()
    try:
        ponte.choose(nome)
    except ValueError as e:
        falta(str(e))
        return 1
    if ponte.find(nome):
        ok(f"O botão Modelar vídeo vai abrir o {ponte.IAS[nome][0]}")
        return 0
    falta(f"Não encontrei o {ponte.IAS[nome][0]} neste computador.")
    return 2


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        try:
            saida.reconfigure(encoding="utf-8")
        except Exception:  # noqa
            pass
    a = sys.argv[1:]
    if "--chave" in a:
        sys.exit(salvar_chave("--stdin" in a))
    if "--guiado" in a:
        sys.exit(guiado())
    if "--esperar-chave" in a:
        sys.exit(esperar_chave())
    if "--testar" in a:
        sys.exit(testar())
    if "--ia" in a:
        sys.exit(ligar_ia((a[a.index("--ia") + 1:] or [""])[0].lower()))
    if "--ffmpeg" in a:
        sys.exit(instalar_ffmpeg())
    if "--atalho" in a:
        sys.exit(atalho())
    sys.exit(preparar())
