"""Cliente da YouTube Data API v3 com controle de cota, cache e lotes de 50.

Custos oficiais usados aqui:
  search.list          = 100 unidades por chamada
  videos.list          = 1 unidade por chamada (até 50 IDs)
  channels.list        = 1 unidade por chamada (até 50 IDs)
  playlistItems.list   = 1 unidade por chamada (até 50 itens)
  i18nRegions.list     = 1 unidade (usado só para testar a chave)
A chave nunca sai do backend e nunca é gravada em log nem no cache.
"""
import datetime as dt
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request

from . import config, db

BASE = "https://www.googleapis.com/youtube/v3/"
COST = {"search": 100, "videos": 1, "channels": 1, "playlistItems": 1, "i18nRegions": 1}


class ApiError(Exception):
    def __init__(self, msg, reason=""):
        super().__init__(msg)
        self.reason = reason


class QuotaError(ApiError):
    pass


# ---------------- cota diária (zera à meia-noite do horário do Pacífico) -------
def _pacific_now():
    now = dt.datetime.utcnow()
    y = now.year
    # horário de verão dos EUA: 2º domingo de março até 1º domingo de novembro (2h local)
    march = dt.datetime(y, 3, 8)
    dst_start = march + dt.timedelta(days=(6 - march.weekday()) % 7, hours=10)
    nov = dt.datetime(y, 11, 1)
    dst_end = nov + dt.timedelta(days=(6 - nov.weekday()) % 7, hours=9)
    offset = 7 if dst_start <= now < dst_end else 8
    return now - dt.timedelta(hours=offset)


def quota_day():
    return _pacific_now().strftime("%Y-%m-%d")


def quota_used_today():
    r = db.q("SELECT units FROM quota WHERE day=?", (quota_day(),), one=True)
    return r["units"] if r else 0


def quota_limit():
    try:
        return int(config.get("COTA_DIARIA") or 10000)
    except ValueError:
        return 10000


def _add_quota(units):
    db.x("INSERT INTO quota(day,units) VALUES(?,?) ON CONFLICT(day) DO UPDATE SET units=units+?",
         (quota_day(), units, units))


class Meter:
    """Conta a cota gasta por uma varredura / ação."""

    def __init__(self):
        self.units = 0
        self.calls = {}
        self.cache_hits = 0

    def add(self, endpoint, cost):
        self.units += cost
        self.calls[endpoint] = self.calls.get(endpoint, 0) + 1

    def as_dict(self):
        return {"unidades": self.units, "chamadas": self.calls, "cache": self.cache_hits}


def _get(endpoint, params, meter=None, ttl=3600, use_cache=True):
    key = config.api_key()
    if not key:
        raise ApiError("Chave do YouTube não configurada no .env.", "noKey")
    clean = {k: v for k, v in params.items() if v not in (None, "")}
    ck = endpoint + "?" + urllib.parse.urlencode(sorted(clean.items()))
    ck = hashlib.sha1(ck.encode()).hexdigest()
    if use_cache:
        hit = db.cache_get(ck)
        if hit is not None:
            if meter:
                meter.cache_hits += 1
            return hit
    cost = COST.get(endpoint, 1)
    if quota_used_today() + cost > quota_limit():
        raise QuotaError("Cota diária do YouTube esgotada (ou no limite configurado). "
                         "Ela zera à meia-noite do horário do Pacífico (5h ou 4h de Brasília).",
                         "quotaExceeded")
    url = BASE + endpoint + "?" + urllib.parse.urlencode({**clean, "key": key})
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                               "User-Agent": "RadarViralGlobal/1.0"})
    _add_quota(cost)  # a API cobra mesmo quando a chamada falha
    if meter:
        meter.add(endpoint, cost)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
        except Exception:
            err = {}
        reason = ""
        if err.get("errors"):
            reason = err["errors"][0].get("reason", "")
        msg = err.get("message", str(e))
        if reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
            raise QuotaError("O Google informou que a cota diária da chave acabou. "
                             "Tente de novo depois da meia-noite do Pacífico.", reason)
        if reason in ("keyInvalid", "badRequest") and "key" in msg.lower():
            raise ApiError("A chave do YouTube é inválida. Confira o .env.", "keyInvalid")
        if reason in ("accessNotConfigured", "SERVICE_DISABLED") or "has not been used" in msg:
            raise ApiError("A YouTube Data API v3 não está ativada no seu projeto do Google Cloud.",
                           "accessNotConfigured")
        if "API key" in msg or e.code == 400 and "key" in msg.lower():
            raise ApiError("Problema com a chave: " + msg.replace(key, "***"), reason or "keyProblem")
        raise ApiError("Erro da API do YouTube: " + msg.replace(key, "***"), reason)
    except urllib.error.URLError as e:
        raise ApiError("Sem conexão com a API do YouTube (" + str(e.reason) + ").", "network")
    if use_cache:
        db.cache_put(ck, body, ttl)
    return body


def _chunks(seq, n=50):
    seq = list(seq)
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


# ---------------- endpoints ----------------
def test_key(meter=None):
    _get("i18nRegions", {"part": "snippet", "hl": "pt_BR"}, meter, use_cache=False)
    return True


def search_videos(params, pages=1, meter=None, log=None):
    """search.list type=video. Retorna lista de IDs (deduplicados)."""
    ids, seen, token = [], set(), None
    for p in range(pages):
        body = _get("search", {**params, "part": "snippet", "type": "video",
                               "maxResults": 50, "pageToken": token}, meter, ttl=6 * 3600)
        for it in body.get("items", []):
            vid = it.get("id", {}).get("videoId")
            if vid and vid not in seen:
                seen.add(vid)
                ids.append(vid)
        if log:
            log(f"Busca página {p + 1}: {len(body.get('items', []))} vídeos (total único {len(ids)})")
        token = body.get("nextPageToken")
        if not token:
            break
    return ids


def videos(ids, meter=None, use_cache=True, ttl=3600):
    out = {}
    ids = [i for i in dict.fromkeys(ids) if i]
    for chunk in _chunks(ids):
        body = _get("videos", {"part": "snippet,statistics,contentDetails,status,player",
                               "id": ",".join(chunk), "maxHeight": 720, "maxResults": 50},
                    meter, ttl=ttl, use_cache=use_cache)
        for it in body.get("items", []):
            out[it["id"]] = it
    return out


def channels(ids, meter=None, use_cache=True, ttl=6 * 3600):
    out = {}
    ids = [i for i in dict.fromkeys(ids) if i]
    for chunk in _chunks(ids):
        body = _get("channels", {"part": "snippet,statistics,contentDetails,brandingSettings",
                                 "id": ",".join(chunk), "maxResults": 50},
                    meter, ttl=ttl, use_cache=use_cache)
        for it in body.get("items", []):
            out[it["id"]] = it
    return out


def latest_upload_ids(channel, n=20, meter=None, use_cache=True):
    pl = channel.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
    if not pl:
        cid = channel["id"]
        pl = "UU" + cid[2:] if cid.startswith("UC") else None
    if not pl:
        return []
    try:
        body = _get("playlistItems", {"part": "contentDetails", "playlistId": pl,
                                      "maxResults": min(50, n)}, meter, ttl=3 * 3600,
                    use_cache=use_cache)
    except ApiError as e:
        if e.reason in ("playlistNotFound", "notFound", ""):
            return []
        raise
    return [it["contentDetails"]["videoId"] for it in body.get("items", [])
            if it.get("contentDetails", {}).get("videoId")]
