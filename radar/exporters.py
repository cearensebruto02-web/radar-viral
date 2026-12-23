"""Exportação CSV, Excel (.xlsx) e PDF, sem bibliotecas externas."""
import datetime as dt
import io
import json
import zipfile
from xml.sax.saxutils import escape

from . import db, metrics as M
from .scanner import COUNTRIES

CAT = {"confirmada": "Confirmada", "promissora": "Promissora",
       "dados_insuficientes": "Dados insuficientes", "descartada": "Descartada", "excedente": "Fora do limite"}

HEAD = ["Posição", "Categoria", "Nota", "Canal", "País", "Inscritos", "Vídeo", "Formato", "Publicado",
        "Views", "Views/dia", "Views/inscritos", "x Mediana do canal", "Likes", "Comentários",
        "Velocidade (snapshots)", "Link do vídeo", "Link do canal", "Justificativa"]


def video_url(v):
    if v.get("short_class") in ("confirmado", "provavel"):
        return "https://www.youtube.com/shorts/" + v["id"]
    return "https://www.youtube.com/watch?v=" + v["id"]


def rows_for(search_id, include_rejected=False):
    sql = "SELECT data FROM results WHERE search_id=? " + ("" if include_rejected else "AND rank>0 ") + \
          "ORDER BY rank=0, rank, score DESC"
    out = []
    for r in db.q(sql, (search_id,)):
        d = json.loads(r["data"])
        v, ch = d.get("video") or {}, d.get("channel") or {}
        vel = d.get("vel_video") or {}
        just = "; ".join(f"{M.COMP_LABEL[k]} {c['pontos']}/{c['max']}: {c['motivo']}"
                         for k, c in (d.get("components") or {}).items())
        if d.get("motivo_descarte"):
            just = d["motivo_descarte"]
        out.append([d.get("rank") or "", CAT.get(d.get("category"), d.get("category")),
                    d.get("score") if d.get("score") is not None else "",
                    ch.get("title", ""), COUNTRIES.get(ch.get("country"), ch.get("country")) or "localização não confirmada",
                    ch.get("subs") if ch.get("subs") is not None else "oculto",
                    v.get("title", ""), M.SHORT_LABEL.get(v.get("short_class"), ""),
                    (v.get("published") or "")[:10], v.get("views", ""), v.get("views_per_day", ""),
                    d.get("views_subs") if d.get("views_subs") is not None else "",
                    d.get("vs_channel") if d.get("vs_channel") is not None else "",
                    v.get("likes", "") if v.get("likes") is not None else "",
                    v.get("comments", "") if v.get("comments") is not None else "",
                    f"{vel['per_hour']} views/h" if vel.get("confirmed") else "ainda não confirmada",
                    video_url(v) if v.get("id") else "",
                    "https://www.youtube.com/channel/" + ch["id"] if ch.get("id") else "", just])
    return out


def to_csv(search_id, include_rejected=False):
    buf = io.StringIO()
    def cell(x):
        s = str(x if x is not None else "")
        if isinstance(x, float):
            s = s.replace(".", ",")
        elif isinstance(x, str) and s.lstrip().startswith(("=", "+", "-", "@")):
            s = "'" + s  # título que o Excel leria como fórmula
        return '"' + s.replace('"', '""') + '"'
    buf.write(";".join(cell(h) for h in HEAD) + "\r\n")
    for row in rows_for(search_id, include_rejected):
        buf.write(";".join(cell(x) for x in row) + "\r\n")
    return ("﻿" + buf.getvalue()).encode("utf-8")


def _col(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def to_xlsx(search_id, include_rejected=True):
    rows = [HEAD] + rows_for(search_id, include_rejected)
    sheet = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews>',
             '<cols><col min="1" max="3" width="10" customWidth="1"/><col min="4" max="4" width="28" customWidth="1"/>'
             '<col min="5" max="6" width="14" customWidth="1"/><col min="7" max="7" width="50" customWidth="1"/>'
             '<col min="8" max="16" width="14" customWidth="1"/><col min="17" max="18" width="45" customWidth="1"/>'
             '<col min="19" max="19" width="90" customWidth="1"/></cols><sheetData>']
    for i, row in enumerate(rows, 1):
        cells = []
        for j, val in enumerate(row, 1):
            ref = f"{_col(j)}{i}"
            style = ' s="1"' if i == 1 else ""
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}"{style}><v>{val}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"{style}><is><t xml:space="preserve">'
                             f'{escape(str(val))}</t></is></c>')
        sheet.append(f'<row r="{i}">' + "".join(cells) + "</row>")
    sheet.append("</sheetData></worksheet>")
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Radar" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>',
        "xl/styles.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>'
        '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFC1121F"/><bgColor indexed="64"/></patternFill></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs>'
        '</styleSheet>',
        "xl/worksheets/sheet1.xml": "".join(sheet),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return buf.getvalue()


