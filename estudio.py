"""Usado pela IA da pessoa para trabalhar com o Estúdio Viral (Antigravity, Claude Code, Codex, Cursor...).

  python estudio.py esperar                               espera a pessoa clicar em Modelar vídeo e mostra o pedido
  python estudio.py status 3                              mostra as etapas do projeto 3
  python estudio.py escolhas 3 --imagens X --audio Y      guarda uma preferência da pessoa
  python estudio.py salvar 3 roteiro arquivo.md --ia X    grava um texto no Radar
  python estudio.py cenas 3                               lista as cenas, os prompts e o que falta
  python estudio.py voz 3                                 narra de graça com a voz do Windows
  python estudio.py codigo 3 cenas.js --previa            fotos das cenas feitas por código, para conferir
  python estudio.py codigo 3 cenas.js [--cenas 1,2]       desenha as cenas feitas por código
  python estudio.py prompts 3                             grava os prompts das imagens em um arquivo
  python estudio.py arquivo 3 imagens foto.png --cena 1   entrega uma mídia pronta (imagens, narracao ou trilha)
  python estudio.py imagens 3 [--cenas 1,2] [--sim]       gera imagens pelo Gemini (pago: sem --sim só mostra o custo)
  python estudio.py narrar 3 [--voz ID] [--sim]           gera a narração na Fish Audio (sem --sim só mostra o custo)
  python estudio.py montar 3 [--sem-legenda]              monta o vídeo com FFmpeg

Saída: 0 = certo, 1 = erro. Funciona com o Radar aberto ou fechado.
"""
import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)


def args():
    ap = argparse.ArgumentParser(description="Estúdio Viral: comandos para a IA")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def cmd(nome):
        s = sub.add_parser(nome)
        s.add_argument("projeto", type=int)
        s.add_argument("--ia", default="IA")
        return s
    s = sub.add_parser("esperar")
    s.add_argument("--minutos", type=float, default=600)
    cmd("status")
    s = cmd("escolhas")
    for k in ("imagens", "audio", "trilha", "montagem", "duracao"):
        s.add_argument("--" + k, default="")
    s.add_argument("--formato", choices=("short", "longo"))
    s = cmd("salvar")
    s.add_argument("etapa")
    s.add_argument("arquivo")
    cmd("cenas")
    cmd("voz")
    cmd("prompts")
    s = cmd("codigo")
    s.add_argument("arquivo")
    s.add_argument("--cenas", default="")
    s.add_argument("--previa", action="store_true")
    s = cmd("arquivo")
    s.add_argument("tipo", choices=("imagens", "narracao", "trilha"))
    s.add_argument("arquivo")
    s.add_argument("--cena", type=int)
    s = cmd("imagens")
    s.add_argument("--cenas", default="")
    s.add_argument("--sim", action="store_true")
    s = cmd("narrar")
    s.add_argument("--voz", default="")
    s.add_argument("--sim", action="store_true")
    s = cmd("montar")
    s.add_argument("--sem-legenda", action="store_true")
    s.add_argument("--mesmo-assim", action="store_true")
    return ap.parse_args()


def acompanhar(job):
    dito = None
    while job["status"] == "rodando":
        if job["msg"] != dito:
            dito = job["msg"]
            print("  " + dito, flush=True)
        time.sleep(1)
    if job["status"] != "ok":
        raise RuntimeError(job["error"] or "Não deu certo.")
    if job.get("error"):
        print("[ATENÇÃO] " + job["error"])
    return job


