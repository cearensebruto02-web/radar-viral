"""RADAR VIRAL GLOBAL - servidor local (só escuta em 127.0.0.1).

Rodar:  python server.py --fundo    (liga sem janela e abre o navegador; é o que o atalho usa)
        python server.py --parar    (desliga)
        python server.py            (roda nesta janela)
"""
import hashlib
import json
import mimetypes
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from radar import channel as CH  # noqa: E402
from radar import config, db, exporters, scanner, tracker  # noqa: E402
from radar import ponte, studio  # noqa: E402  (V3 - Estúdio Viral IA)
from radar import youtube as yt  # noqa: E402

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")


def dashboard():
    s = db.q("SELECT COUNT(*) n, COALESCE(SUM(quota_used),0) q FROM searches", one=True)
    appr = db.q("SELECT COUNT(DISTINCT channel_id) n FROM results WHERE rank>0", one=True)
    conf = db.q("SELECT COUNT(DISTINCT channel_id) n FROM results WHERE rank>0 AND category='confirmada'", one=True)
    mon = db.q("SELECT COUNT(*) n FROM monitored", one=True)
    al = db.q("SELECT COUNT(*) n FROM alerts WHERE seen=0", one=True)
    snaps = db.q("SELECT COUNT(*) n FROM snapshots", one=True)
    recent = db.q("SELECT id, ts, mode, filters, quota_used, status, n_candidates, n_approved "
                  "FROM searches ORDER BY ts DESC LIMIT 6")
    for r in recent:
        r["filters"] = json.loads(r["filters"] or "{}")
    top = []
    for r in db.q("SELECT r.data, r.search_id FROM results r JOIN searches s ON s.id=r.search_id "
                  "WHERE r.rank>0 ORDER BY s.ts DESC, r.score DESC LIMIT 60"):
        d = json.loads(r["data"])
        if any(t["channel"]["id"] == d["channel"]["id"] for t in top):
            continue
        d["search_id"] = r["search_id"]
        top.append(d)
        if len(top) >= 6:
            break
    top.sort(key=lambda d: d.get("score") or 0, reverse=True)
    return {"varreduras": s["n"], "cota_total": s["q"], "canais_aprovados": appr["n"],
            "confirmadas": conf["n"], "monitorados": mon["n"], "alertas_novos": al["n"],
            "snapshots": snaps["n"], "recentes": recent, "top": top}


def status():
    return {"has_key": config.has_key(), "cota_hoje": yt.quota_used_today(), "cota_limite": yt.quota_limit(),
            "dia_cota": yt.quota_day(), "ia": CH.ai_available(), "intervalo": tracker.interval_hours(),
            "env_existe": os.path.exists(config.ENV_PATH)}


def open_env():
    if not os.path.exists(config.ENV_PATH):
        shutil.copy(os.path.join(ROOT, ".env.example"), config.ENV_PATH)
    try:
        subprocess.Popen(["notepad.exe", config.ENV_PATH])
        return {"ok": True}
    except Exception as e:  # noqa
        return {"ok": False, "msg": str(e)}


