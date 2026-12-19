"""Varreduras: Modo A (canais), Modo B (vídeos virais), Modo C (nichos).

Todo resultado passa pelo pipeline de 10 etapas antes de aparecer.
Nada é inventado: tudo vem da API oficial ou dos nossos próprios snapshots.
"""
import collections
import datetime as dt
import json
import re
import threading
import time
import traceback
import uuid

from . import db, metrics as M, youtube as yt

MAX_APPROVED = 20
MAX_CHANNELS_ANALYZED = 60

STEPS = ["Vídeo existe", "Data", "Views", "Tamanho do canal", "País", "Views/inscritos",
         "Comparação com o próprio canal", "Sinais de crescimento", "Nota", "Aprovar ou descartar"]

COUNTRIES = {
    "US": "Estados Unidos", "GB": "Reino Unido", "CA": "Canadá", "AU": "Austrália", "IE": "Irlanda",
    "NZ": "Nova Zelândia", "IN": "Índia", "PH": "Filipinas", "NG": "Nigéria", "ZA": "África do Sul",
    "MX": "México", "AR": "Argentina", "CO": "Colômbia", "CL": "Chile", "PE": "Peru", "ES": "Espanha",
    "PT": "Portugal", "FR": "França", "DE": "Alemanha", "IT": "Itália", "NL": "Holanda",
    "BE": "Bélgica", "CH": "Suíça", "AT": "Áustria", "SE": "Suécia", "NO": "Noruega",
    "DK": "Dinamarca", "FI": "Finlândia", "PL": "Polônia", "RU": "Rússia", "UA": "Ucrânia",
    "TR": "Turquia", "SA": "Arábia Saudita", "AE": "Emirados Árabes", "EG": "Egito", "IL": "Israel",
    "JP": "Japão", "KR": "Coreia do Sul", "TW": "Taiwan", "HK": "Hong Kong", "SG": "Singapura",
    "ID": "Indonésia", "MY": "Malásia", "TH": "Tailândia", "VN": "Vietnã", "PK": "Paquistão",
    "BD": "Bangladesh", "KE": "Quênia", "BR": "Brasil",
}
LANGS = {"en": "Inglês", "es": "Espanhol", "fr": "Francês", "de": "Alemão", "it": "Italiano",
         "pt": "Português", "ja": "Japonês", "ko": "Coreano", "hi": "Hindi", "id": "Indonésio",
         "ar": "Árabe", "ru": "Russo", "tr": "Turco", "vi": "Vietnamita", "th": "Tailandês",
         "pl": "Polonês", "nl": "Holandês", "zh": "Chinês"}

STOP = set("""a an the and or of to in on for with at by from is are was were be been it its this that
these those my your our their his her you we they i me he she them as so if not no yes do does did
how what why who when where which vs versus into out up down over under about after before new best
top ever most more less very just only all any some one two three first last day days week video
videos shorts short shorts. official full part ep episode live today now get got make made watch
de da do das dos e o os as um uma para por com em no na nos nas que se el la los las y en un una
por con del al es le les des et du un une pour avec sur dans der die das und mit von zu ist den
im ein eine il lo gli e di per con non che""".split())


def _iso(ts):
    return dt.datetime.utcfromtimestamp(ts).strftime("%Y-%m-%dT%H:%M:%SZ")


def estimate_quota(f):
    pages = int(f.get("depth", 2))
    extra = 200 if f.get("mode") == "C" else 0
    base = pages * 100 + extra
    # videos/channels em lotes de 50 + 1 playlistItems por canal analisado + lotes de vídeos
    return {"min": base + 5, "max": base + MAX_CHANNELS_ANALYZED + 30}


# ---------------- tarefas em segundo plano ----------------
JOBS = {}


def start_scan(filters):
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "status": "rodando", "log": [], "search_id": None, "error": None,
           "started": time.time(), "quota": 0}
    JOBS[jid] = job
    threading.Thread(target=_run, args=(job, filters), daemon=True).start()
    return job