# ---------------- PDF mínimo (Helvetica, WinAnsi) ----------------
def _pdf_text(s):
    s = str(s).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("–", "-").replace("—", "-")
    s = s.replace("≥", ">=").replace("…", "...")
    return s.encode("cp1252", "replace").decode("latin-1")


def _wrap(text, width):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [""]


def to_pdf(search_id):
    s = db.q("SELECT * FROM searches WHERE id=?", (search_id,), one=True) or {}
    filt = json.loads(s.get("filters") or "{}")
    summ = json.loads(s.get("summary") or "{}")
    lines = [("B", 16, "RADAR VIRAL GLOBAL - Relatorio da varredura #%s" % search_id),
             ("N", 9, "Data: " + dt.datetime.fromtimestamp(s.get("ts") or 0).strftime("%d/%m/%Y %H:%M") +
              f"   Modo {filt.get('mode')}   Formato: {filt.get('format')}   Idade: {filt.get('age_days')} dias   "
              f"Inscritos max.: {filt.get('max_subs')}   Pais: {COUNTRIES.get(filt.get('country'), 'mundo exceto Brasil')}"),
             ("N", 9, f"Aprovados: {summ.get('aprovados', 0)}  |  Candidatos: {summ.get('candidatos', 0)}  |  "
              f"Cota gasta: {s.get('quota_used', 0)} unidades"),
             ("N", 9, "Dados da API oficial do YouTube. Velocidade so e calculada entre snapshots proprios."),
             ("N", 6, "")]
    for row in rows_for(search_id):
        d = dict(zip(HEAD, row))
        lines.append(("B", 11, f"#{d['Posição']}  {d['Canal']}  -  nota {d['Nota']}  ({d['Categoria']})"))
        lines.append(("N", 9, f"Pais: {d['País']}   Inscritos: {d['Inscritos']}   Formato: {d['Formato']}"))
        for ln in _wrap("Video: " + d["Vídeo"], 120):
            lines.append(("N", 9, ln))
        lines.append(("N", 9, f"Views: {d['Views']}   Views/dia: {d['Views/dia']}   Views/inscritos: "
                      f"{d['Views/inscritos']}   x mediana do canal: {d['x Mediana do canal']}   "
                      f"Velocidade: {d['Velocidade (snapshots)']}"))
        lines.append(("N", 8, d["Link do vídeo"] + "   " + d["Link do canal"]))
        for part in str(d["Justificativa"]).split("; "):
            for ln in _wrap(part, 135):
                lines.append(("N", 8, "  " + ln))
        lines.append(("N", 6, ""))
    # paginação (A4 paisagem 842 x 595)
    pages, cur, y = [], [], 560
    for font, size, text in lines:
        h = size + 4
        if y - h < 30:
            pages.append(cur)
            cur, y = [], 560
        y -= h
        cur.append((font, size, 30, y, text))
    pages.append(cur)
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None,
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for p in pages:
        ops = ["0.76 0.07 0.12 rg 0 585 842 10 re f 0 0 0 rg"]
        for font, size, x, y, text in p:
            ops.append(f"BT /{'F2' if font == 'B' else 'F1'} {size} Tf {x} {y} Td ({_pdf_text(text)}) Tj ET")
        stream = "\n".join(ops).encode("latin-1")
        objs.append(f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream")
        content_id = len(objs)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 595] /Resources << /Font << /F1 3 0 R "
                    f"/F2 4 0 R >> >> /Contents {content_id} 0 R >>")
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>"
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(out.tell())
        body = o if isinstance(o, bytes) else o.encode("latin-1")
        out.write(f"{i} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return out.getvalue()
