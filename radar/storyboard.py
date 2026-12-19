"""Storyboard -> plano de cenas, e legendas (ASS para gravar no vídeo, SRT para subir na plataforma).

O storyboard vem do Claude como tabela Markdown (Cena | Tempo | ... | Áudio | Texto na tela | Prompt ...).
O leitor é tolerante: acha a tabela pelo cabeçalho, entende tempos como 00:00–00:03, 0–3 s ou 3 s,
e extrai a fala da coluna de áudio. As legendas da fala são sincronizadas POR CENA (o texto de cada
cena é distribuído dentro do tempo dela), não palavra a palavra.
"""
import re
import unicodedata

# Fonte da legenda palavra a palavra (arquivo em data/estudio/fontes; nome interno do Montserrat 800 copiado)
PALAVRA_FONT = "Montserrat Thin"


def _norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def _clean(cell):
    c = re.sub(r"<br\s*/?>", " ", cell or "", flags=re.I)
    c = re.sub(r"\*\*|__|`", "", c)
    return re.sub(r"\s+", " ", c).strip()


COLS = [("cena", ("cena", "#", "n.")), ("tempo", ("tempo", "duracao", "timecode", "time")),
        ("tela", ("texto na tela", "texto em tela", "tela", "lettering", "on-screen")),
        ("audio", ("audio", "narracao", "fala", "locucao", "som")),
        ("prompt", ("prompt",)), ("visual", ("descricao", "visual")), ("tipo", ("tipo", "midia")),
        ("enquadramento", ("enquadramento", "camera", "plano"))]


def _map_header(cells):
    m = {}
    for i, h in enumerate(_norm(c) for c in cells):
        for key, keys in COLS:
            if key in m:
                continue
            if any(h == k or h.startswith(k) or (len(k) > 3 and k in h) for k in keys):
                # "audio (narracao/trilha)" é audio, não tela; "descricao visual" é visual
                m[key] = i
                break
    return m


def _tables(md):
    tabs, cur = [], []
    for line in (md or "").splitlines():
        if re.match(r"^\s*\|.*\|\s*$", line):
            cur.append(line)
        elif cur:
            tabs.append(cur); cur = []
    if cur:
        tabs.append(cur)
    return tabs


def _cells(line):
    return [c for c in line.strip().strip("|").split("|")]


def _secs(tok):
    tok = tok.strip()
    if ":" in tok:
        parts = [float(x) for x in tok.split(":")]
        v = 0.0
        for x in parts:
            v = v * 60 + x
        return v
    return float(tok.replace(",", "."))


def parse_time(t):
    """Devolve (inicio, fim) ou (None, duracao)."""
    t = _norm(re.sub(r"[–—−→]|\ba\b|\bate\b|\bto\b", " - ", t or ""))
    toks = re.findall(r"\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?|\d+(?:[.,]\d+)?", t)
    if len(toks) >= 2:
        a, b = _secs(toks[0]), _secs(toks[1])
        if b > a:
            return a, b
    if len(toks) == 1:
        return None, _secs(toks[0])
    return None, None


LABEL_FALA = r"(?:narra[cç][aã]o|fala|locu[cç][aã]o|voz(?: off)?|vo|narrador)"
LABEL_OUTRO = r"(?:trilha|m[uú]sica|sfx|efeitos?|som(?: ambiente)?|ambiente|sil[eê]ncio|ru[ií]do)"
QUOTES = r"[\"“”«»]([^\"“”«»]{3,})[\"“”«»]"


def extract_speech(audio):
    """Só a fala: o trecho depois de 'Narração:' até o próximo rótulo (Trilha/Efeito/SFX...)."""
    a = _clean(audio).replace("*", "")
    if not a:
        return ""
    m = re.search(LABEL_FALA + r"\s*[:\-–]\s*(.+?)(?=" + LABEL_OUTRO + r"\s*[:\-–]|$)", a, re.I)
    if m:
        seg = m.group(1).strip(" .;/|")
        q = re.findall(QUOTES, seg)
        return " ".join(x.strip() for x in q) if q else seg
    if re.search(LABEL_OUTRO + r"\s*[:\-–]", a, re.I):
        head = re.split(LABEL_OUTRO + r"\s*[:\-–]", a, maxsplit=1, flags=re.I)[0]
        q = re.findall(QUOTES, head)
        return " ".join(x.strip() for x in q) if q else ""
    q = re.findall(QUOTES, a)
    return " ".join(x.strip() for x in q) if q else a


def clean_caption(t):
    """Texto que vai gravado no vídeo: sem notas de diagramação, emoji ou símbolos que a fonte não tem."""
    t = re.sub(r"\*?\((?:menor|obs|nota|subt[ií]tulo|pequeno)[^)]*\)\*?", "", t or "", flags=re.I)
    t = t.replace("*", "").replace("_", " ")
    t = re.sub("[🀀-🿿☀-➿️‍]", "", t)
    return re.sub(r"\s+", " ", t).strip(" -–—")