def _run(job, filters):
    def log(msg):
        job["log"].append({"t": round(time.time() - job["started"], 1), "msg": msg})

    meter = yt.Meter()
    sid = db.x("INSERT INTO searches(ts,mode,filters,status) VALUES(?,?,?,?)",
               (time.time(), filters.get("mode"), json.dumps(filters, ensure_ascii=False), "rodando"))
    job["search_id"] = sid
    try:
        summary = run_scan(filters, meter, log, sid)
        db.x("UPDATE searches SET status=?, quota_used=?, n_candidates=?, n_approved=?, summary=? "
             "WHERE id=?", ("ok", meter.units, summary["candidatos"], summary["aprovados"],
                            json.dumps(summary, ensure_ascii=False), sid))
        job["status"] = "ok"
        log(f"Pronto. Cota gasta nesta varredura: {meter.units} unidades.")
    except yt.ApiError as e:
        job["status"], job["error"] = "erro", str(e)
        log("ERRO: " + str(e))
        db.x("UPDATE searches SET status=?, quota_used=?, summary=? WHERE id=?",
             ("erro", meter.units, json.dumps({"erro": str(e), "cota": meter.as_dict()},
                                              ensure_ascii=False), sid))
    except Exception as e:  # noqa
        traceback.print_exc()
        job["status"], job["error"] = "erro", "Erro interno: " + str(e)
        log("ERRO interno: " + str(e))
        db.x("UPDATE searches SET status=?, quota_used=?, summary=? WHERE id=?",
             ("erro", meter.units, json.dumps({"erro": str(e)}, ensure_ascii=False), sid))
    job["quota"] = meter.units


# ---------------- pipeline ----------------
class Cand:
    def __init__(self, vid):
        self.vid = vid
        self.steps = []
        self.failed = None   # motivo do descarte
        self.insufficient = None
        self.video = None
        self.channel = None
        self.data = {}

    def step(self, i, ok, msg):
        self.steps.append({"n": i, "etapa": STEPS[i - 1], "ok": ok, "msg": msg})
        if ok is False and not self.failed:
            self.failed = f"Etapa {i} ({STEPS[i - 1]}): {msg}"
        return ok


def _search_params(f, q=None, duration=None):
    now = time.time()
    p = {"publishedAfter": _iso(now - int(f["age_days"]) * 86400), "order": f.get("order", "viewCount"),
         "q": q if q is not None else (f.get("niche") or "").strip(), "safeSearch": "moderate"}
    if f.get("country") not in ("", None, "WORLD"):
        p["regionCode"] = f["country"]
    if f.get("language"):
        p["relevanceLanguage"] = f["language"]
    if duration:
        p["videoDuration"] = duration
    return p


