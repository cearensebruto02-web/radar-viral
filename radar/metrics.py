"""Métricas, classificação de Shorts e VIRAL OPPORTUNITY SCORE (0-100)."""
import datetime as dt
import math
import re
import statistics
import time
import urllib.error
import urllib.request

from . import db

SHORT_MAX_SECONDS = 180  # o YouTube aceita Shorts de até 3 minutos


def parse_iso_duration(s):
    if not s:
        return None
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s)
    if not m:
        return None
    d, h, mi, se = (int(g) if g else 0 for g in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def parse_time(s):
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def age_days(published_ts, now=None):
    now = now or time.time()
    return max((now - published_ts) / 86400.0, 1 / 24)


def to_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


# ---------------- Shorts ----------------
def check_shorts_url(video_id, timeout=6):
    """Pede https://www.youtube.com/shorts/<id> SEM seguir redirecionamento.
    200 = o YouTube serve como Short. 3xx = redireciona para /watch (não é Short).
    Retorna True / False / None (inconclusivo)."""

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request("https://www.youtube.com/shorts/" + video_id, method="HEAD",
                                 headers={"User-Agent": "Mozilla/5.0 RadarViralGlobal"})
    try:
        with opener.open(req, timeout=timeout) as r:
            return True if r.status == 200 else None
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            loc = e.headers.get("Location", "")
            if "consent." in loc:
                return None
            return False
        return None
    except Exception:
        return None


def classify_short(video, url_check=None):
    """confirmado / provavel / longo / nao_confirmado + evidências."""
    secs = parse_iso_duration(video.get("contentDetails", {}).get("duration"))
    sn = video.get("snippet", {})
    text = " ".join([sn.get("title", ""), sn.get("description", "")[:500],
                     " ".join(sn.get("tags", []) or [])]).lower()
    ev = []
    if secs is None:
        return "nao_confirmado", ["duração indisponível"]
    if secs > SHORT_MAX_SECONDS:
        return "longo", [f"duração {secs}s (acima de 3 min)"]
    ev.append(f"duração {secs}s (até 3 min)")
    pl = video.get("player", {})
    w, h = to_int(pl.get("embedWidth")), to_int(pl.get("embedHeight"))
    vertical = bool(w and h and h > w)
    if vertical:
        ev.append(f"player vertical {w}x{h}")
    elif w and h:
        ev.append(f"player horizontal {w}x{h}")
    tag = "#short" in text
    if tag:
        ev.append("#shorts no título/descrição/tags")
    if url_check is True:
        ev.append("youtube.com/shorts/ respondeu 200 sem redirecionar")
        return "confirmado", ev
    if url_check is False:
        ev.append("youtube.com/shorts/ redirecionou para /watch")
        return "longo", ev
    if vertical and tag:
        return "confirmado", ev
    if vertical or tag:
        return "provavel", ev
    return "nao_confirmado", ev


SHORT_LABEL = {"confirmado": "Short confirmado", "provavel": "Short provável",
               "longo": "Vídeo longo", "nao_confirmado": "Formato não confirmado"}


# ---------------- vídeo / canal ----------------
def video_facts(v, now=None):
    sn, st, cd = v.get("snippet", {}), v.get("statistics", {}), v.get("contentDetails", {})
    pub = parse_time(sn.get("publishedAt", "")) or time.time()
    views = to_int(st.get("viewCount"))
    days = age_days(pub, now)
    thumbs = sn.get("thumbnails", {})
    thumb = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url")
    return {
        "id": v["id"], "title": sn.get("title", ""), "channel_id": sn.get("channelId"),
        "channel_title": sn.get("channelTitle", ""), "published": sn.get("publishedAt"),
        "published_ts": pub, "age_days": round(days, 2), "views": views,
        "likes": to_int(st.get("likeCount")), "comments": to_int(st.get("commentCount")),
        "views_per_day": round(views / max(days, 1.0), 1) if views is not None else None,
        "duration_s": parse_iso_duration(cd.get("duration")), "thumb": thumb,
        "embeddable": bool(v.get("status", {}).get("embeddable")),
        "privacy": v.get("status", {}).get("privacyStatus"),
        "lang": sn.get("defaultAudioLanguage") or sn.get("defaultLanguage"),
        "tags": (sn.get("tags") or [])[:15], "category": sn.get("categoryId"),
        "live": sn.get("liveBroadcastContent", "none"),
    }


def channel_facts(c):
    sn, st, br = c.get("snippet", {}), c.get("statistics", {}), c.get("brandingSettings", {})
    country = sn.get("country") or (br.get("channel") or {}).get("country")
    thumbs = sn.get("thumbnails", {})
    hidden = bool(st.get("hiddenSubscriberCount"))
    return {
        "id": c["id"], "title": sn.get("title", ""), "description": sn.get("description", "")[:600],
        "custom_url": sn.get("customUrl"), "created": sn.get("publishedAt"),
        "country": (country or "").upper() or None,
        "subs": None if hidden else to_int(st.get("subscriberCount")),
        "subs_hidden": hidden, "total_views": to_int(st.get("viewCount")),
        "video_count": to_int(st.get("videoCount")),
        "avatar": (thumbs.get("medium") or thumbs.get("default") or {}).get("url"),
        "banner": (br.get("image") or {}).get("bannerExternalUrl"),
        "keywords": (br.get("channel") or {}).get("keywords", ""),
        "lang": sn.get("defaultLanguage"),
    }


def channel_baseline(recent_videos, exclude_id=None):
    """Média/mediana do próprio canal a partir dos últimos vídeos (dados públicos)."""
    vs = [v for v in recent_videos if v["id"] != exclude_id and v.get("views") is not None
          and v.get("live") == "none"]
    if not vs:
        return {"n": 0}
    views = [v["views"] for v in vs]
    vpd = [v["views_per_day"] for v in vs if v.get("views_per_day") is not None]
    now = time.time()
    last30 = [v for v in vs if now - v["published_ts"] <= 30 * 86400]
    ordered = sorted(vs, key=lambda v: v["published_ts"], reverse=True)
    recent5 = [v["views_per_day"] for v in ordered[:5] if v.get("views_per_day") is not None]
    older = [v["views_per_day"] for v in ordered[5:] if v.get("views_per_day") is not None]
    trend = None
    if len(recent5) >= 3 and len(older) >= 3 and statistics.median(older) > 0:
        trend = statistics.median(recent5) / statistics.median(older)
    likes = sum(v["likes"] or 0 for v in vs if v.get("likes") is not None)
    comm = sum(v["comments"] or 0 for v in vs if v.get("comments") is not None)
    tot = sum(views) or 1
    med = statistics.median(views)
    above = sum(1 for v in views if med and v >= 2 * med)
    return {
        "n": len(vs), "median_views": med, "mean_views": round(statistics.mean(views), 1),
        "median_vpd": statistics.median(vpd) if vpd else None,
        "uploads_30d": len(last30), "trend": round(trend, 2) if trend else None,
        "engagement": round((likes + comm) / tot, 4), "above_2x": above,
        "frac_half_median": round(sum(1 for v in views[:10] if v >= 0.5 * med) / min(10, len(views)), 2)
        if med else 0,
    }


# ---------------- snapshots (só os nossos) ----------------
def take_snapshot(kind, ref_id, views=None, likes=None, comments=None, subs=None, videos_count=None):
    db.x("INSERT INTO snapshots(kind,ref_id,ts,views,likes,comments,subs,videos_count) "
         "VALUES(?,?,?,?,?,?,?,?)", (kind, ref_id, time.time(), views, likes, comments, subs, videos_count))


def snapshots(kind, ref_id):
    return db.q("SELECT * FROM snapshots WHERE kind=? AND ref_id=? ORDER BY ts", (kind, ref_id))


def velocity(kind, ref_id, field="views"):
    """Velocidade calculada SOMENTE entre snapshots próprios."""
    raw = [s for s in snapshots(kind, ref_id) if s.get(field) is not None]
    # snapshots com menos de 1 h de distância contam como um só (fica o mais novo)
    snaps = []
    for s in reversed(raw):
        if not snaps or snaps[-1]["ts"] - s["ts"] >= 3600:
            snaps.append(s)
    snaps.reverse()
    if len(snaps) < 2:
        return {"confirmed": False, "n": len(raw),
                "label": "velocidade ainda não confirmada (precisa de 2 snapshots com 1 h ou mais de distância)"
                if raw else "sem snapshot ainda"}
    a, b = snaps[-2], snaps[-1]
    hours = max((b["ts"] - a["ts"]) / 3600, 1 / 60)
    per_hour = (b[field] - a[field]) / hours
    out = {"confirmed": True, "n": len(snaps), "per_hour": round(per_hour, 2),
           "per_day": round(per_hour * 24, 1), "hours": round(hours, 1),
           "first_ts": snaps[0]["ts"], "last_ts": b["ts"]}
    if len(snaps) >= 3:
        c = snaps[-3]
        h0 = max((a["ts"] - c["ts"]) / 3600, 1 / 60)
        prev = (a[field] - c[field]) / h0
        out["prev_per_hour"] = round(prev, 2)
        out["acceleration"] = round(per_hour - prev, 2)
        out["accel_pct"] = round((per_hour - prev) / prev * 100, 1) if prev > 0 else None
    total_h = max((b["ts"] - snaps[0]["ts"]) / 3600, 1 / 60)
    out["growth_total"] = b[field] - snaps[0][field]
    out["growth_pct"] = round((b[field] - snaps[0][field]) / snaps[0][field] * 100, 2) if snaps[0][field] else None
    out["window_hours"] = round(total_h, 1)
    return out


# ---------------- nota ----------------
def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def score(video, channel, base, vel_video, vel_channel):
    """VIRAL OPPORTUNITY SCORE explicável. Retorna total e componentes com texto."""
    comp = {}
    subs = channel.get("subs")
    views = video.get("views") or 0

    # 1) crescimento observado (25)
    if vel_video.get("confirmed") and subs:
        daily_rel = vel_video["per_day"] / max(subs, 1)
        pts = 25 * _clamp(math.log10(1 + daily_rel * 10) / math.log10(11))
        if vel_channel.get("confirmed") and vel_channel.get("per_day", 0) > 0:
            pts = min(25, pts + 5 * _clamp(vel_channel["per_day"] / max(subs, 1) * 100))
        comp["crescimento"] = (pts, 25, f"medido nos nossos snapshots: {vel_video['per_hour']:.0f} views/hora "
                               f"em {vel_video['hours']} h")
    elif base.get("trend"):
        t = base["trend"]
        pts = 15 * _clamp((t - 1) / 2)
        comp["crescimento"] = (pts, 25, f"estimado pelos vídeos públicos: os 5 mais recentes fazem {t:.1f}x "
                               "as views/dia dos anteriores. Velocidade ainda não confirmada por snapshot "
                               "(máx. 15 de 25 até haver 2 snapshots)")
    else:
        comp["crescimento"] = (0, 25, "velocidade ainda não confirmada (precisa de 2 snapshots)")

    # 2) views / inscritos (20)
    if subs:
        r = views / subs
        comp["views_inscritos"] = (20 * _clamp(math.log10(1 + r) / math.log10(11)), 20,
                                   f"{r:.2f} views por inscrito")
    else:
        comp["views_inscritos"] = (0, 20, "inscritos ocultos ou zero")

    # 3) desempenho vs. média do canal (20)
    med = base.get("median_views")
    if base.get("n", 0) >= 5 and med:
        m = views / med
        comp["vs_canal"] = (20 * _clamp(math.log10(max(m, 1)) / math.log10(10)), 20,
                            f"{m:.1f}x a mediana dos outros {base['n']} vídeos do canal")
    else:
        comp["vs_canal"] = (0, 20, f"só {base.get('n', 0)} vídeos para comparar (mín. 5)")

    # 4) recência (15)
    d = video.get("age_days", 30)
    comp["recencia"] = (15 * _clamp(1 - (d - 1) / 29), 15, f"publicado há {d:.1f} dias")

    # 5) consistência (10)
    up = base.get("uploads_30d", 0)
    pts = 7 * _clamp(up / 8) + 3 * base.get("frac_half_median", 0)
    comp["consistencia"] = (pts, 10, f"{up} vídeos nos últimos 30 dias (entre os últimos 20)")

    # 6) engajamento (5)
    lk, cm = video.get("likes"), video.get("comments")
    if views and (lk is not None or cm is not None):
        e = ((lk or 0) + (cm or 0)) / views
        comp["engajamento"] = (5 * _clamp(e / 0.05), 5, f"{e * 100:.1f}% (likes+comentários / views)")
    else:
        comp["engajamento"] = (0, 5, "likes/comentários ocultos")

    # 7) completude dos dados (5)
    pts, miss = 0, []
    if channel.get("country"):
        pts += 2
    else:
        miss.append("país")
    if subs is not None:
        pts += 1
    else:
        miss.append("inscritos")
    if base.get("n", 0) >= 10:
        pts += 1
    else:
        miss.append("10+ vídeos")
    if lk is not None:
        pts += 1
    else:
        miss.append("likes")
    comp["completude"] = (pts, 5, "dados completos" if not miss else "faltando: " + ", ".join(miss))

    total = round(sum(c[0] for c in comp.values()), 1)
    return total, {k: {"pontos": round(v[0], 1), "max": v[1], "motivo": v[2]} for k, v in comp.items()}


COMP_LABEL = {"crescimento": "Crescimento observado", "views_inscritos": "Views/inscritos",
              "vs_canal": "Desempenho vs. média do canal", "recencia": "Recência",
              "consistencia": "Consistência", "engajamento": "Engajamento",
              "completude": "Completude dos dados"}