def parse(md):
    best = None
    for tab in _tables(md):
        hdr = _map_header(_cells(tab[0]))
        if "tempo" in hdr and ("cena" in hdr or "tela" in hdr or "audio" in hdr):
            best = (tab, hdr)
            break
    if not best:
        return {"cenas": [], "erro": "Não encontrei a tabela de cenas no storyboard (precisa ter as colunas Cena e Tempo)."}
    tab, hdr = best
    scenes, t = [], 0.0
    for line in tab[1:]:
        cells = _cells(line)
        if all(re.match(r"^\s*:?-{2,}:?\s*$", c) or not c.strip() for c in cells):
            continue
        g = lambda k: _clean(cells[hdr[k]]) if k in hdr and hdr[k] < len(cells) else ""  # noqa: E731
        a, b = parse_time(g("tempo"))
        if a is None and b is None:
            continue
        ini, fim = (a, b) if a is not None else (t, t + b)
        if fim - ini < 0.3:
            continue
        num = re.search(r"\d+", g("cena") or "")
        tela = clean_caption(g("tela"))
        if _norm(tela) in ("", "-", "—", "nenhum", "nenhuma", "sem texto", "n/a"):
            tela = ""
        scenes.append({"n": int(num.group()) if num else len(scenes) + 1, "inicio": round(ini, 2), "fim": round(fim, 2),
                       "dur": round(fim - ini, 2), "tela": tela.strip("\"“” "), "fala": clean_caption(extract_speech(g("audio"))),
                       "visual": g("visual"), "prompt": g("prompt"), "tipo": g("tipo")})
        t = fim
    return {"cenas": scenes, "total": round(sum(s["dur"] for s in scenes), 2)}


# ---------------- legendas ----------------
def word_events(words, max_words=4, max_chars=22, gap=0.35):
    """Legenda palavra a palavra: blocos de 1 a 4 palavras no tempo real da fala.
    words: lista de {"word", "start", "end"} (Whisper). Quebra em pontuação, pausa ou tamanho."""
    ev, cur = [], []

    def flush():
        if cur:
            ev.append((cur[0]["start"], cur[-1]["end"], "Palavra", " ".join(x["word"] for x in cur)))
            cur.clear()
    for w in words:
        t = (w.get("word") or "").strip()
        if not t:
            continue
        item = {"word": t, "start": float(w["start"]), "end": float(w["end"])}
        if cur and (item["start"] - cur[-1]["end"] > gap or len(cur) >= max_words
                    or len(" ".join(x["word"] for x in cur) + " " + t) > max_chars):
            flush()
        cur.append(item)
        if re.search(r"[.!?;:,]\"?$", t):
            flush()
    flush()
    # cada bloco fica na tela até o próximo começar (sem piscar), no máximo +0,6 s
    out = []
    for i, (a, b, st, tx) in enumerate(ev):
        nxt = ev[i + 1][0] if i + 1 < len(ev) else b + 0.6
        out.append((a, max(b, min(nxt, b + 0.6)), st, tx))
    return out


def _chunks(text, max_words):
    words = text.split()
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or (len(cur) >= 3 and re.search(r"[.!?;:]$", w)):
            out.append(" ".join(cur)); cur = []
    if cur:
        if out and len(cur) <= 2:
            out[-1] += " " + " ".join(cur)
        else:
            out.append(" ".join(cur))
    return out


def timeline(scenes, durations, show_tela=True, show_fala=True, vertical=True):
    """Lista de eventos (inicio, fim, estilo, texto) a partir das cenas e das durações finais."""
    ev, t = [], 0.0
    for sc, d in zip(scenes, durations):
        if show_tela and sc.get("tela"):
            ev.append((t + 0.15, t + d - 0.1, "Tela", sc["tela"]))
        fala = (sc.get("fala") or "").strip()
        if show_fala and fala:
            parts = _chunks(fala, 5 if vertical else 8)
            total_chars = sum(len(p) for p in parts) or 1
            tt = t
            for p in parts:
                dd = d * len(p) / total_chars
                ev.append((tt, tt + dd, "Fala", p))
                tt += dd
        t += d
    return ev


def _ass_time(s):
    s = max(0.0, s)
    h, m, sec = int(s // 3600), int(s % 3600 // 60), s % 60
    return f"{h}:{m:02d}:{sec:05.2f}"


def _ass_text(t):
    return t.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def to_ass(events, w, h):
    vertical = h > w
    fs_tela = int(h * (0.042 if vertical else 0.06))
    fs_fala = int(h * (0.034 if vertical else 0.05))
    mv_fala = int(h * (0.16 if vertical else 0.07))  # acima da barra de botões do Shorts
    mv_tela = int(h * (0.12 if vertical else 0.06))
    head = (
        "[Script Info]\nScriptType: v4.00+\nWrapStyle: 0\nScaledBorderAndShadow: yes\n"
        f"PlayResX: {w}\nPlayResY: {h}\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding\n"
        f"Style: Tela,Arial,{fs_tela},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,"
        f"{max(3, fs_tela // 12)},2,8,60,60,{mv_tela},1\n"
        f"Style: Fala,Arial,{fs_fala},&H0000E5FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,"
        f"{max(3, fs_fala // 10)},2,2,70,70,{mv_fala},1\n"
        # Palavra: branca, bem grossa, contorno escuro suave, embaixo e no centro (guia de estilo padrão)
        f"Style: Palavra,{PALAVRA_FONT},{int(h * (0.045 if vertical else 0.066))},&H00FFFFFF,&H00FFFFFF,&H00301A10,"
        f"&H96000000,-1,0,0,0,100,100,0,0,1,{max(3, int(h * 0.0035))},{max(2, int(h * 0.003))},2,80,80,"
        f"{int(h * (0.2 if vertical else 0.1))},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    lines = [f"Dialogue: 0,{_ass_time(a)},{_ass_time(b)},{st},,0,0,0,,{_ass_text(tx)}"
             for a, b, st, tx in events if b - a > 0.05]
    return head + "\n".join(lines) + "\n"


def to_srt(events):
    def ts(s):
        ms = int(round(max(0.0, s) * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    fala = ([e for e in events if e[2] == "Fala"] or [e for e in events if e[2] == "Palavra"]
            or [e for e in events if e[2] == "Tela"])
    return "\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{tx}\n" for i, (a, b, _, tx) in enumerate(fala, 1))