def _collect_ids(f, meter, log, q=None, pages=None):
    pages = pages or int(f.get("depth", 2))
    fmt = f.get("format", "ambos")
    if fmt == "shorts":
        return yt.search_videos(_search_params(f, q, "short"), pages, meter, log)
    if fmt == "longos":
        ids = yt.search_videos(_search_params(f, q, "medium"), max(1, (pages + 1) // 2), meter, log)
        if pages > 1:
            ids += [i for i in yt.search_videos(_search_params(f, q, "long"), pages // 2, meter, log)
                    if i not in ids]
        return ids
    return yt.search_videos(_search_params(f, q), pages, meter, log)


def _prefilter(ids, f, meter, log, seen):
    """Etapas 1 a 6 (dados do vídeo e do canal). Retorna candidatos."""
    ids = [i for i in ids if i not in seen]
    seen.update(ids)
    vids = yt.videos(ids, meter)
    log(f"videos.list: {len(vids)} de {len(ids)} vídeos retornados (lotes de 50)")
    cands = []
    now = time.time()
    for vid in ids:
        c = Cand(vid)
        cands.append(c)
        v = vids.get(vid)
        if not v:
            c.step(1, False, "o vídeo não existe mais ou está privado")
            continue
        vf = M.video_facts(v, now)
        c.video, c.raw = vf, v
        if vf["privacy"] != "public":
            c.step(1, False, f"vídeo {vf['privacy']}")
            continue
        if vf["live"] != "none":
            c.step(1, False, "transmissão ao vivo/agendada, não é vídeo comum")
            continue
        c.step(1, True, "existe e é público")
        if vf["age_days"] > int(f["age_days"]) + 0.5:
            c.step(2, False, f"publicado há {vf['age_days']:.1f} dias (limite {f['age_days']})")
            continue
        c.step(2, True, f"publicado há {vf['age_days']:.1f} dias")
        mv = int(f.get("min_views") or 0)
        if vf["views"] is None:
            c.step(3, False, "views ocultas")
            continue
        if vf["views"] < mv:
            c.step(3, False, f"{vf['views']:,} views (mínimo {mv:,})".replace(",", "."))
            continue
        cls, ev = M.classify_short(v)
        vf["short_class"], vf["short_evidence"] = cls, ev
        fmt = f.get("format", "ambos")
        if fmt == "shorts" and cls == "longo":
            c.step(3, False, "formato: é vídeo longo e o filtro pede Shorts")
            continue
        if fmt == "longos" and cls in ("confirmado", "provavel"):
            c.step(3, False, "formato: é Short e o filtro pede vídeos longos")
            continue
        lang = (f.get("language") or "").lower()
        if lang and vf["lang"] and not vf["lang"].lower().startswith(lang):
            c.step(3, False, f"idioma declarado do vídeo é '{vf['lang']}', filtro pede '{lang}'")
            continue
        c.step(3, True, f"{vf['views']:,} views".replace(",", "."))

    alive = [c for c in cands if not c.failed]
    chans = yt.channels({c.video["channel_id"] for c in alive}, meter)
    log(f"channels.list: {len(chans)} canais consultados (lotes de 50)")
    maxs = int(f.get("max_subs") or 100000)
    target = f.get("country") or "WORLD"
    for c in alive:
        ch = chans.get(c.video["channel_id"])
        if not ch:
            c.step(4, False, "canal não encontrado")
            continue
        cf = M.channel_facts(ch)
        c.channel, c.raw_channel = cf, ch
        if cf["subs_hidden"]:
            c.step(4, None, "o canal esconde o número de inscritos")
            c.insufficient = "inscritos ocultos"
        elif cf["subs"] is not None and cf["subs"] > maxs:
            c.step(4, False, f"{cf['subs']:,} inscritos (máximo {maxs:,})".replace(",", "."))
            continue
        else:
            c.step(4, True, f"{(cf['subs'] or 0):,} inscritos".replace(",", "."))
        country = cf["country"]
        if country == "BR":
            c.step(5, False, "canal declara país Brasil (sempre excluído)")
            continue
        if target != "WORLD":
            if not country:
                c.step(5, False, f"localização não confirmada: o canal não declara país, "
                       f"não dá para provar que é de {COUNTRIES.get(target, target)}")
                continue
            if country != target:
                c.step(5, False, f"canal declara {COUNTRIES.get(country, country)}, filtro pede "
                       f"{COUNTRIES.get(target, target)}")
                continue
            c.step(5, True, f"país declarado: {COUNTRIES.get(country, country)}")
        else:
            if not country:
                if not f.get("include_unknown", True):
                    c.step(5, False, "localização não confirmada (canal sem país declarado)")
                    continue
                c.step(5, None, "localização não confirmada: o canal não declara país "
                       "(idioma não prova país)")
            else:
                c.step(5, True, f"país declarado: {COUNTRIES.get(country, country)} (fora do Brasil)")
        subs = cf["subs"]
        if subs:
            r = c.video["views"] / subs
            c.data["views_subs"] = round(r, 3)
            if r < 0.3:
                c.step(6, False, f"{r:.2f} views por inscrito (mínimo 0,3)")
                continue
            c.step(6, True, f"{r:.2f} views por inscrito")
        else:
            c.data["views_subs"] = None
            c.step(6, None, "não dá para calcular (inscritos ocultos ou zero)")
    return cands


def _keywords(text):
    words = re.findall(r"[^\W\d_]{3,}", (text or "").lower())
    return [w for w in words if w not in STOP]


def _expand_niches(cands, f, meter, log, seen):
    """Modo C: descobre palavras-chave em comum entre canais pequenos e busca nelas."""
    alive = [c for c in cands if not c.failed and c.channel]
    freq = collections.Counter()
    for ch_id in {c.channel["id"] for c in alive}:
        words = set()
        for c in alive:
            if c.channel["id"] == ch_id:
                words.update(_keywords(c.video["title"] + " " + " ".join(c.video["tags"][:8])))
        freq.update(words)
    niche_words = set(_keywords(f.get("niche", "")))
    top = [w for w, n in freq.most_common(30) if n >= 2 and w not in niche_words][:2]
    if not top:
        log("Modo C: nenhuma palavra repetida entre canais para expandir a busca")
        return []
    log("Modo C: expandindo a busca nos termos emergentes: " + ", ".join(top))
    extra = []
    for w in top:
        q = (f.get("niche", "") + " " + w).strip()
        extra += _prefilter(_collect_ids(f, meter, log, q=q, pages=1), f, meter, log, seen)
    return extra


def _analyze(cands, f, meter, log):
    """Etapas 7 a 10: compara com o próprio canal, crescimento, nota, decisão."""
    alive = [c for c in cands if not c.failed and c.channel]
    mode = f.get("mode", "A")
    per_channel = 2 if mode == "B" else 1
    alive.sort(key=lambda c: (c.data.get("views_subs") or 0), reverse=True)
    picked, count = [], collections.Counter()
    for c in alive:
        if count[c.channel["id"]] >= per_channel:
            c.step(7, False, "outro vídeo melhor deste mesmo canal já foi selecionado")
            continue
        count[c.channel["id"]] += 1
        picked.append(c)
    chan_ids = list(dict.fromkeys(c.channel["id"] for c in picked))
    if len(chan_ids) > MAX_CHANNELS_ANALYZED:
        cut = set(chan_ids[MAX_CHANNELS_ANALYZED:])
        for c in picked:
            if c.channel["id"] in cut:
                c.step(7, False, f"fora dos {MAX_CHANNELS_ANALYZED} canais com melhor views/inscritos "
                       "(limite para poupar cota)")
        picked = [c for c in picked if not c.failed]
        chan_ids = chan_ids[:MAX_CHANNELS_ANALYZED]
    log(f"Analisando os últimos 20 vídeos de {len(chan_ids)} canais (playlistItems.list, 1 unidade cada)")
    uploads = {}
    for cid in chan_ids:
        raw = next(c.raw_channel for c in picked if c.channel["id"] == cid)
        uploads[cid] = yt.latest_upload_ids(raw, 20, meter)
    all_ids = list(dict.fromkeys(i for ids in uploads.values() for i in ids))
    recent = yt.videos(all_ids, meter)
    log(f"videos.list: {len(recent)} vídeos recentes carregados para comparação")

    for c in picked:
        cid = c.channel["id"]
        rv = [M.video_facts(recent[i]) for i in uploads.get(cid, []) if i in recent]
        base = M.channel_baseline(rv, exclude_id=c.vid)
        c.data["baseline"] = base
        c.data["recent"] = [{k: v[k] for k in ("id", "title", "views", "published", "duration_s",
                                                "thumb", "views_per_day")} for v in rv[:20]]
        if base.get("n", 0) < 5:
            c.step(7, None, f"só {base.get('n', 0)} outros vídeos públicos para comparar (mín. 5)")
            c.insufficient = c.insufficient or "poucos vídeos para comparar"
            c.data["vs_channel"] = None
        else:
            ratio = c.video["views"] / base["median_views"] if base["median_views"] else None
            c.data["vs_channel"] = round(ratio, 2) if ratio else None
            if ratio is None:
                c.step(7, None, "mediana do canal é zero")
            elif ratio < 1.5:
                c.step(7, False, f"{ratio:.1f}x a mediana do canal (precisa ≥ 1,5x)")
                continue
            else:
                c.step(7, True, f"{ratio:.1f}x a mediana dos outros {base['n']} vídeos")
        vv = M.velocity("video", c.vid)
        vc = M.velocity("channel", cid, "subs")
        c.data["vel_video"], c.data["vel_channel"] = vv, vc
        if vv.get("confirmed"):
            c.step(8, True, f"medido entre snapshots: {vv['per_hour']:.0f} views/hora")
        elif base.get("trend") and base["trend"] > 1.2:
            c.step(8, True, f"vídeos recentes fazem {base['trend']:.1f}x as views/dia dos anteriores; "
                   "velocidade ainda não confirmada por snapshot")
        else:
            c.step(8, None, "velocidade ainda não confirmada (1º snapshot será tirado agora)")
        total, comp = M.score(c.video, c.channel, base, vv, vc)
        c.data["score"], c.data["components"] = total, comp
        c.step(9, True, f"nota {total:.0f}/100")
        country_ok = bool(c.channel["country"]) and c.channel["country"] != "BR"
        ratio = c.data.get("vs_channel") or 0
        if c.insufficient:
            c.data["category"] = "dados_insuficientes"
            c.step(10, None, "dados insuficientes: " + c.insufficient)
        elif total >= 60 and country_ok and ratio >= 3 and (c.data.get("views_subs") or 0) >= 1:
            c.data["category"] = "confirmada"
            c.step(10, True, "APROVADA: oportunidade confirmada")
        elif total >= 40:
            c.data["category"] = "promissora"
            why = []
            if not country_ok:
                why.append("país não confirmado")
            if total < 60:
                why.append("nota abaixo de 60")
            if ratio < 3:
                why.append("menos de 3x a mediana do canal")
            if (c.data.get("views_subs") or 0) < 1:
                why.append("menos de 1 view por inscrito")
            c.step(10, True, "APROVADA como promissora" + (" (" + ", ".join(why) + ")" if why else ""))
        else:
            c.step(10, False, f"nota {total:.0f} abaixo de 40")
    return picked


def _serialize(c):
    d = dict(c.data)
    d["video"], d["channel"], d["steps"] = c.video, c.channel, c.steps
    d["motivo_descarte"] = c.failed
    if c.failed:
        d["category"] = "descartada"
    d.setdefault("category", "descartada")
    d.setdefault("score", None)
    return d


def _niches(results, f):
    groups = collections.defaultdict(list)
    for r in results:
        words = set(_keywords(r["video"]["title"] + " " + " ".join(r["video"].get("tags", [])[:8])
                              + " " + (r["channel"].get("keywords") or "")[:200]))
        for w in words:
            groups[w].append(r)
    out = []
    for w, rs in groups.items():
        chans = {r["channel"]["id"] for r in rs}
        if len(chans) < 2:
            continue
        avg = sum(r["score"] or 0 for r in rs) / len(rs)
        countries = collections.Counter(r["channel"]["country"] or "não confirmado" for r in rs)
        out.append({"nicho": w, "canais": len(chans), "nota_media": round(avg, 1),
                    "views_inscritos_media": round(sum(r.get("views_subs") or 0 for r in rs) / len(rs), 2),
                    "paises": dict(countries.most_common(5)),
                    "exemplos": [{"canal": r["channel"]["title"], "canal_id": r["channel"]["id"],
                                  "video": r["video"]["title"], "video_id": r["video"]["id"]}
                                 for r in rs[:4]]})
    out.sort(key=lambda n: (n["canais"] * n["nota_media"]), reverse=True)
    return out[:10]


def run_scan(f, meter, log, sid):
    f = dict(f)
    f["limit"] = min(int(f.get("limit") or 10), MAX_APPROVED)
    log(f"Modo {f.get('mode')} | formato {f.get('format')} | até {f.get('age_days')} dias | "
        f"até {int(f.get('max_subs')):,} inscritos".replace(",", "."))
    seen = set()
    ids = _collect_ids(f, meter, log)
    cands = _prefilter(ids, f, meter, log, seen)
    if f.get("mode") == "C":
        cands += _expand_niches(cands, f, meter, log, seen)
    _analyze(cands, f, meter, log)

    results = [_serialize(c) for c in cands]
    approved = sorted([r for r in results if r["category"] in ("confirmada", "promissora")],
                      key=lambda r: (r["category"] == "confirmada", r["score"] or 0), reverse=True)

    # verificação opcional do /shorts/ só nos aprovados (sem seguir redirecionamento)
    final = []
    for r in approved:
        if len(final) >= f["limit"]:
            break
        v = r["video"]
        if f.get("check_shorts", True) and v.get("duration_s") is not None and v["duration_s"] <= M.SHORT_MAX_SECONDS:
            chk = M.check_shorts_url(v["id"])
            raw = {"contentDetails": {"duration": f"PT{v['duration_s']}S"},
                   "snippet": {"title": v["title"], "tags": v.get("tags", [])},
                   "player": {}}
            cls, ev = M.classify_short(raw, chk)
            if chk is None:
                ev.append("checagem /shorts/ inconclusiva")
                cls = v["short_class"]
            ev = list(dict.fromkeys(v.get("short_evidence", []) + ev))
            v["short_class"], v["short_evidence"] = cls, ev
            if f.get("format") == "shorts" and cls == "longo":
                r["category"] = "descartada"
                r["motivo_descarte"] = "Etapa 10: /shorts/ redirecionou para /watch, não é Short"
                continue
            if f.get("format") == "longos" and cls == "confirmado":
                r["category"] = "descartada"
                r["motivo_descarte"] = "Etapa 10: confirmado como Short e o filtro pede longos"
                continue
        final.append(r)
    approved_ids = {id(r) for r in final}
    for r in approved:
        if id(r) not in approved_ids and r["category"] != "descartada":
            r["fora_do_limite"] = True

    # snapshot no momento da descoberta + passa a acompanhar os aprovados
    for r in final:
        v, ch = r["video"], r["channel"]
        M.take_snapshot("video", v["id"], v["views"], v["likes"], v["comments"])
        M.take_snapshot("channel", ch["id"], ch["total_views"], None, None, ch["subs"], ch["video_count"])
        db.x("INSERT OR IGNORE INTO tracked_videos(video_id,channel_id,added_ts) VALUES(?,?,?)",
             (v["id"], ch["id"], time.time()))
        db.x("INSERT OR REPLACE INTO channels(id,data,updated) VALUES(?,?,?)",
             (ch["id"], json.dumps(ch, ensure_ascii=False), time.time()))
        r["vel_video"] = M.velocity("video", v["id"])
        r["vel_channel"] = M.velocity("channel", ch["id"], "subs")
    log(f"Snapshot tirado de {len(final)} vídeos e canais aprovados")

    rows = []
    for rank, r in enumerate(final, 1):
        r["rank"] = rank
        rows.append((sid, rank, r["channel"]["id"], r["video"]["id"], r["score"], r["category"],
                     json.dumps(r, ensure_ascii=False)))
    rejected = [r for r in results if id(r) not in approved_ids]
    rejected.sort(key=lambda r: r.get("score") or 0, reverse=True)
    for r in rejected[:400]:
        if r["category"] in ("confirmada", "promissora"):
            r["category"] = "excedente"
        slim = {"video": r.get("video"), "channel": r.get("channel"), "steps": r["steps"],
                "motivo_descarte": r.get("motivo_descarte"), "category": r["category"],
                "score": r.get("score"), "views_subs": r.get("views_subs"),
                "vs_channel": r.get("vs_channel")}
        rows.append((sid, 0, (r.get("channel") or {}).get("id"), (r.get("video") or {}).get("id") or "",
                     r.get("score"), r["category"], json.dumps(slim, ensure_ascii=False)))
    db.many("INSERT INTO results(search_id,rank,channel_id,video_id,score,category,data) "
            "VALUES(?,?,?,?,?,?,?)", rows)

    cats = collections.Counter(r["category"] for r in results)
    summary = {"candidatos": len(results), "aprovados": len(final),
               "confirmadas": sum(1 for r in final if r["category"] == "confirmada"),
               "promissoras": sum(1 for r in final if r["category"] == "promissora"),
               "dados_insuficientes": cats.get("dados_insuficientes", 0),
               "descartadas": sum(1 for r in results if r["category"] == "descartada"),
               "cota": meter.as_dict()}
    if f.get("mode") == "C":
        pool = [r for r in results if r["category"] in ("confirmada", "promissora", "excedente",
                                                       "dados_insuficientes") and r.get("score")]
        summary["nichos"] = _niches(pool, f)
        log(f"Modo C: {len(summary['nichos'])} nichos em ascensão identificados")
    log(f"{len(results)} candidatos analisados | {len(final)} aprovados | "
        f"{summary['descartadas']} descartados com motivo")
    return summary
