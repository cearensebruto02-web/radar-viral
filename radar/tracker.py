"""Snapshots periódicos, MEU RADAR (canais monitorados) e alertas."""
import json
import threading
import time

from . import config, db, metrics as M, youtube as yt

_running = threading.Lock()
STATE = {"last_run": None, "last_result": None, "next_run": None}


def interval_hours():
    h = db.setting("intervalo_snapshot")
    if h is None:
        try:
            h = int(config.get("INTERVALO_SNAPSHOT_HORAS") or 12)
        except ValueError:
            h = 12
    return h if h in (6, 12, 24) else 12


def last_snapshot_ts():
    r = db.q("SELECT MAX(ts) AS t FROM snapshots", one=True)
    return r["t"] if r and r["t"] else None


def due():
    last = db.setting("ultimo_ciclo_snapshot")
    return last is None or time.time() - last >= interval_hours() * 3600


def tracked_video_ids():
    cutoff = time.time() - 45 * 86400  # acompanha cada vídeo por 45 dias
    rows = db.q("SELECT video_id FROM tracked_videos WHERE added_ts >= ? "
                "OR channel_id IN (SELECT channel_id FROM monitored)", (cutoff,))
    return [r["video_id"] for r in rows]


def run_cycle(log=print):
    """Tira um novo snapshot de todos os vídeos acompanhados e canais monitorados."""
    if not config.has_key():
        return {"ok": False, "msg": "sem chave"}
    if not _running.acquire(blocking=False):
        return {"ok": False, "msg": "já existe um ciclo rodando"}
    meter = yt.Meter()
    try:
        vids = tracked_video_ids()
        mon = [r["channel_id"] for r in db.q("SELECT channel_id FROM monitored")]
        # canais monitorados: inclui os vídeos mais recentes deles no acompanhamento
        if mon:
            chans = yt.channels(mon, meter, use_cache=False)
            for cid, raw in chans.items():
                for vid in yt.latest_upload_ids(raw, 5, meter, use_cache=False):
                    db.x("INSERT OR IGNORE INTO tracked_videos(video_id,channel_id,added_ts) VALUES(?,?,?)",
                         (vid, cid, time.time()))
            vids = tracked_video_ids()
        data = yt.videos(vids, meter, use_cache=False)
        chan_ids = set(mon) | {v["snippet"]["channelId"] for v in data.values()}
        chans = yt.channels(chan_ids, meter, use_cache=False)
        for vid, v in data.items():
            st = v.get("statistics", {})
            M.take_snapshot("video", vid, M.to_int(st.get("viewCount")), M.to_int(st.get("likeCount")),
                            M.to_int(st.get("commentCount")))
        for cid, c in chans.items():
            cf = M.channel_facts(c)
            M.take_snapshot("channel", cid, cf["total_views"], None, None, cf["subs"], cf["video_count"])
            db.x("INSERT OR REPLACE INTO channels(id,data,updated) VALUES(?,?,?)",
                 (cid, json.dumps(cf, ensure_ascii=False), time.time()))
        _make_alerts(data, chans)
        db.set_setting("ultimo_ciclo_snapshot", time.time())
        res = {"ok": True, "videos": len(data), "canais": len(chans), "cota": meter.units}
        log(f"[snapshot] {len(data)} vídeos e {len(chans)} canais | cota {meter.units}")
        STATE["last_run"], STATE["last_result"] = time.time(), res
        return res
    except yt.ApiError as e:
        log("[snapshot] erro: " + str(e))
        res = {"ok": False, "msg": str(e), "cota": meter.units}
        STATE["last_result"] = res
        return res
    finally:
        _running.release()


def _make_alerts(videos, chans):
    for vid, v in videos.items():
        vel = M.velocity("video", vid)
        cid = v["snippet"]["channelId"]
        title = v["snippet"]["title"][:80]
        pct = vel.get("accel_pct")
        if pct is None:
            continue
        if pct >= 30:
            db.x("INSERT INTO alerts(ts,channel_id,video_id,kind,message) VALUES(?,?,?,?,?)",
                 (time.time(), cid, vid, "acelerou",
                  f"“{title}” acelerou {pct:.0f}%: {vel['per_hour']:.0f} views/h (antes {vel['prev_per_hour']:.0f})"))
        elif pct <= -40:
            db.x("INSERT INTO alerts(ts,channel_id,video_id,kind,message) VALUES(?,?,?,?,?)",
                 (time.time(), cid, vid, "desacelerou",
                  f"“{title}” desacelerou {abs(pct):.0f}%: {vel['per_hour']:.0f} views/h (antes {vel['prev_per_hour']:.0f})"))
    for cid in chans:
        vel = M.velocity("channel", cid, "subs")
        pct = vel.get("accel_pct")
        if pct is not None and pct >= 50 and vel.get("per_day", 0) > 0:
            db.x("INSERT INTO alerts(ts,channel_id,video_id,kind,message) VALUES(?,?,?,?,?)",
                 (time.time(), cid, None, "acelerou",
                  f"Inscritos acelerando: +{vel['per_day']:.0f}/dia ({pct:.0f}% acima do intervalo anterior)"))


def scheduler_loop():
    """Roda enquanto o servidor estiver aberto: checa a cada 10 min se está na hora."""
    time.sleep(20)
    while True:
        try:
            if config.has_key() and due() and tracked_video_ids():
                run_cycle()
            last = db.setting("ultimo_ciclo_snapshot")
            STATE["next_run"] = (last or time.time()) + interval_hours() * 3600
        except Exception as e:  # noqa
            print("[snapshot] falha no agendador:", e)
        time.sleep(600)


def start_scheduler():
    threading.Thread(target=scheduler_loop, daemon=True).start()


# ---------------- MEU RADAR ----------------
def radar_overview():
    out = []
    for m in db.q("SELECT * FROM monitored ORDER BY added_ts DESC"):
        cid = m["channel_id"]
        row = db.q("SELECT data FROM channels WHERE id=?", (cid,), one=True)
        ch = json.loads(row["data"]) if row else {"id": cid, "title": m.get("title")}
        vel = M.velocity("channel", cid, "subs")
        snaps = M.snapshots("channel", cid)
        vids = db.q("SELECT video_id FROM tracked_videos WHERE channel_id=?", (cid,))
        vv = []
        for r in vids:
            v = M.velocity("video", r["video_id"])
            if v.get("confirmed"):
                vv.append(v)
        trend = "sem dados suficientes"
        accs = [v["accel_pct"] for v in vv if v.get("accel_pct") is not None]
        if accs:
            avg = sum(accs) / len(accs)
            trend = "acelerando" if avg > 15 else "desacelerando" if avg < -15 else "estável"
        elif vel.get("confirmed"):
            trend = "medindo (2 snapshots)"
        out.append({"channel": ch, "added_ts": m["added_ts"], "vel_subs": vel,
                    "snapshots": len(snaps), "videos_acompanhados": len(vids), "tendencia": trend,
                    "subs_series": [{"ts": s["ts"], "subs": s["subs"]} for s in snaps if s["subs"] is not None]})
    alerts = db.q("SELECT * FROM alerts ORDER BY ts DESC LIMIT 60")
    return {"canais": out, "alertas": alerts, "intervalo": interval_hours(),
            "ultimo_ciclo": db.setting("ultimo_ciclo_snapshot"),
            "proximo_ciclo": (db.setting("ultimo_ciclo_snapshot") or time.time()) + interval_hours() * 3600,
            "videos_acompanhados": len(tracked_video_ids())}
