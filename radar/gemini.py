"""Cliente da API do Gemini para gerar imagens com o Nano Banana (Estúdio Viral IA, V3).

- A chave fica SÓ no .env (GEMINI_API_KEY) e só é usada aqui, no servidor local.
- Sem dependências novas (urllib).
- Tenta primeiro o endpoint clássico `models/{modelo}:generateContent` e, se ele não existir para o
  modelo (404), usa o endpoint novo `interactions`. Os dois formatos de resposta são lidos.
- Preço: tabela oficial (aistudio.google.com/docs/pricing, lida em 29/11/2026), US$ por imagem gerada.
  A API não devolve o custo em dólar; o custo registrado é o da tabela para o modelo e a resolução usados.
"""
import base64
import json
import urllib.error
import urllib.parse
import urllib.request

from . import config

BASE = "https://generativelanguage.googleapis.com/v1beta"

# US$ por imagem, por resolução
PRICES = {
    "gemini-nano-banana-2.1": {"1K": 0.0336, "2K": 0.0504, "4K": 0.113},
    "gemini-3.1-flash-image": {"1K": 0.067, "2K": 0.101, "4K": 0.151},
    "gemini-3.1-flash-lite-image": {"1K": 0.0336},
    "gemini-3-pro-image": {"1K": 0.134, "2K": 0.134, "4K": 0.24},
    "gemini-2.5-flash-image": {"1K": 0.039},
}
LABELS = {
    "gemini-nano-banana-2.1": "Nano Banana 2.1",
    "gemini-3.1-flash-image": "Nano Banana 2",
    "gemini-3.1-flash-lite-image": "Nano Banana 2 Lite",
    "gemini-3-pro-image": "Nano Banana Pro",
    "gemini-2.5-flash-image": "Nano Banana (antigo)",
}
DEFAULT_MODEL = "gemini-nano-banana-2.1"
ASPECTS = ("9:16", "16:9", "1:1", "4:5", "3:4", "4:3", "2:3", "3:2", "5:4", "21:9")


class GeminiError(Exception):
    def __init__(self, msg, status=None):
        super().__init__(msg)
        self.status = status


def api_key():
    k = (config.get("GEMINI_API_KEY") or "").strip()
    return "" if k in config.PLACEHOLDERS else k


def has_key():
    return bool(api_key())


def default_model():
    m = (config.get("GEMINI_IMAGE_MODEL") or "").strip()
    return m if m in PRICES else DEFAULT_MODEL


def models():
    return [{"id": m, "label": LABELS[m], "precos": PRICES[m]} for m in PRICES]


def price(model, size="1K"):
    tab = PRICES.get(model)
    if not tab:
        raise ValueError("Modelo de imagem desconhecido.")
    return tab.get(size) if size in tab else tab["1K"]


def _req(method, url, body=None, timeout=180, extra_headers=None):
    key = api_key()
    if not key:
        raise GeminiError("Sem chave do Gemini no .env (GEMINI_API_KEY).", 0)
    h = {"x-goog-api-key": key, "User-Agent": "RadarViralGlobal/3"}
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json"
    h.update(extra_headers or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=h),
                                    timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            msg = (json.loads(raw).get("error") or {}).get("message") or ""
        except Exception:  # noqa
            msg = raw[:200]
        friendly = {
            400: "Pedido recusado pelo Gemini.",
            401: "Chave do Gemini inválida.",
            403: "Chave do Gemini sem permissão (ative a API ou o faturamento no Google AI Studio).",
            404: "Modelo não encontrado na API do Gemini.",
            429: "Cota do Gemini esgotada ou sem faturamento ativo para geração de imagens.",
        }.get(e.code, f"Gemini respondeu com erro {e.code}.")
        raise GeminiError(friendly + (f" ({msg[:300]})" if msg else ""), e.code)
    except urllib.error.URLError as e:
        raise GeminiError("Não foi possível falar com o Gemini: " + str(e.reason), None)


def check():
    """Confere a chave listando os modelos (não gera nada, não tem custo)."""
    r = _req("GET", BASE + "/models?pageSize=1000", timeout=30)
    ids = sorted(m.get("name", "").replace("models/", "") for m in r.get("models") or [])
    img = [i for i in ids if "image" in i or "banana" in i]
    return {"ok": True, "modelos_de_imagem": img, "disponiveis": [m for m in PRICES if m in ids]}


def _from_generate_content(r):
    for c in r.get("candidates") or []:
        for part in (c.get("content") or {}).get("parts") or []:
            inl = part.get("inlineData") or part.get("inline_data")
            if inl and inl.get("data"):
                return base64.b64decode(inl["data"]), inl.get("mimeType") or inl.get("mime_type") or "image/png"
    fb = (r.get("promptFeedback") or {}).get("blockReason")
    reasons = [c.get("finishReason") for c in r.get("candidates") or [] if c.get("finishReason")]
    if fb or any(x and x not in ("STOP",) for x in reasons):
        raise GeminiError(f"O Gemini bloqueou a imagem ({fb or ', '.join(reasons)}). Ajuste o prompt.", 400)
    return None, None


def _from_interaction(r):
    oi = r.get("output_image") or {}
    if oi.get("data"):
        return base64.b64decode(oi["data"]), oi.get("mime_type") or "image/jpeg"
    for st in r.get("steps") or []:
        for blk in st.get("content") or []:
            if isinstance(blk, dict) and blk.get("type") == "image" and blk.get("data"):
                return base64.b64decode(blk["data"]), blk.get("mime_type") or "image/jpeg"
    for blk in r.get("outputs") or r.get("output") or []:
        if isinstance(blk, dict) and blk.get("type") == "image" and blk.get("data"):
            return base64.b64decode(blk["data"]), blk.get("mime_type") or "image/jpeg"
    return None, None


def generate(prompt, model=None, aspect="9:16", size="1K"):
    model = model or default_model()
    if model not in PRICES:
        raise ValueError("Modelo de imagem desconhecido.")
    if aspect not in ASPECTS:
        aspect = "9:16"
    if size not in PRICES[model]:
        size = "1K"
    prompt = (prompt or "").strip()
    if not prompt:
        raise ValueError("Prompt vazio.")
    usage = {}
    try:
        r = _req("POST", f"{BASE}/models/{urllib.parse.quote(model)}:generateContent", {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"],
                                 "imageConfig": {"aspectRatio": aspect, "imageSize": size}}})
        data, mime = _from_generate_content(r)
        usage = r.get("usageMetadata") or {}
        via = "generateContent"
    except GeminiError as e:
        if e.status not in (404,):
            raise
        r = _req("POST", f"{BASE}/interactions", {
            "model": model, "input": [{"type": "text", "text": prompt}],
            "response_format": {"type": "image", "mime_type": "image/png", "aspect_ratio": aspect, "image_size": size}},
            extra_headers={"Api-Revision": "2026-05-20"})
        data, mime = _from_interaction(r)
        usage = r.get("usage") or {}
        via = "interactions"
    if not data:
        raise GeminiError("O Gemini não devolveu imagem.", None)
    return {"bytes": data, "mime": mime, "via": via, "modelo": model, "proporcao": aspect, "resolucao": size,
            "custo_usd": price(model, size), "uso": usage}