class Handler(BaseHTTPRequestHandler):
    server_version = "RadarViralGlobal/1.0"

    def log_message(self, fmt, *args):
        if any(x in self.path for x in ("/api/job/", "/api/ai/", "/api/studio/job/", "/api/instalacao", "/versao")):
            return
        sys.stdout.write("[%s] %s\n" % (time.strftime("%H:%M:%S"), fmt % args))

    # ---------- helpers ----------
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_file_bytes(self, data, ctype, filename=None):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def _allowed(self, api):
        """Só a própria página do Radar conversa com o servidor. Sem isto, um site aberto no navegador poderia ler as
        pesquisas (apontando o endereço dele para este computador) ou gastar a cota do YouTube."""
        port = self.server.server_address[1]
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"} | ({"localhost", "127.0.0.1"} if port == 80 else set())
        if (self.headers.get("Host") or "").strip().lower() not in hosts:
            return False
        if not api:
            return True
        origin = self.headers.get("Origin")
        if origin and origin.lower() not in {"http://" + h for h in hosts}:
            return False
        # O navegador informa quem fez o pedido. "none" = a pessoa digitou o endereço. Programas locais não mandam isto.
        return self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none")

    # ---------- GET ----------
    def do_GET(self):
        try:
            u = urllib.parse.urlparse(self.path)
            p, qs = u.path, urllib.parse.parse_qs(u.query)
            if not self._allowed(p.startswith("/api/")):
                return self.send_json({"erro": "origem não permitida"}, 403)
            if not p.startswith("/api/"):
                return self.static(p)
            parts = p.strip("/").split("/")[1:]
            if p == "/api/instalacao":
                return self.send_json({"app": "radar-viral", "id": INSTALL_ID, "versao": CODE_VERSION})
            if p == "/api/status":
                return self.send_json(status())
            if p == "/api/dashboard":
                return self.send_json(dashboard())
            if p == "/api/options":
                return self.send_json({"paises": scanner.COUNTRIES, "idiomas": scanner.LANGS})
            if parts[0] == "job" and len(parts) == 2:
                j = scanner.JOBS.get(parts[1])
                return self.send_json(j or {"status": "desconhecido"}, 200 if j else 404)
            if parts[0] == "ai" and len(parts) == 2:
                j = CH.AI_JOBS.get(parts[1])
                return self.send_json(j or {"status": "desconhecido"}, 200 if j else 404)
            if p == "/api/searches":
                rows = db.q("SELECT id, ts, mode, filters, quota_used, status, n_candidates, n_approved, summary "
                            "FROM searches ORDER BY ts DESC LIMIT 200")
                for r in rows:
                    r["filters"] = json.loads(r["filters"] or "{}")
                    r["summary"] = json.loads(r["summary"] or "{}")
                return self.send_json(rows)
            if parts[0] == "search" and len(parts) == 2:
                sid = int(parts[1])
                s = db.q("SELECT * FROM searches WHERE id=?", (sid,), one=True)
                if not s:
                    return self.send_json({"erro": "busca não encontrada"}, 404)
                s["filters"] = json.loads(s["filters"] or "{}")
                s["summary"] = json.loads(s["summary"] or "{}")
                res = [json.loads(r["data"]) for r in db.q(
                    "SELECT data FROM results WHERE search_id=? AND rank>0 ORDER BY rank", (sid,))]
                for r in res:
                    r["vel_video"] = tracker.M.velocity("video", r["video"]["id"])
                    r["vel_channel"] = tracker.M.velocity("channel", r["channel"]["id"], "subs")
                rej = [json.loads(r["data"]) for r in db.q(
                    "SELECT data FROM results WHERE search_id=? AND rank=0 ORDER BY score DESC", (sid,))]
                mon = {r["channel_id"] for r in db.q("SELECT channel_id FROM monitored")}
                return self.send_json({"search": s, "results": res, "rejected": rej, "monitorados": list(mon)})
            if parts[0] == "channel" and len(parts) == 2:
                if not config.has_key():
                    return self.send_json({"erro": "Sem chave do YouTube configurada."}, 400)
                return self.send_json(CH.get_channel(parts[1], refresh=bool(qs.get("refresh"))))
            if parts[0] == "studio":  # V3 - Estúdio Viral IA
                return self.studio_get(parts[1:])
            if p == "/api/radar":
                return self.send_json(tracker.radar_overview())
            if parts[0] == "export" and len(parts) == 2:
                name, _, ext = parts[1].partition(".")
                sid = int(name)
                full = bool(qs.get("todos"))
                if ext == "csv":
                    return self.send_file_bytes(exporters.to_csv(sid, full), "text/csv; charset=utf-8",
                                                f"radar_{sid}.csv")
                if ext == "xlsx":
                    return self.send_file_bytes(exporters.to_xlsx(sid), "application/vnd.openxmlformats-"
                                                "officedocument.spreadsheetml.sheet", f"radar_{sid}.xlsx")
                if ext == "pdf":
                    return self.send_file_bytes(exporters.to_pdf(sid), "application/pdf", f"radar_{sid}.pdf")
                if ext == "json":
                    rows = [json.loads(r["data"]) for r in db.q(
                        "SELECT data FROM results WHERE search_id=? AND rank>0 ORDER BY rank", (sid,))]
                    return self.send_file_bytes(json.dumps(rows, ensure_ascii=False, indent=1).encode("utf-8"),
                                                "application/json", f"radar_{sid}.json")
            return self.send_json({"erro": "rota não encontrada"}, 404)
        except yt.ApiError as e:
            return self.send_json({"erro": str(e), "motivo": e.reason}, 400)
        except Exception as e:  # noqa
            traceback.print_exc()
            return self.send_json({"erro": "Erro interno: " + str(e)}, 500)

    # ---------- POST ----------
    def do_POST(self):
        if not self._allowed(True):
            return self.send_json({"erro": "origem não permitida"}, 403)
        try:
            p = urllib.parse.urlparse(self.path).path
            parts = p.strip("/").split("/")[1:]
            if parts[:1] == ["studio"] and len(parts) == 5 and parts[1] == "project" and parts[3] == "upload":
                return self.studio_upload(int(parts[2]), parts[4])  # V3: envio de mídia
            b = self.body()
            if p == "/api/desligar":
                if any(j["status"] == "rodando" for j in studio.JOBS.values()):
                    return self.send_json({"erro": "O Radar está terminando um trabalho do Estúdio. Tente daqui a pouco."}, 409)
                self.send_json({"ok": True})
                threading.Timer(0.3, self.server.shutdown).start()
                return
            if p == "/api/open-env":
                return self.send_json(open_env())
            if p == "/api/test-key":
                if not config.has_key():
                    return self.send_json({"ok": False, "erro": "Nenhuma chave no .env ainda."})
                m = yt.Meter()
                yt.test_key(m)
                return self.send_json({"ok": True, "cota": m.units})
            if p == "/api/estimate":
                return self.send_json(scanner.estimate_quota(b))
            if p == "/api/scan":
                if not config.has_key():
                    return self.send_json({"erro": "Configure a chave do YouTube no .env primeiro."}, 400)
                est = scanner.estimate_quota(b)
                if yt.quota_used_today() + est["max"] > yt.quota_limit():
                    return self.send_json({"erro": f"Cota insuficiente hoje: já foram usadas "
                                           f"{yt.quota_used_today()} de {yt.quota_limit()} unidades e esta "
                                           f"varredura pode gastar até {est['max']}."}, 400)
                for k in ("mode", "format", "age_days", "max_subs"):
                    if k not in b:
                        return self.send_json({"erro": f"filtro '{k}' faltando"}, 400)
                if b.get("country") == "BR":
                    return self.send_json({"erro": "O Brasil é sempre excluído do Radar."}, 400)
                job = scanner.start_scan(b)
                return self.send_json({"job": job["id"]})
            if parts[0] == "channel" and len(parts) == 3 and parts[2] == "monitor":
                cid = parts[1]
                if b.get("on", True):
                    db.x("INSERT OR IGNORE INTO monitored(channel_id,added_ts,title) VALUES(?,?,?)",
                         (cid, time.time(), b.get("title", "")))
                else:
                    db.x("DELETE FROM monitored WHERE channel_id=?", (cid,))
                return self.send_json({"ok": True})
            if parts[0] == "channel" and len(parts) == 3 and parts[2] == "ai":
                if not CH.ai_available():
                    return self.send_json({"erro": "Claude Code não encontrado nesta máquina."}, 400)
                return self.send_json({"job": CH.start_ai(parts[1])["id"]})
            if parts[0] == "studio":  # V3 - Estúdio Viral IA
                return self.studio_post(parts[1:], b)
            if p == "/api/snapshot/run":
                res = tracker.run_cycle()
                return self.send_json(res)
            if p == "/api/settings":
                h = int(b.get("intervalo", 12))
                if h not in (6, 12, 24):
                    return self.send_json({"erro": "intervalo deve ser 6, 12 ou 24"}, 400)
                db.set_setting("intervalo_snapshot", h)
                return self.send_json({"ok": True})
            if p == "/api/alerts/seen":
                db.x("UPDATE alerts SET seen=1")
                return self.send_json({"ok": True})
            if p == "/api/search/delete":
                sid = int(b.get("id"))
                db.x("DELETE FROM results WHERE search_id=?", (sid,))
                db.x("DELETE FROM searches WHERE id=?", (sid,))
                return self.send_json({"ok": True})
            return self.send_json({"erro": "rota não encontrada"}, 404)
        except yt.ApiError as e:
            return self.send_json({"erro": str(e), "motivo": e.reason}, 400)
        except Exception as e:  # noqa
            traceback.print_exc()
            return self.send_json({"erro": "Erro interno: " + str(e)}, 500)

    # ---------- V3: Estúdio Viral IA ----------
    def studio_get(self, a):
        try:
            if len(a) == 3 and a[0] == "project" and a[2] == "versao":  # a página confere se a IA entregou algo
                return self.send_json({"entregas": db.q("SELECT COUNT(*) n FROM studio_outputs WHERE project_id=?",
                                                        (int(a[1]),), one=True)["n"], "ia": ponte.status(int(a[1]))})
            if a == ["ia"]:
                return self.send_json(ponte.status())
            if not a:
                return self.send_json(studio.list_projects())
            if a[0] == "project" and len(a) == 2:
                return self.send_json(studio.get_project(int(a[1])))
            if a[0] == "tools":
                return self.send_json(studio.list_tools())
            if a == ["fish"]:
                return self.send_json(studio.fish_status())
            if a == ["gemini"]:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                return self.send_json(studio.gemini_status(check=(qs.get("check") or [""])[0] == "1"))
            if a == ["fish", "voices"]:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                g = lambda k: (qs.get(k) or [""])[0]  # noqa: E731
                return self.send_json(studio.FA.voices(g("q"), g("lang"), g("mine") == "1", int(g("page") or 1)))
            if a[0] == "project" and len(a) == 3 and a[2] == "flow-kit":
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                try:
                    txt = studio.flow_kit(int(a[1]), (qs.get("extra") or [""])[0][:500])
                except ValueError as e:
                    return self.send_json({"erro": str(e)}, 400)
                return self.send_file_bytes(txt.encode("utf-8"), "text/plain; charset=utf-8",
                                            f"kit_flow_projeto_{int(a[1])}.txt")
            if a[0] == "project" and len(a) == 3 and a[2] == "storyboard-plan":
                return self.send_json(studio.storyboard_plan(int(a[1])))
            if a[0] == "project" and len(a) == 3 and a[2] == "narration-text":
                return self.send_json(studio.narration_from_script(int(a[1])))
            if a[0] == "project" and len(a) == 5 and a[2] == "file":
                fp = studio.media_path(int(a[1]), a[3], urllib.parse.unquote(a[4]))
                with open(fp, "rb") as f:
                    data = f.read()
                return self.send_file_bytes(data, mimetypes.guess_type(fp)[0] or "application/octet-stream")
            if a[0] == "job" and len(a) == 2:
                j = studio.JOBS.get(a[1])
                return self.send_json(j or {"status": "desconhecido"}, 200 if j else 404)
            return self.send_json({"erro": "rota não encontrada"}, 404)
        except LookupError as e:
            return self.send_json({"erro": str(e)}, 404)
        except studio.FA.FishError as e:
            return self.send_json({"erro": str(e)}, 400)

    def studio_upload(self, pid, folder):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        n = int(self.headers.get("Content-Length") or 0)
        if n > studio.UPLOAD_MAX:
            return self.send_json({"erro": "Arquivo maior que 40 MB."}, 413)
        data = self.rfile.read(n) if n else b""
        try:
            cena = (qs.get("cena") or [None])[0]
            return self.send_json(studio.save_upload(pid, folder, (qs.get("nome") or [""])[0], data,
                                                     int(cena) if cena else None))
        except LookupError as e:
            return self.send_json({"erro": str(e)}, 404)
        except ValueError as e:
            return self.send_json({"erro": str(e)}, 400)

    def studio_post(self, a, b):
        try:
            if a == ["project"]:
                return self.send_json(studio.create_project(b))
            if a == ["tools"]:
                return self.send_json(studio.add_tool(b))
            if a == ["fish", "estimate"]:
                return self.send_json(studio.FA.estimate(b.get("texto") or "", b.get("modelo") or studio.FA.default_model()))
            if len(a) >= 3 and a[0] == "project":
                pid, act = int(a[1]), a[2]
                if act == "update":
                    return self.send_json(studio.update_project(pid, b))
                if act == "images":
                    return self.send_json({"job": studio.start_images(pid, b)["id"]})
                if act == "render":
                    return self.send_json({"job": studio.start_render(pid, b)["id"]})
                if act == "tts":
                    return self.send_json({"job": studio.start_tts(pid, b)["id"]})
                if act == "usage":
                    return self.send_json(studio.add_usage(pid, b))
                if act == "pedido":
                    if b.get("ia"):
                        ponte.choose(str(b["ia"]))
                    return self.send_json(studio.write_request(pid, str(b.get("instrucao") or ""), b.get("etapa") or None,
                                                                bool(b.get("interno"))))
                if act == "stage" and len(a) == 4:
                    return self.send_json(studio.update_stage(pid, a[3], b))
                if act == "stage" and len(a) == 5 and a[4] == "claude":
                    j = studio.start_claude(pid, a[3], b.get("instrucao", ""), bool(b.get("force")))
                    return self.send_json({"job": j["id"]})
            return self.send_json({"erro": "rota não encontrada"}, 404)
        except LookupError as e:
            return self.send_json({"erro": str(e)}, 404)
        except PermissionError as e:
            return self.send_json({"erro": str(e), "orcamento": True}, 402)
        except (ValueError, KeyError, TypeError) as e:
            return self.send_json({"erro": "Dados inválidos: " + str(e)}, 400)
        except RuntimeError as e:
            return self.send_json({"erro": str(e)}, 400)
        except studio.FA.FishError as e:
            return self.send_json({"erro": str(e)}, 400)
        except studio.MT.MontageError as e:
            return self.send_json({"erro": str(e)}, 400)

    # ---------- arquivos estáticos ----------
    def static(self, p):
        if p in ("", "/"):
            p = "/index.html"
        fp = os.path.normpath(os.path.join(config.WEB_DIR, p.lstrip("/")))
        if not fp.startswith(config.WEB_DIR) or not os.path.isfile(fp):
            fp = os.path.join(config.WEB_DIR, "index.html")
        with open(fp, "rb") as f:
            data = f.read()
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def port_in_use(port):
    """Tenta ocupar a porta. Conectar seria lento: no Windows, uma porta livre demora 2 s para recusar."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if os.name == "nt":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            return False
        except OSError:
            return True


# Cada pasta instalada tem a sua identidade. Sem isso, a segunda instalação da mesma máquina abriria a tela da primeira.
INSTALL_ID = hashlib.sha256(os.path.normcase(os.path.realpath(ROOT)).encode("utf-8")).hexdigest()[:16]


def _code_version():
    h = hashlib.sha256()
    for pasta in (ROOT, os.path.join(ROOT, "radar")):
        for nome in sorted(os.listdir(pasta)):
            if nome.endswith(".py"):
                with open(os.path.join(pasta, nome), "rb") as f:
                    h.update(f.read())
    return h.hexdigest()[:12]


CODE_VERSION = _code_version()


def _ask(port, path, data=None):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=None if data is None else json.dumps(data).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=2) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa  (versão antiga do Radar, outro programa ou nada)
        return {}


def stop(port):
    """Desliga este Radar e espera a porta ficar livre."""
    if not _ask(port, "/api/desligar", {}).get("ok"):
        return False
    for _ in range(40):
        if not port_in_use(port):
            return True
        time.sleep(0.25)
    return False


def find_running(first):
    """Porta em que esta instalação já está ligada, ou None."""
    for port in range(first, first + 20):
        if port_in_use(port) and _ask(port, "/api/instalacao").get("id") == INSTALL_ID:
            return port
    return None


def choose_port(first):
    """(porta, já_aberto). Se esta instalação estiver ligada em uma versão antiga, desliga para a nova entrar no lugar."""
    port = find_running(first)
    if port and (_ask(port, "/api/instalacao").get("versao") == CODE_VERSION or not stop(port)):
        return port, True
    free = port or next((x for x in range(first, first + 20) if not port_in_use(x)), None)
    if free is None:
        raise SystemExit(f"Nenhuma porta livre entre {first} e {first + 19}. Troque PORTA= no arquivo .env.")
    return free, False


def background():
    """Liga o Radar sem janela: fechar o terminal, ou a IA que instalou, não desliga o programa."""
    wanted = int(config.get("PORTA") or 8777)
    port, already = choose_port(wanted)
    if not already:
        exe, args = sys.executable, [os.path.join(ROOT, "server.py"), "--no-browser", "--sem-janela"]
        if os.name == "nt":
            w = os.path.join(os.path.dirname(exe), "pythonw.exe")
            exe = w if os.path.isfile(w) else exe
            base = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
            try:
                subprocess.Popen([exe, *args], cwd=ROOT, creationflags=base | subprocess.CREATE_BREAKAWAY_FROM_JOB)
            except OSError:
                subprocess.Popen([exe, *args], cwd=ROOT, creationflags=base)
        else:
            subprocess.Popen([exe, *args], cwd=ROOT, start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port = None
        for _ in range(60):
            time.sleep(0.25)
            port = find_running(wanted)
            if port:
                break
        if not port:
            print("[ERRO] O Radar não ligou. Veja o motivo em data/radar-servidor.log")
            return 1
    print(f"[OK] Radar Viral ligado em http://localhost:{port}")
    if "--no-browser" not in sys.argv:
        webbrowser.open(f"http://localhost:{port}")
    return 0


def main():
    # Sem janela (pythonw): não há console. Grava o registro num arquivo em vez de cair.
    if sys.stdout is None or sys.stderr is None or "--sem-janela" in sys.argv:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        log = open(os.path.join(config.DATA_DIR, "radar-servidor.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log
        # Sem console, o Windows abriria uma janela preta para cada programa chamado (claude, ffmpeg).
        if os.name == "nt":
            _popen_init = subprocess.Popen.__init__

            def _sem_janela(self, *a, **k):
                if not k.get("creationflags", 0) & subprocess.CREATE_NEW_CONSOLE:  # a IA de terminal precisa da janela dela
                    k["creationflags"] = k.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
                _popen_init(self, *a, **k)
            subprocess.Popen.__init__ = _sem_janela
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    wanted = int(config.get("PORTA") or 8777)
    port, already = choose_port(wanted)
    url = f"http://localhost:{port}"
    if port != wanted and not already:
        print(f"A porta {wanted} já está em uso (outro Radar ou outro programa). Vou usar a {port}.")
    if already:
        print(f"O Radar já está aberto em {url}")
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        return
    db.init()
    studio.init()
    db.cache_purge()
    tracker.start_scheduler()
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("=" * 56)
    print("  RADAR VIRAL GLOBAL rodando em " + url)
    print("  Chave do YouTube: " + ("configurada" if config.has_key() else "NÃO configurada (veja o README)"))
    print("  Para fechar: feche esta janela ou aperte Ctrl+C")
    print("=" * 56)
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        try:
            saida.reconfigure(encoding="utf-8")
        except Exception:  # noqa
            pass
    if "--fundo" in sys.argv:
        sys.exit(background())
    if "--parar" in sys.argv:
        ligado = find_running(int(config.get("PORTA") or 8777))
        print("O Radar já estava desligado." if not ligado else "[OK] Radar desligado." if stop(ligado) else
              "[ERRO] Não consegui desligar agora. Se ele estiver montando um vídeo, espere terminar.")
        sys.exit(0)
    main()
