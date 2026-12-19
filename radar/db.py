"""SQLite local: cache, cota, buscas, resultados, snapshots, radar, alertas."""
import json
import os
import sqlite3
import threading
import time

from . import config

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, ts REAL, ttl REAL, body TEXT);
CREATE TABLE IF NOT EXISTS quota (day TEXT PRIMARY KEY, units INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS searches (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, mode TEXT, filters TEXT,
  quota_used INTEGER DEFAULT 0, status TEXT, n_candidates INTEGER DEFAULT 0,
  n_approved INTEGER DEFAULT 0, summary TEXT);
CREATE TABLE IF NOT EXISTS results (
  id INTEGER PRIMARY KEY AUTOINCREMENT, search_id INTEGER, rank INTEGER,
  channel_id TEXT, video_id TEXT, score REAL, category TEXT, data TEXT);
CREATE INDEX IF NOT EXISTS idx_results_search ON results(search_id);
CREATE TABLE IF NOT EXISTS channels (id TEXT PRIMARY KEY, data TEXT, updated REAL);
CREATE TABLE IF NOT EXISTS videos (id TEXT PRIMARY KEY, channel_id TEXT, data TEXT, updated REAL);
CREATE TABLE IF NOT EXISTS snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, ref_id TEXT, ts REAL,
  views INTEGER, likes INTEGER, comments INTEGER, subs INTEGER, videos_count INTEGER);
CREATE INDEX IF NOT EXISTS idx_snap ON snapshots(kind, ref_id, ts);
CREATE TABLE IF NOT EXISTS monitored (channel_id TEXT PRIMARY KEY, added_ts REAL, title TEXT);
CREATE TABLE IF NOT EXISTS tracked_videos (video_id TEXT PRIMARY KEY, channel_id TEXT, added_ts REAL);
CREATE TABLE IF NOT EXISTS alerts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, channel_id TEXT, video_id TEXT,
  kind TEXT, message TEXT, seen INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS ai_analyses (channel_id TEXT, ts REAL, text TEXT);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""


def connect():
    os.makedirs(config.DATA_DIR, exist_ok=True)
    c = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _lock:
        c = connect()
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        c.commit()
        c.close()


def q(sql, args=(), one=False):
    with _lock:
        c = connect()
        try:
            rows = [dict(r) for r in c.execute(sql, args).fetchall()]
        finally:
            c.close()
    return (rows[0] if rows else None) if one else rows


def x(sql, args=()):
    with _lock:
        c = connect()
        try:
            cur = c.execute(sql, args)
            c.commit()
            return cur.lastrowid
        finally:
            c.close()


def many(sql, seq):
    with _lock:
        c = connect()
        try:
            c.executemany(sql, seq)
            c.commit()
        finally:
            c.close()


# ---------- configurações ----------
def setting(key, default=None):
    r = q("SELECT value FROM settings WHERE key=?", (key,), one=True)
    return json.loads(r["value"]) if r else default


def set_setting(key, value):
    x("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, json.dumps(value)))


# ---------- cache ----------
def cache_get(key):
    r = q("SELECT ts, ttl, body FROM cache WHERE key=?", (key,), one=True)
    if r and time.time() - r["ts"] < r["ttl"]:
        return json.loads(r["body"])
    return None


def cache_put(key, body, ttl):
    x("INSERT OR REPLACE INTO cache(key,ts,ttl,body) VALUES(?,?,?,?)",
      (key, time.time(), ttl, json.dumps(body)))


def cache_purge():
    x("DELETE FROM cache WHERE ts + ttl < ?", (time.time(),))