def executar(a, studio):
    if a.cmd == "esperar":
        from radar import ponte
        frase = ponte.esperar(a.minutos, lambda m: print(m, flush=True))
        if frase:
            print("[PEDIDO] A pessoa clicou em Modelar vídeo. Comece agora, sem perguntar: " + frase)
            print("Quando terminar, rode de novo em segundo plano: python estudio.py esperar")
        else:
            print("O tempo acabou sem nenhum clique. Rode de novo: python estudio.py esperar")
        return
    pid = a.projeto
    if a.cmd == "status":
        d = studio.get_project(pid)
        print(d["projeto"]["title"])
        for e in d["etapas"]:
            print(f"  {e['ord']:>2}. {e['name']} [{e['key']}]: {e['status']}")
        print("Escolhas:", studio.choices(pid) or "ainda não feitas")
        print("Arquivos:", ", ".join(f"{m['pasta']}/{m['nome']}" for m in d["midias"]) or "nenhum")
    elif a.cmd == "escolhas":
        c = studio.save_choices(pid, {k: getattr(a, k) for k in ("imagens", "audio", "trilha", "montagem", "duracao")})
        if a.formato:
            studio.update_project(pid, {"format": a.formato})
        print("[OK] Escolhas guardadas: " + "; ".join(f"{k}: {v}" for k, v in c.items()))
    elif a.cmd == "salvar":
        with open(a.arquivo, encoding="utf-8-sig") as f:
            print(f"[OK] {studio.save_from_ai(pid, a.etapa, f.read(), a.ia)} gravado no projeto {pid}")
    elif a.cmd == "cenas":
        plan = studio.storyboard_plan(pid)
        if not plan["cenas"]:
            raise ValueError(plan.get("erro") or "O storyboard não tem cenas.")
        for c in plan["cenas"]:
            por = c.get("imagem_por") or "sem imagem"
            tem = c["imagem"] if c.get("imagem") and "repetida" not in por else "FALTA"
            print(f"Cena {c['n']} ({c['dur']} s) imagem: {tem}\n  fala: {c['fala'] or '-'}\n  prompt: {c['prompt'] or c['visual'] or '-'}")
        print("Narração:", (plan.get("narracao") or {}).get("nome") or "FALTA (ou arquivo próprio: veja em status)")
    elif a.cmd == "voz":
        nome, dur = studio.windows_narration(pid)
        print(f"[OK] Narração pronta: audio/{nome} ({dur:.1f} s)")
    elif a.cmd == "prompts":
        fp = os.path.join(studio.project_dir(pid), "entrega", "prompts.txt")
        texto = studio.flow_kit(pid)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f:
            f.write(texto + "\n")
        print("[OK] Prompts gravados em " + fp)
    elif a.cmd == "codigo":
        quais = {int(x) for x in a.cenas.replace(" ", "").split(",") if x}
        out = studio.code_scenes(pid, a.arquivo, quais, a.previa, a.ia)
        if a.previa:
            print("[OK] Abra e confira (começo, meio e fim de cada cena):")
            for fp in out.values():
                print("  " + fp)
        else:
            print(f"[OK] {len(out)} cena(s) desenhada(s). Agora: python estudio.py montar {pid}")
    elif a.cmd == "arquivo":
        r = studio.import_file(pid, a.tipo, a.arquivo, a.cena, a.ia)
        print(f"[OK] Arquivo entregue: {r['pasta']}/{r['nome']}")
    elif a.cmd == "imagens":
        quais = {int(x) for x in a.cenas.replace(" ", "").split(",") if x}
        plan = studio.storyboard_plan(pid)
        cenas = [{"n": c["n"], "prompt": c["prompt"]} for c in plan["cenas"] if c["prompt"] and (
            c["n"] in quais if quais else not c.get("imagem") or "repetida" in (c.get("imagem_por") or ""))]
        if not cenas:
            raise ValueError("Nenhuma cena com prompt para gerar.")
        custo = studio.GM.price(studio.GM.default_model(), "1K") * len(cenas)
        if not a.sim:
            print(f"[CUSTO] {len(cenas)} imagem(ns) pelo Gemini: cerca de US$ {custo:.2f}. Nada foi gerado. "
                  "Pergunte à pessoa e, com o sim dela, repita com --sim.")
            return
        p = studio.get_project(pid)["projeto"]
        j = acompanhar(studio.start_images(pid, {"cenas": cenas, "proporcao": "16:9" if p["format"] == "longo" else "9:16"}))
        print(f"[OK] {j['text']}. Custo: US$ {j['cost']:.4f}")
    elif a.cmd == "narrar":
        texto = studio.narration_from_script(pid)["texto"]
        if not texto:
            raise ValueError("O roteiro ainda está vazio.")
        est = studio.FA.estimate(texto, studio.FA.default_model())
        if not a.sim:
            print(f"[CUSTO] Narração na Fish Audio, {est['caracteres']} caracteres: cerca de US$ {est['custo_usd']:.4f}. Nada foi "
                  "gerado. Pergunte à pessoa e, com o sim dela, repita com --sim.")
            return
        j = acompanhar(studio.start_tts(pid, {"texto": texto, "voz_id": a.voz}))
        print(f"[OK] Narração pronta: audio/{j['arquivo']}. Custo: US$ {j['cost']:.4f}")
    elif a.cmd == "montar":
        j = acompanhar(studio.assemble(pid, not a.sem_legenda, a.mesmo_assim))
        print("[OK] Vídeo pronto: " + os.path.join(studio.project_dir(pid), "render", j["arquivo"]))


def main():
    for saida in (sys.stdout, sys.stderr):
        try:
            saida.reconfigure(encoding="utf-8")
        except Exception:  # noqa
            pass
    a = args()
    from radar import db, studio
    db.init()
    studio.init()
    try:
        executar(a, studio)
    except KeyboardInterrupt:
        return 1
    except Exception as e:  # noqa
        print("[ERRO] " + str(e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
