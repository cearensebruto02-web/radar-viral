"""Cliente da API da Fish Audio (texto -> voz) para o Estúdio Viral IA.

- A chave fica SÓ no .env (FISH_AUDIO_API_KEY) e só é usada aqui, no servidor local.
- Sem dependências novas: urllib da biblioteca padrão.
- Preço oficial (docs.fish.audio, lido em 29/11/2026): US$ por milhão de BYTES UTF-8 do texto.
  A API não devolve o custo na resposta, então o custo registrado é calculado sobre os bytes
  realmente enviados, com esta tabela.
"""
import calendar
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from . import config

BASE = "https://api.fish.audio"

# US$ por 1.000.000 de bytes UTF-8 enviados
PRICES = {
    "s2.1-pro-free": 0.0,
    "s2.1-pro": 15.0,
    "s2-pro": 15.0,
    "s1": 15.0,
    "drama-3": 50.0,
}
PROMOS = {"drama-3": (10.0, "2026-12-01T08:00:00Z")}  # promoção oficial até 01/12/2026 08:00 UTC
MODEL_LABEL = {
    "s2.1-pro-free": "S2.1 Pro Free (gratuito)",
    "s2.1-pro": "S2.1 Pro",
    "s2-pro": "S2 Pro",
    "s1": "S1 (será desativado em 31/12/2026)",
    "drama-3": "Drama 3",
}
DEFAULT_MODEL = "s2.1-pro-free"
MAX_CHUNK = 1800  # caracteres por requisição; textos maiores são divididos em parágrafos


class FishError(Exception):
    def __init__(self, msg, status=None):
        super().__init__(msg)
        self.status = status


def api_key():
    k = (config.get("FISH_AUDIO_API_KEY") or "").strip()
    return "" if k in config.PLACEHOLDERS else k


def has_key():
    return bool(api_key())


def default_model():
    m = (config.get("FISH_AUDIO_MODEL") or "").strip()
    return m if m in PRICES else DEFAULT_MODEL


def price_per_m(model):
    if model in PROMOS:
        promo, until = PROMOS[model]
        if time.time() < calendar.timegm(time.strptime(until, "%Y-%m-%dT%H:%M:%SZ")):
            return promo
    return PRICES[model]


def models():
    return [{"id": m, "label": MODEL_LABEL[m], "usd_por_milhao_bytes": price_per_m(m)} for m in PRICES]


def estimate(text, model):
    if model not in PRICES:
        raise ValueError("Modelo da Fish Audio desconhecido.")
    b = len((text or "").encode("utf-8"))
    return {"bytes": b, "caracteres": len(text or ""), "modelo": model, "usd_por_milhao_bytes": price_per_m(model),
            "custo_usd": round(b * price_per_m(model) / 1_000_000, 6), "partes": len(split_text(text or ""))}


def _req(method, path, params=None, body=None, headers=None, timeout=60, raw=False):
    key = api_key()
    if not key:
        raise FishError("Sem chave da Fish Audio no .env (FISH_AUDIO_API_KEY).", 0)
    url = BASE + path + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
    h = {"Authorization": "Bearer " + key, "User-Agent": "RadarViralGlobal/3"}
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = r.read()
            return payload if raw else json.loads(payload.decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8", "replace")).get("message") or ""
        except Exception:  # noqa
            msg = ""
        friendly = {
            400: "Pedido inválido (voz inexistente ou parâmetro errado).",
            401: "Chave da Fish Audio inválida ou ausente. Confira FISH_AUDIO_API_KEY no .env.",
            402: "Sem crédito de API na Fish Audio para este modelo. Use o modelo gratuito (S2.1 Pro Free) "
                 "ou adicione crédito em fish.audio (API Billing).",
            403: "Esta chave não tem permissão para este recurso.",
            404: "Voz ou modelo não encontrado.",
            429: "Fish Audio: muitas requisições ao mesmo tempo. Tente de novo em instantes.",
        }.get(e.code, f"Fish Audio respondeu com erro {e.code}.")
        raise FishError(friendly + (f" ({msg})" if msg else ""), e.code)
    except urllib.error.URLError as e:
        raise FishError("Não foi possível falar com a Fish Audio: " + str(e.reason), None)


def credit():
    r = _req("GET", "/wallet/self/api-credit")
    return {"credito": r.get("credit"), "recarga_acumulada": r.get("cumulative_top_up"),
            "tem_credito_gratis": r.get("has_free_credit")}


def voices(query="", language="", mine=False, page=1):
    params = {"page_size": 24, "page_number": max(1, int(page)), "sort_by": "task_count"}
    if query:
        params["title"] = query[:80]
    if language:
        params["language"] = language
    if mine:
        params["self"] = "true"
    r = _req("GET", "/model", params=params)
    out = []
    for m in r.get("items") or []:
        if m.get("type") not in (None, "tts") or m.get("state") not in (None, "trained"):
            continue
        out.append({"id": m.get("_id"), "titulo": m.get("title"), "idiomas": m.get("languages") or [],
                    "descricao": (m.get("description") or "")[:160], "capa": m.get("cover_image"),
                    "usos": m.get("task_count"), "autor": (m.get("author") or {}).get("nickname"),
                    "amostra": ((m.get("samples") or [{}])[0] or {}).get("audio")})
    return {"total": r.get("total"), "vozes": out, "tem_mais": r.get("has_more")}


def split_text(text, limit=MAX_CHUNK):
    parts, cur = [], ""
    for para in [p.strip() for p in text.replace("\r", "").split("\n") if p.strip()]:
        while len(para) > limit:  # parágrafo enorme: corta na última pontuação antes do limite
            cut = max(para.rfind(". ", 0, limit), para.rfind("! ", 0, limit), para.rfind("? ", 0, limit))
            cut = cut + 1 if cut > limit // 3 else limit
            if cur:
                parts.append(cur); cur = ""
            parts.append(para[:cut].strip()); para = para[cut:].strip()
        if len(cur) + len(para) + 1 > limit and cur:
            parts.append(cur); cur = ""
        cur = (cur + "\n" + para).strip()
    if cur:
        parts.append(cur)
    return parts


def tts(text, model, reference_id=None, speed=1.0, progress=None):
    """Gera MP3. Textos longos viram várias requisições e os MP3 são unidos em sequência."""
    if model not in PRICES:
        raise ValueError("Modelo da Fish Audio desconhecido.")
    chunks = split_text(text)
    if not chunks:
        raise ValueError("Texto vazio.")
    audio, sent = b"", 0
    for i, ch in enumerate(chunks):
        if progress:
            progress(i + 1, len(chunks))
        body = {"text": ch, "format": "mp3", "mp3_bitrate": 128, "normalize": True, "latency": "normal",
                "prosody": {"speed": max(0.5, min(2.0, float(speed or 1)))}}
        if reference_id:
            body["reference_id"] = reference_id
        for attempt in range(3):
            try:
                audio += _req("POST", "/v1/tts", body=body, headers={"model": model}, timeout=300, raw=True)
                break
            except FishError as e:
                if e.status in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(3 * (attempt + 1))
                    continue
                if sent:  # já havia partes pagas: informa quanto foi gasto mesmo com a falha
                    e.bytes_enviados = sent
                raise
        sent += len(ch.encode("utf-8"))
    if len(audio) < 500:
        raise FishError("A Fish Audio não devolveu áudio.", None)
    return audio, sent, len(chunks)
