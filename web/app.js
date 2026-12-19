/* RADAR VIRAL GLOBAL - interface (sem bibliotecas externas).
   A chave do YouTube NUNCA chega aqui: o navegador só fala com o servidor local. */
"use strict";
const $app = document.getElementById("app");
const S = { status: null, options: null };

/* ---------------- utilidades ---------------- */
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nf = new Intl.NumberFormat("pt-BR");
const n = v => v === null || v === undefined || v === "" ? "—" : nf.format(Math.round(v));
const nc = v => v === null || v === undefined ? "—" : new Intl.NumberFormat("pt-BR", { notation: "compact", maximumFractionDigits: 1 }).format(v);
const dec = (v, d = 2) => v === null || v === undefined ? "—" : Number(v).toLocaleString("pt-BR", { maximumFractionDigits: d, minimumFractionDigits: 0 });
const dt = ts => ts ? new Date(ts * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", year: "2-digit", hour: "2-digit", minute: "2-digit" }) : "—";
const dur = s => { if (s == null) return ""; const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60; return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0"); };
const ago = iso => { if (!iso) return "—"; const d = (Date.now() - new Date(iso)) / 86400000; return d < 1 ? Math.max(1, Math.round(d * 24)) + " h" : Math.round(d) + " d"; };
const isShort = v => v && (v.short_class === "confirmado" || v.short_class === "provavel");
const vurl = v => isShort(v) ? "https://www.youtube.com/shorts/" + v.id : "https://www.youtube.com/watch?v=" + v.id;
const curl = id => "https://www.youtube.com/channel/" + id;
const CAT = { confirmada: "Confirmada", promissora: "Promissora", dados_insuficientes: "Dados insuficientes", descartada: "Descartada", excedente: "Fora do limite" };
const FMT = { confirmado: "Short confirmado", provavel: "Short provável", longo: "Vídeo longo", nao_confirmado: "Formato não confirmado" };
const MODE = { A: "Canais em crescimento", B: "Vídeos virais recentes", C: "Nichos em ascensão" };
const COMP = { crescimento: "Crescimento observado", views_inscritos: "Views/inscritos", vs_canal: "Desempenho vs. média do canal", recencia: "Recência", consistencia: "Consistência", engajamento: "Engajamento", completude: "Completude dos dados" };
let _regionNames = null;
try { _regionNames = new Intl.DisplayNames(["pt-BR"], { type: "region" }); } catch { }
const country = c => { if (!c) return null; if (S.options?.paises?.[c]) return S.options.paises[c]; try { return _regionNames?.of(c) || c; } catch { return c; } };
const countryChip = c => c ? `<span class="chip">📍 ${esc(country(c))}</span>` : `<span class="chip warn" title="O canal não declara país. Idioma não prova país.">📍 localização não confirmada</span>`;
const scoreColor = s => s >= 60 ? "#22c55e" : s >= 40 ? "#f5a524" : "#e11d2e";

async function api(path, opts = {}) {
  const o = { headers: {} };
  if (opts.body !== undefined) { o.method = "POST"; o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(opts.body); }
  const r = await fetch(path, o);
  let j; try { j = await r.json(); } catch { j = {}; }
  if (!r.ok) throw new Error(j.erro || ("Erro " + r.status));
  return j;
}
function toast(msg) {
  const t = document.createElement("div"); t.className = "toast"; t.textContent = msg;
  document.body.appendChild(t); setTimeout(() => t.remove(), 4500);
}
function errBox(e) { return `<div class="card note"><b>Não foi possível concluir.</b><br>${esc(e.message || e)}</div>`; }

async function refreshStatus() {
  try {
    S.status = await api("/api/status");
    const s = S.status, pct = Math.min(100, s.cota_hoje / s.cota_limite * 100);
    document.getElementById("quotaBar").style.width = pct + "%";
    document.getElementById("quotaTxt").innerHTML = `<b style="color:#fff">${n(s.cota_hoje)}</b> de ${n(s.cota_limite)} unidades<br><span class="dim">zera à meia-noite do Pacífico</span>`;
  } catch (e) { /* servidor fora */ }
  return S.status;
}

/* ---------------- roteador ---------------- */
const routes = { "": viewDashboard, varredura: viewScan, busca: viewResults, canal: viewChannel, radar: viewRadar, historico: viewHistory, config: viewConfig, estudio: viewStudio, projeto: viewProject /* V3 */ };
async function router() {
  const [r, arg] = location.hash.replace(/^#\/?/, "").split("/");
  document.querySelectorAll("#nav a").forEach(a => a.classList.toggle("on", a.dataset.r === (r === "busca" ? "historico" : r === "canal" ? "" : r === "projeto" ? "estudio" : r)));
  await refreshStatus();
  if (!S.options) S.options = await api("/api/options").catch(() => ({ paises: {}, idiomas: {} }));
  window.scrollTo(0, 0);
  if (S.status && !S.status.has_key && r !== "config") return viewNoKey();
  $app.innerHTML = `<div class="empty"><span class="spinner"></span> Carregando…</div>`;
  try { await (routes[r] || viewDashboard)(arg); } catch (e) { $app.innerHTML = errBox(e); }
}
window.addEventListener("hashchange", router);

/* ---------------- tela sem chave ---------------- */
function viewNoKey() {
  $app.innerHTML = `
  <div class="setup">
    <div class="hero"><div class="grow"><h1>Falta só a chave do YouTube</h1>
      <p class="sub" style="margin:0">O Radar usa apenas a API oficial do YouTube. Sem a chave ele não mostra nada — nunca mostramos dados de exemplo ou inventados.</p></div></div>
    <div class="card">
      <h3>Como pegar a chave grátis (uns 5 minutos)</h3>
      <ol>
        <li>Abra o <a href="https://console.cloud.google.com/projectcreate" target="_blank" rel="noopener">Google Cloud Console</a> e entre com sua conta Google.</li>
        <li>Crie um projeto (qualquer nome, ex.: <code>radar-viral</code>).</li>
        <li>Ative a <a href="https://console.cloud.google.com/apis/library/youtube.googleapis.com" target="_blank" rel="noopener">YouTube Data API v3</a> (botão <b>Ativar</b>).</li>
        <li>Vá em <a href="https://console.cloud.google.com/apis/credentials" target="_blank" rel="noopener">Credenciais</a> → <b>Criar credenciais</b> → <b>Chave de API</b>. Copie a chave.</li>
        <li>Recomendado: clique na chave → <b>Restrições de API</b> → marque só <b>YouTube Data API v3</b> → Salvar.</li>
        <li>Clique no botão abaixo. O arquivo <code>.env</code> abre no Bloco de Notas. Cole a chave depois de <code>YOUTUBE_API_KEY=</code>, salve (Ctrl+S) e feche.</li>
        <li>Volte aqui e clique em <b>Já colei a chave</b>. Não precisa reiniciar.</li>
      </ol>
      <div class="row" style="margin-top:14px">
        <button class="btn red" id="openEnv">📝 Abrir o arquivo .env</button>
        <button class="btn" id="recheck">✔ Já colei a chave</button>
      </div>
      <p class="small dim" style="margin-top:14px">A chave fica só no arquivo <code>.env</code> do seu computador e é usada apenas pelo servidor local. Ela nunca é enviada ao navegador. Não cole a chave em chats.</p>
    </div>
    <div class="card" style="margin-top:14px">
      <h3>Quanto custa em cota</h3>
      <p class="muted" style="margin:0">É grátis. O Google dá <b>10.000 unidades por dia</b>. Uma busca (<code>search.list</code>) custa 100; consultar vídeos e canais custa 1 a cada 50. Uma varredura típica gasta de <b>200 a 300 unidades</b> — dá umas 30 varreduras por dia. A cota gasta aparece em cada varredura.</p>
    </div>
  </div>`;
  document.getElementById("openEnv").onclick = async () => { const r = await api("/api/open-env", { body: {} }).catch(e => ({ ok: false, msg: e.message })); toast(r.ok ? "Bloco de Notas aberto com o .env" : "Abra manualmente o arquivo .env na pasta do Radar"); };
  document.getElementById("recheck").onclick = async () => { await refreshStatus(); if (S.status.has_key) { toast("Chave encontrada!"); router(); } else toast("Ainda não encontrei a chave no .env. Salvou o arquivo?"); };
}

/* ---------------- painel ---------------- */
async function viewDashboard() {
  const d = await api("/api/dashboard");
  const b = document.getElementById("alertBadge"); b.hidden = !d.alertas_novos; b.textContent = d.alertas_novos;
  $app.innerHTML = `
  <div class="hero">
    <div class="grow"><h1>Painel</h1><p class="sub" style="margin:0">Descubra canais pequenos crescendo fora do Brasil — Shorts e vídeos longos, só com dados reais da API oficial.</p></div>
    <a class="btn red bigbtn" href="#/varredura">▶ INICIAR NOVA VARREDURA</a>
  </div>
  <div class="grid stats">
    ${stat("Varreduras", d.varreduras)}${stat("Canais aprovados", d.canais_aprovados, 1)}${stat("Confirmadas", d.confirmadas)}
    ${stat("Monitorados", d.monitorados)}${stat("Alertas novos", d.alertas_novos, d.alertas_novos)}${stat("Snapshots", d.snapshots)}
    ${stat("Cota hoje", n(S.status.cota_hoje) + "<span class='small muted'> / " + n(S.status.cota_limite) + "</span>")}
  </div>
  <h2>Melhores oportunidades recentes</h2>
  ${d.top.length ? `<div class="grid results">${d.top.map(r => resultCard(r, [], true)).join("")}</div>` : `<div class="card empty">Nenhuma varredura ainda. Clique em <b>INICIAR NOVA VARREDURA</b>.</div>`}
  <h2>Últimas varreduras</h2>
  ${d.recentes.length ? historyTable(d.recentes) : `<div class="card empty">Sem histórico.</div>`}`;
  bindCards();
}
const stat = (l, v, red) => `<div class="card stat ${red ? "red" : ""}"><div class="v">${typeof v === "number" ? n(v) : v}</div><div class="l">${l}</div></div>`;

/* ---------------- nova varredura ---------------- */
const F = JSON.parse(localStorage.getItem("radarFiltros") || "null") || { mode: "A", format: "ambos", age_days: 7, max_subs: 100000, min_views: 10000, country: "WORLD", include_unknown: true, language: "", niche: "", limit: 20, depth: 2, check_shorts: true };
function seg(key, opts) { return `<div class="seg" data-k="${key}">${opts.map(([v, l]) => `<button type="button" data-v="${v}" class="${String(F[key]) === String(v) ? "on" : ""}">${l}</button>`).join("")}</div>`; }
async function viewScan() {
  const P = S.options.paises, L = S.options.idiomas;
  $app.innerHTML = `
  <h1>Nova varredura</h1><p class="sub">Escolha o modo e os filtros. Tudo passa por 10 etapas de aprovação antes de aparecer.</p>
  <div class="grid modes">
    ${[["A", "Canais em crescimento", "Analisa os últimos 20 vídeos de cada canal e encontra quem está muito acima da própria média."],
       ["B", "Vídeos virais recentes", "Vídeos novos com muitas views/dia e views/inscritos, comparados aos outros do mesmo canal."],
       ["C", "Nichos em ascensão", "Descobre temas que vários canais pequenos estão bombando — sem lista fixa de nichos."]]
      .map(([k, t, d]) => `<div class="card mode ${F.mode === k ? "on" : ""}" data-mode="${k}"><div class="t"><b>Modo ${k}</b> · ${t}</div><div class="small muted">${d}</div></div>`).join("")}
  </div>
  <div class="card"><div class="grid form">
    <label class="f">Formato ${seg("format", [["ambos", "Os dois"], ["shorts", "Shorts"], ["longos", "Longos"]])}</label>
    <label class="f">Idade do vídeo ${seg("age_days", [[1, "1 d"], [3, "3 d"], [7, "7 d"], [14, "14 d"], [30, "30 d"]])}</label>
    <label class="f">Inscritos máximos <select data-k="max_subs">${[5000, 10000, 50000, 100000, 250000, 500000].map(v => `<option value="${v}" ${F.max_subs == v ? "selected" : ""}>até ${nc(v)}</option>`).join("")}</select></label>
    <label class="f">Views mínimas <select data-k="min_views">${[0, 1000, 5000, 10000, 50000, 100000, 500000, 1000000].map(v => `<option value="${v}" ${F.min_views == v ? "selected" : ""}>${v ? nc(v) + "+" : "sem mínimo"}</option>`).join("")}</select></label>
    <label class="f">País (dado público do canal) <select data-k="country"><option value="WORLD">🌍 Mundo todo exceto Brasil</option>${Object.entries(P).filter(([k]) => k !== "BR").sort((a, b) => a[1].localeCompare(b[1])).map(([k, v]) => `<option value="${k}" ${F.country === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
    <label class="f">Idioma <select data-k="language"><option value="">Qualquer</option>${Object.entries(L).map(([k, v]) => `<option value="${k}" ${F.language === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
    <label class="f">Nicho (texto livre, opcional) <input type="text" data-k="niche" value="${esc(F.niche)}" placeholder="ex.: woodworking, ai tools, true crime"></label>
    <label class="f">Resultados ${seg("limit", [[5, "5"], [10, "10"], [15, "15"], [20, "20"]])}</label>
    <label class="f">Profundidade da busca ${seg("depth", [[1, "Rápida"], [2, "Normal"], [3, "Funda"]])}</label>
  </div>
  <div class="row" style="margin-top:14px">
    <label class="row small muted" id="unkWrap"><input type="checkbox" data-k="include_unknown" ${F.include_unknown ? "checked" : ""}> Incluir canais sem país declarado (aparecem como “localização não confirmada” e nunca como confirmados)</label>
    <label class="row small muted"><input type="checkbox" data-k="check_shorts" ${F.check_shorts ? "checked" : ""}> Checar youtube.com/shorts/ nos aprovados (sem seguir redirecionamento)</label>
  </div>
  <div class="row" style="margin-top:16px">
    <div class="grow small muted" id="est"></div>
    <button class="btn red bigbtn" id="go">▶ INICIAR VARREDURA</button>
  </div></div>
  <div id="prog"></div>`;
  const save = () => { localStorage.setItem("radarFiltros", JSON.stringify(F)); estimate(); document.getElementById("unkWrap").style.display = F.country === "WORLD" ? "" : "none"; };
  $app.querySelectorAll(".mode").forEach(m => m.onclick = () => { F.mode = m.dataset.mode; $app.querySelectorAll(".mode").forEach(x => x.classList.toggle("on", x === m)); save(); });
  $app.querySelectorAll(".seg").forEach(sg => sg.querySelectorAll("button").forEach(btn => btn.onclick = () => {
    const k = sg.dataset.k; F[k] = isNaN(btn.dataset.v) ? btn.dataset.v : Number(btn.dataset.v);
    sg.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn)); save();
  }));
  $app.querySelectorAll("select[data-k],input[data-k]").forEach(el => el.onchange = el.oninput = () => {
    const k = el.dataset.k; F[k] = el.type === "checkbox" ? el.checked : (el.tagName === "SELECT" && !isNaN(el.value) && el.value !== "" ? Number(el.value) : el.value); save();
  });
  save();
  document.getElementById("go").onclick = startScan;
}
async function estimate() {
  const e = await api("/api/estimate", { body: F }).catch(() => null);
  if (!e) return;
  const left = S.status.cota_limite - S.status.cota_hoje;
  document.getElementById("est").innerHTML = `Custo estimado: <b style="color:#fff">${e.min}–${e.max} unidades</b> de cota (sobram ${n(left)} hoje).${F.mode === "C" ? " O Modo C faz 2 buscas extras nos termos que ele descobre." : ""}`;
}
async function startScan() {
  const btn = document.getElementById("go"); btn.disabled = true;
  const prog = document.getElementById("prog");
  prog.innerHTML = `<h2><span class="spinner"></span> Varrendo o YouTube…</h2><div class="log" id="log"></div>`;
  let job;
  try { job = (await api("/api/scan", { body: F })).job; } catch (e) { prog.innerHTML = errBox(e); btn.disabled = false; return; }
  const logEl = document.getElementById("log");
  const tick = async () => {
    const j = await api("/api/job/" + job).catch(() => null);
    if (!j) return setTimeout(tick, 1500);
    logEl.innerHTML = j.log.map(l => `<div><span class="t">${l.t}s</span>${esc(l.msg)}</div>`).join("");
    logEl.scrollTop = 1e9;
    if (j.status === "rodando") return setTimeout(tick, 1000);
    refreshStatus();
    if (j.status === "ok") location.hash = "#/busca/" + j.search_id;
    else { prog.insertAdjacentHTML("afterbegin", errBox(j.error)); prog.querySelector("h2").remove(); btn.disabled = false; }
  };
  tick();
}

/* ---------------- resultados ---------------- */
function velLabel(vel) {
  if (!vel || !vel.confirmed) return `<span class="chip warn" title="Calculamos velocidade só entre snapshots nossos.">⏱ velocidade ainda não confirmada</span>`;
  let s = `⏱ ${n(vel.per_hour)} views/h em ${dec(vel.hours, 1)} h`;
  if (vel.accel_pct != null) s += ` · ${vel.accel_pct >= 0 ? "▲" : "▼"} ${dec(Math.abs(vel.accel_pct), 0)}%`;
  return `<span class="chip ${vel.accel_pct != null && vel.accel_pct < 0 ? "" : "red"}">${s}</span>`;
}
function resultCard(r, monitored = [], compact = false) {
  const v = r.video, ch = r.channel, sc = r.score ?? 0, mon = monitored.includes(ch.id);
  const comps = Object.entries(r.components || {}).map(([k, c]) => `<span>${COMP[k]}</span><span style="text-align:right"><b>${dec(c.pontos, 1)}</b>/${c.max}</span><div class="cb"><i style="width:${c.pontos / c.max * 100}%"></i></div><div class="why">${esc(c.motivo)}</div>`).join("");
  const steps = (r.steps || []).map(s => `<li><span class="i ${s.ok === true ? "ok" : s.ok === false ? "no" : "na"}">${s.ok === true ? "✓" : s.ok === false ? "✗" : "!"}</span><span><b>${s.n}. ${esc(s.etapa)}:</b> ${esc(s.msg)}</span></li>`).join("");
  return `<div class="card res">
    <a class="thumb" href="${vurl(v)}" target="_blank" rel="noopener">
      <img loading="lazy" src="${esc(v.thumb)}" alt="">
      ${r.rank ? `<span class="rank">#${r.rank}</span>` : ""}
      <span class="score" style="box-shadow: inset 0 0 0 3px ${scoreColor(sc)}"><span>${Math.round(sc)}<small>/100</small></span></span>
      <span class="fmt chip ${isShort(v) ? "red" : ""}">${FMT[v.short_class] || ""}</span>
      <span class="dur">${dur(v.duration_s)}</span>
    </a>
    <div class="body">
      <div class="row" style="gap:6px"><span class="chip ${r.category}">${CAT[r.category] || r.category}</span>${countryChip(ch.country)}<span class="chip">há ${ago(v.published)}</span></div>
      <a class="vt" href="${vurl(v)}" target="_blank" rel="noopener">${esc(v.title)}</a>
      <div class="chan">${ch.avatar ? `<img src="${esc(ch.avatar)}" alt="">` : ""}<a href="#/canal/${ch.id}">${esc(ch.title)}</a><span class="small muted">· ${ch.subs != null ? nc(ch.subs) + " inscritos" : "inscritos ocultos"}</span><a class="small dim" href="${curl(ch.id)}" target="_blank" rel="noopener" title="Abrir canal no YouTube">↗</a></div>
      <div class="kpis">
        <div class="kpi"><b>${nc(v.views)}</b><span>views</span></div>
        <div class="kpi"><b>${nc(v.views_per_day)}</b><span>views/dia</span></div>
        <div class="kpi"><b>${dec(r.views_subs, 1)}</b><span>views/insc.</span></div>
        <div class="kpi"><b>${r.vs_channel != null ? dec(r.vs_channel, 1) + "x" : "—"}</b><span>vs. canal</span></div>
      </div>
      <div>${velLabel(r.vel_video)}</div>
      ${compact ? "" : `<details class="just"><summary>Por que foi aprovado? (nota + 10 etapas)</summary><div class="comp">${comps}</div><ul class="steps">${steps}</ul>
        ${v.short_evidence ? `<p class="small dim" style="margin:6px 0 0">Formato: ${esc(v.short_evidence.join(" · "))}</p>` : ""}</details>`}
      <div class="actions">
        <a class="btn sm" href="#/canal/${ch.id}">Página do canal</a>
        ${v.embeddable ? `<button class="btn sm" data-play="${v.id}" data-vert="${isShort(v) ? 1 : 0}" data-title="${esc(v.title)}">▶ Assistir aqui</button>` : `<span class="small dim" title="O dono do vídeo não permite incorporar">player embutido não permitido</span>`}
        ${r.search_id ? `<button class="btn sm" data-studio-search="${r.search_id}" data-studio-video="${esc(v.id)}" title="Criar um projeto no Estúdio Viral IA a partir desta oportunidade">🎬 Enviar ao Estúdio</button>` : ""}
        ${compact ? "" : `<button class="btn sm ${mon ? "red" : ""}" data-mon="${ch.id}" data-title="${esc(ch.title)}" data-on="${mon ? 1 : 0}">${mon ? "★ Monitorando" : "☆ Monitorar"}</button>`}
      </div>
    </div></div>`;
}
function bindCards(root = $app) {
  bindStudioButtons(root); /* V3 */
  root.querySelectorAll("[data-play]").forEach(b => b.onclick = () => player(b.dataset.play, b.dataset.vert === "1", b.dataset.title));
  root.querySelectorAll("[data-mon]").forEach(b => b.onclick = async () => {
    const on = b.dataset.on !== "1";
    await api(`/api/channel/${b.dataset.mon}/monitor`, { body: { on, title: b.dataset.title } });
    b.dataset.on = on ? "1" : "0"; b.classList.toggle("red", on); b.textContent = on ? "★ Monitorando" : "☆ Monitorar";
    toast(on ? "Canal adicionado ao Meu Radar" : "Canal removido do Meu Radar");
  });
}
function player(id, vert, title) {
  const o = document.createElement("div"); o.className = "overlay";
  o.innerHTML = `<div class="modal"><div class="mh"><b class="grow">${esc(title)}</b><a class="btn sm" href="${vert ? "https://www.youtube.com/shorts/" + id : "https://www.youtube.com/watch?v=" + id}" target="_blank" rel="noopener">Abrir no YouTube ↗</a><button class="btn sm" id="x">✕</button></div>
    <div style="padding:12px;${vert ? "display:flex;justify-content:center" : ""}"><div class="embed ${vert ? "vert" : ""}" style="${vert ? "height:78vh" : ""}"><iframe src="https://www.youtube-nocookie.com/embed/${id}?autoplay=1&rel=0" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe></div></div></div>`;
  o.onclick = e => { if (e.target === o || e.target.id === "x") o.remove(); };
  document.body.appendChild(o);
}
async function viewResults(id) {
  const d = await api("/api/search/" + id), s = d.search, f = s.filters, sm = s.summary || {};
  const fil = `Modo ${f.mode} (${MODE[f.mode]}) · ${f.format === "ambos" ? "Shorts + longos" : f.format} · até ${f.age_days} dias · até ${nc(f.max_subs)} inscritos · ${f.min_views ? nc(f.min_views) + "+ views · " : ""}${f.country === "WORLD" ? "mundo exceto Brasil" : country(f.country)}${f.language ? " · " + (S.options.idiomas[f.language] || f.language) : ""}${f.niche ? " · nicho “" + esc(f.niche) + "”" : ""}`;
  const rej = d.rejected;
  d.results.forEach(r => { r.search_id = s.id; }); /* V3: permite enviar ao Estúdio */
  const niches = sm.nichos || [];
  $app.innerHTML = `
  <div class="row"><div class="grow"><h1>Varredura #${s.id}</h1><p class="sub">${dt(s.ts)} · ${fil}</p></div>
    <a class="btn" href="/api/export/${s.id}.csv">⬇ CSV</a><a class="btn" href="/api/export/${s.id}.xlsx">⬇ Excel</a><a class="btn" href="/api/export/${s.id}.pdf">⬇ PDF</a><a class="btn" href="/api/export/${s.id}.json" title="Para alimentar a Vila de Canais no futuro">⬇ JSON</a></div>
  ${s.status === "erro" ? errBox(sm.erro || "erro") : ""}
  <div class="grid stats">
    ${stat("Aprovados", sm.aprovados ?? 0, 1)}${stat("Confirmadas", sm.confirmadas ?? 0)}${stat("Promissoras", sm.promissoras ?? 0)}
    ${stat("Dados insuficientes", sm.dados_insuficientes ?? 0)}${stat("Descartados", sm.descartadas ?? 0)}${stat("Candidatos", sm.candidatos ?? 0)}
    ${stat("Cota gasta", n(s.quota_used) + "<span class='small muted'> un.</span>")}
  </div>
  ${sm.cota ? `<p class="small dim">Chamadas: ${Object.entries(sm.cota.chamadas || {}).map(([k, v]) => `${k} × ${v}`).join(" · ")} · respostas do cache: ${sm.cota.cache || 0}</p>` : ""}
  ${niches.length ? `<h2>Nichos em ascensão descobertos</h2><div class="grid niches">${niches.map(nn => `<div class="card niche"><div class="n">${esc(nn.nicho)}</div><div class="small muted">${nn.canais} canais pequenos · nota média ${dec(nn.nota_media, 0)} · ${dec(nn.views_inscritos_media, 1)} views/inscrito</div><div class="small dim" style="margin:6px 0">${Object.entries(nn.paises).map(([k, v]) => esc(country(k) || k) + " (" + v + ")").join(", ")}</div>${nn.exemplos.map(e => `<div class="small">• <a href="#/canal/${e.canal_id}">${esc(e.canal)}</a>: <a class="dim" href="https://www.youtube.com/watch?v=${e.video_id}" target="_blank" rel="noopener">${esc(e.video.slice(0, 60))}</a></div>`).join("")}</div>`).join("")}</div>` : ""}
  <h2>Aprovados (${d.results.length})</h2>
  ${d.results.length ? `<div class="grid results">${d.results.map(r => resultCard(r, d.monitorados)).join("")}</div>` : `<div class="card empty">Nenhum canal passou nas 10 etapas com esses filtros. Veja abaixo os motivos e tente ampliar idade, inscritos ou tirar as views mínimas.</div>`}
  <h2>Não aprovados (${rej.length}) — com o motivo</h2>
  <div class="row" style="margin-bottom:8px">${["descartada", "dados_insuficientes", "excedente"].map(c => `<span class="chip ${c}">${CAT[c]}: ${rej.filter(r => r.category === c).length}</span>`).join("")}</div>
  <div class="card tablewrap"><table><thead><tr><th>Vídeo</th><th>Canal</th><th>Categoria</th><th>Nota</th><th>Motivo</th></tr></thead><tbody>
  ${rej.slice(0, 250).map(r => `<tr><td>${r.video ? `<a href="${vurl(r.video)}" target="_blank" rel="noopener">${esc((r.video.title || "").slice(0, 70))}</a>` : "—"}</td><td>${r.channel ? `<a href="#/canal/${r.channel.id}">${esc(r.channel.title)}</a><div class="small dim">${r.channel.subs != null ? nc(r.channel.subs) + " insc." : ""} ${esc(country(r.channel.country) || "país não declarado")}</div>` : "—"}</td><td><span class="chip ${r.category}">${CAT[r.category]}</span></td><td>${r.score != null ? Math.round(r.score) : "—"}</td><td class="small">${esc(r.motivo_descarte || (r.category === "excedente" ? "Aprovado, mas ficou fora do limite de resultados escolhido" : (r.steps || []).filter(s => s.ok === null).map(s => s.msg).join("; ")))}</td></tr>`).join("")}
  </tbody></table></div>`;
  bindCards();
}

/* ---------------- gráficos SVG ---------------- */
function barChart(vals, labels, hi, fmt = nc) {
  const W = 760, H = 220, pad = 34, max = Math.max(1, ...vals), bw = (W - pad * 2) / Math.max(vals.length, 1);
  const bars = vals.map((v, i) => { const h = (v / max) * (H - 50); return `<g><rect x="${pad + i * bw + 3}" y="${H - 24 - h}" width="${Math.max(bw - 6, 2)}" height="${h}" rx="3" fill="${hi(i) ? "#e11d2e" : "#3a3a46"}"><title>${esc(labels[i])}: ${n(v)}</title></rect>${vals.length <= 20 ? `<text x="${pad + i * bw + bw / 2}" y="${H - 28 - h}" fill="#9a9aa8" font-size="10" text-anchor="middle">${fmt(v)}</text>` : ""}</g>`; }).join("");
  return `<svg class="chart" viewBox="0 0 ${W} ${H}"><line x1="${pad}" x2="${W - pad}" y1="${H - 24}" y2="${H - 24}" stroke="#2a2a33"/>${bars}<text x="${pad}" y="${H - 6}" fill="#6c6c78" font-size="11">mais antigo</text><text x="${W - pad}" y="${H - 6}" fill="#6c6c78" font-size="11" text-anchor="end">mais recente</text></svg>`;
}
function lineChart(pts, key) {
  if (pts.length < 2) return `<div class="empty small">Precisa de pelo menos 2 snapshots para desenhar a curva. ${pts.length ? "Já temos 1: velocidade ainda não confirmada." : ""}</div>`;
  const W = 760, H = 200, pad = 40, xs = pts.map(p => p.ts), ys = pts.map(p => p[key]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const X = t => pad + (t - x0) / Math.max(x1 - x0, 1) * (W - pad * 2), Y = v => H - 28 - (v - y0) / Math.max(y1 - y0, 1) * (H - 60);
  const d = pts.map((p, i) => (i ? "L" : "M") + X(p.ts).toFixed(1) + " " + Y(p[key]).toFixed(1)).join(" ");
  return `<svg class="chart" viewBox="0 0 ${W} ${H}"><path d="${d}" fill="none" stroke="#e11d2e" stroke-width="2.5"/>${pts.map(p => `<circle cx="${X(p.ts)}" cy="${Y(p[key])}" r="3.5" fill="#ff3b4b"><title>${dt(p.ts)}: ${n(p[key])}</title></circle>`).join("")}<text x="${pad}" y="${H - 8}" fill="#6c6c78" font-size="11">${dt(x0)}</text><text x="${W - pad}" y="${H - 8}" fill="#6c6c78" font-size="11" text-anchor="end">${dt(x1)}</text><text x="${pad - 4}" y="${Y(y1) + 4}" fill="#9a9aa8" font-size="11" text-anchor="end">${nc(y1)}</text><text x="${pad - 4}" y="${Y(y0) + 4}" fill="#9a9aa8" font-size="11" text-anchor="end">${nc(y0)}</text></svg>`;
}
function md(t) {
  let h = esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  h = h.split(/\n/).map(l => {
    if (/^#{1,4}\s/.test(l)) return `<h3>${l.replace(/^#+\s/, "")}</h3>`;
    l = l.replace(/(VERIFICADO:)/g, `<b class="ver">$1</b>`).replace(/(HIPÓTESE:)/g, `<b class="hip">$1</b>`);
    if (/^\s*[-*•]\s/.test(l)) return `<div style="padding-left:14px">• ${l.replace(/^\s*[-*•]\s/, "")}</div>`;
    return l.trim() ? `<div>${l}</div>` : `<div style="height:6px"></div>`;
  }).join("");
  return h;
}

/* ---------------- página do canal ---------------- */
async function viewChannel(id, refresh) {
  const d = await api("/api/channel/" + id + (refresh ? "?refresh=1" : "")), ch = d.channel, b = d.baseline, vids = d.videos;
  const chron = [...vids].reverse(), med = b.median_views || 0;
  $app.innerHTML = `
  ${ch.banner ? `<div class="banner" style="background-image:url('${esc(ch.banner)}=w1600')"></div>` : ""}
  <div class="card chead" style="position:relative">
    <img class="av" src="${esc(ch.avatar || "")}" alt="">
    <div class="grow"><h1>${esc(ch.title)}</h1>
      <div class="row" style="gap:6px;margin:6px 0">${countryChip(ch.country)}${ch.custom_url ? `<span class="chip">${esc(ch.custom_url)}</span>` : ""}<span class="chip">criado em ${ch.created ? new Date(ch.created).toLocaleDateString("pt-BR") : "—"}</span></div>
      <div class="small muted">${esc((ch.description || "").slice(0, 260))}</div></div>
    <div class="row"><a class="btn" href="${curl(ch.id)}" target="_blank" rel="noopener">Abrir no YouTube ↗</a>
      <button class="btn ${d.monitorado ? "red" : ""}" data-mon="${ch.id}" data-title="${esc(ch.title)}" data-on="${d.monitorado ? 1 : 0}">${d.monitorado ? "★ Monitorando" : "☆ Monitorar"}</button>
      <button class="btn" data-studio-channel="${esc(ch.id)}" title="Criar um projeto no Estúdio Viral IA a partir deste canal">🎬 Enviar ao Estúdio</button>
      <button class="btn" id="refresh" title="Busca os dados de novo na API (≈3 unidades)">↻ Atualizar</button></div>
  </div>
  <div class="grid stats" style="margin-top:14px">
    ${stat("Inscritos", ch.subs != null ? nc(ch.subs) : "ocultos")}${stat("Views totais", nc(ch.total_views))}${stat("Vídeos", n(ch.video_count))}
    ${stat("Mediana de views (últimos 20)", nc(b.median_views))}${stat("Vídeos nos últimos 30 dias", n(b.uploads_30d))}${stat("Vídeos ≥ 2x a mediana", n(b.above_2x), 1)}
    ${stat("Engajamento médio", b.engagement != null ? dec(b.engagement * 100, 1) + "%" : "—")}${stat("Tendência recente", b.trend ? dec(b.trend, 1) + "x" : "—")}
  </div>
  <p class="small dim">Tendência = views/dia dos 5 vídeos mais recentes ÷ views/dia dos anteriores (dados públicos). Inscritos: ${d.vel_subs.confirmed ? `<b class="ok">+${n(d.vel_subs.per_day)}/dia medido entre nossos snapshots</b>` : "velocidade ainda não confirmada"}.</p>
  <h2>Views dos últimos ${vids.length} vídeos <span class="small muted">(vermelho = 2x ou mais a mediana)</span></h2>
  <div class="card">${vids.length ? barChart(chron.map(v => v.views || 0), chron.map(v => v.title), i => med && chron[i].views >= 2 * med) : "<div class='empty'>Sem vídeos públicos.</div>"}</div>
  <h2>Inscritos ao longo dos nossos snapshots</h2>
  <div class="card">${lineChart(d.subs_series, "subs")}</div>
  <h2>Últimos ${vids.length} vídeos</h2>
  <div class="card tablewrap"><table><thead><tr><th></th><th>Vídeo</th><th>Formato</th><th>Duração</th><th>Views</th><th>Likes</th><th>Coment.</th><th>Views/insc.</th><th>vs. canal</th><th>Velocidade</th></tr></thead><tbody>
  ${vids.map(v => `<tr><td><a href="${vurl(v)}" target="_blank" rel="noopener"><img class="vthumb" loading="lazy" src="${esc(v.thumb)}" alt=""></a></td>
    <td><a href="${vurl(v)}" target="_blank" rel="noopener">${esc(v.title)}</a><div class="small dim">${v.published ? new Date(v.published).toLocaleDateString("pt-BR") : ""} · há ${ago(v.published)}</div>
    ${v.embeddable ? `<button class="btn sm" style="margin-top:4px" data-play="${v.id}" data-vert="${isShort(v) ? 1 : 0}" data-title="${esc(v.title)}">▶ Assistir</button>` : ""}</td>
    <td><span class="chip ${isShort(v) ? "red" : ""}">${FMT[v.short_class]}</span></td><td>${dur(v.duration_s)}</td><td><b>${n(v.views)}</b></td><td>${n(v.likes)}</td><td>${n(v.comments)}</td>
    <td>${dec(v.views_subs, 2)}</td><td style="color:${v.vs_channel >= 2 ? "#ff3b4b" : "inherit"};font-weight:700">${v.vs_channel != null ? dec(v.vs_channel, 1) + "x" : "—"}</td>
    <td class="small">${v.vel.confirmed ? n(v.vel.per_hour) + " views/h" : "<span class='dim'>não confirmada</span>"}</td></tr>`).join("")}
  </tbody></table></div>
  <h2>Análise por IA</h2>
  <div class="card" id="aiBox">
    <p class="small muted" style="margin-top:0">Responde às 10 perguntas (por que cresce, formato, títulos, thumbs, duração, consistência, oportunidade, estratégia original, saturação, nível de oportunidade), separando <b class="ok">VERIFICADO</b> de <b class="na">HIPÓTESE</b>. Usa o Claude Code já logado neste computador.</p>
    ${S.status.ia ? `<button class="btn red" id="aiGo">✦ ${d.ai ? "Gerar análise de novo" : "Gerar análise por IA"}</button>` : `<div class="note small">Claude Code não encontrado neste computador (comando <code>claude</code>).</div>`}
    <div id="aiOut" class="ai" style="margin-top:12px">${d.ai ? `<div class="small dim">Análise de ${dt(d.ai.ts)}</div>` + md(d.ai.text) : ""}</div>
  </div>
  ${d.historico.length ? `<h2>Apareceu nas varreduras</h2><div class="card">${d.historico.map(h => `<div class="small"><a href="#/busca/${h.search_id}">Varredura #${h.search_id}</a> · ${dt(h.ts)} · nota ${Math.round(h.score)} · <span class="chip ${h.category}">${CAT[h.category]}</span></div>`).join("")}</div>` : ""}
  <p class="small dim">Cota usada para abrir esta página: ${d.cota.unidades} unidades (cache: ${d.cota.cache}).</p>`;
  bindCards();
  document.getElementById("refresh").onclick = () => viewChannel(id, true).catch(e => toast(e.message));
  const go = document.getElementById("aiGo");
  if (go) go.onclick = async () => {
    go.disabled = true; const out = document.getElementById("aiOut");
    out.innerHTML = `<span class="spinner"></span> Preparando…`;
    try {
      const { job } = await api(`/api/channel/${id}/ai`, { body: {} });
      const poll = async () => {
        const j = await api("/api/ai/" + job);
        if (j.status === "rodando") { out.innerHTML = `<span class="spinner"></span> ${esc(j.msg)}`; return setTimeout(poll, 2500); }
        go.disabled = false;
        out.innerHTML = j.status === "ok" ? md(j.text) : errBox(j.error);
      };
      poll();
    } catch (e) { out.innerHTML = errBox(e); go.disabled = false; }
  };
}

/* ---------------- MEU RADAR ---------------- */
async function viewRadar() {
  const d = await api("/api/radar");
  api("/api/alerts/seen", { body: {} }).then(() => { document.getElementById("alertBadge").hidden = true; });
  const tr = t => t === "acelerando" ? "red" : t === "desacelerando" ? "descartada" : "";
  $app.innerHTML = `
  <div class="row"><div class="grow"><h1>Meu Radar</h1><p class="sub">Canais monitorados, snapshots e alertas de quem acelerou ou desacelerou.</p></div></div>
  <div class="card row">
    <div class="grow small muted">Snapshot automático a cada <b style="color:#fff">${d.intervalo} h</b> enquanto o Radar estiver aberto · último ciclo: ${dt(d.ultimo_ciclo)} · próximo: ${d.ultimo_ciclo ? dt(d.proximo_ciclo) : "assim que houver vídeos acompanhados"} · ${d.videos_acompanhados} vídeos acompanhados</div>
    <div class="seg" id="intv">${[6, 12, 24].map(h => `<button data-v="${h}" class="${d.intervalo === h ? "on" : ""}">${h} h</button>`).join("")}</div>
    <button class="btn red" id="snapNow">📸 Tirar snapshot agora</button>
  </div>
  <h2>Alertas</h2>
  <div class="card">${d.alertas.length ? d.alertas.map(a => `<div class="alert"><span class="chip ${a.kind === "acelerou" ? "red" : "descartada"}">${a.kind === "acelerou" ? "▲ acelerou" : "▼ desacelerou"}</span><div class="grow"><a href="#/canal/${a.channel_id}">${esc(a.message)}</a></div><span class="small dim">${dt(a.ts)}</span></div>`).join("") : `<div class="empty small">Sem alertas ainda. Eles aparecem quando há 3 ou mais snapshots e a velocidade muda bastante.</div>`}</div>
  <h2>Canais monitorados (${d.canais.length})</h2>
  ${d.canais.length ? `<div class="grid results">${d.canais.map(c => `<div class="card">
    <div class="chan">${c.channel.avatar ? `<img src="${esc(c.channel.avatar)}" alt="">` : ""}<a href="#/canal/${c.channel.id}"><b>${esc(c.channel.title || c.channel.id)}</b></a><a class="small dim" href="${curl(c.channel.id)}" target="_blank" rel="noopener">↗</a></div>
    <div class="row" style="gap:6px;margin:8px 0">${countryChip(c.channel.country)}<span class="chip ${tr(c.tendencia)}">${esc(c.tendencia)}</span></div>
    <div class="kpis" style="grid-template-columns:repeat(3,1fr)"><div class="kpi"><b>${c.channel.subs != null ? nc(c.channel.subs) : "—"}</b><span>inscritos</span></div><div class="kpi"><b>${c.vel_subs.confirmed ? (c.vel_subs.per_day >= 0 ? "+" : "") + n(c.vel_subs.per_day) : "—"}</b><span>insc./dia</span></div><div class="kpi"><b>${c.snapshots}</b><span>snapshots</span></div></div>
    <div style="margin-top:8px">${c.subs_series.length >= 2 ? lineChart(c.subs_series, "subs") : `<p class="small dim">${c.vel_subs.label || "velocidade ainda não confirmada"}</p>`}</div>
    <div class="actions"><a class="btn sm" href="#/canal/${c.channel.id}">Página do canal</a><button class="btn sm" data-mon="${c.channel.id}" data-on="1">Parar de monitorar</button></div>
  </div>`).join("")}</div>` : `<div class="card empty">Nenhum canal monitorado. Nos resultados de uma varredura, clique em <b>☆ Monitorar</b>.</div>`}`;
  document.querySelectorAll("#intv button").forEach(b => b.onclick = async () => { await api("/api/settings", { body: { intervalo: +b.dataset.v } }); toast("Intervalo salvo: " + b.dataset.v + " h"); viewRadar(); });
  document.getElementById("snapNow").onclick = async e => {
    e.target.disabled = true; e.target.innerHTML = `<span class="spinner"></span> Tirando…`;
    const r = await api("/api/snapshot/run", { body: {} }).catch(x => ({ ok: false, msg: x.message }));
    toast(r.ok ? `Snapshot de ${r.videos} vídeos e ${r.canais} canais (cota ${r.cota})` : "Não foi possível: " + r.msg);
    refreshStatus(); viewRadar();
  };
  document.querySelectorAll("[data-mon]").forEach(b => b.onclick = async () => { await api(`/api/channel/${b.dataset.mon}/monitor`, { body: { on: false } }); viewRadar(); });
}

/* ---------------- histórico ---------------- */
function historyTable(rows) {
  return `<div class="card tablewrap"><table><thead><tr><th>#</th><th>Data</th><th>Modo</th><th>Filtros</th><th>Aprovados</th><th>Candidatos</th><th>Cota</th><th></th></tr></thead><tbody>
  ${rows.map(r => { const f = r.filters || {}; return `<tr><td>${r.id}</td><td>${dt(r.ts)}</td><td>${r.mode} · ${MODE[r.mode] || ""}</td>
    <td class="small muted">${f.format} · ${f.age_days} d · ≤${nc(f.max_subs)} insc. · ${f.country === "WORLD" ? "mundo exc. BR" : esc(country(f.country))}${f.niche ? " · “" + esc(f.niche) + "”" : ""}</td>
    <td><b>${r.n_approved}</b></td><td>${r.n_candidates}</td><td>${n(r.quota_used)}</td>
    <td>${r.status === "ok" ? `<a class="btn sm" href="#/busca/${r.id}">Abrir</a>` : `<span class="chip ${r.status === "erro" ? "descartada" : ""}">${esc(r.status)}</span>`}</td></tr>`; }).join("")}
  </tbody></table></div>`;
}
async function viewHistory() {
  const rows = await api("/api/searches");
  $app.innerHTML = `<h1>Histórico de pesquisas</h1><p class="sub">Abrir uma varredura antiga não gasta cota.</p>${rows.length ? historyTable(rows) : `<div class="card empty">Nenhuma varredura ainda.</div>`}`;
}

/* ---------------- configurar ---------------- */
async function viewConfig() {
  const s = S.status;
  $app.innerHTML = `<h1>Configurar</h1><p class="sub">Tudo roda no seu computador. Sem conta externa além da chave grátis do YouTube.</p>
  <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(300px,1fr))">
    <div class="card"><h3>Chave do YouTube</h3><p>${s.has_key ? `<span class="chip confirmada">✓ configurada no .env</span>` : `<span class="chip descartada">não configurada</span>`}</p>
      <p class="small muted">A chave fica só no arquivo <code>.env</code>, na pasta do Radar. Ela nunca aparece aqui.</p>
      <div class="row"><button class="btn" id="openEnv">📝 Abrir o .env</button>${s.has_key ? `<button class="btn" id="test">Testar chave (1 unidade)</button>` : ""}</div><div id="testOut" class="small" style="margin-top:8px"></div></div>
    <div class="card"><h3>Cota</h3><p class="small muted">Hoje (${s.dia_cota}, horário do Pacífico): <b style="color:#fff">${n(s.cota_hoje)}</b> de ${n(s.cota_limite)} unidades.</p>
      <p class="small muted">search.list = 100 · videos.list = 1 · channels.list = 1 · playlistItems.list = 1 (até 50 itens por chamada). Uma varredura normal ≈ 200–300 unidades. Para mudar o limite, edite <code>COTA_DIARIA</code> no .env.</p></div>
    <div class="card"><h3>Análise por IA</h3><p>${s.ia ? `<span class="chip confirmada">✓ Claude Code encontrado</span>` : `<span class="chip descartada">Claude Code não encontrado</span>`}</p><p class="small muted">Usa o comando <code>claude</code> já logado neste computador. Nenhuma chave extra.</p></div>
    <div class="card"><h3>Desligar</h3><p class="small muted">O Radar roda sem janela e não pesa no computador. Para ligar de novo, use o atalho da Área de Trabalho.</p><button class="btn" id="off">Desligar o Radar</button></div>
    <div class="card"><h3>Snapshots automáticos</h3><p class="small muted">Rodam a cada ${s.intervalo} h enquanto o Radar estiver aberto (mude em Meu Radar). Para rodar com o Radar fechado, dê dois cliques em <code>Agendar snapshots no Windows.bat</code>.</p></div>
  </div>`;
  document.getElementById("openEnv").onclick = async () => { const r = await api("/api/open-env", { body: {} }).catch(e => ({ ok: false })); toast(r.ok ? "Bloco de Notas aberto com o .env" : "Abra manualmente o arquivo .env na pasta do Radar"); };
  document.getElementById("off").onclick = async () => { try { await api("/api/desligar", { body: {} }); document.body.innerHTML = `<div style="padding:60px;text-align:center"><h1>Radar desligado</h1><p>Pode fechar esta página. Para ligar de novo, use o atalho <b>Radar Viral</b>.</p></div>`; } catch (e) { toast(e.message); } };
  const t = document.getElementById("test");
  if (t) t.onclick = async () => { const o = document.getElementById("testOut"); o.innerHTML = `<span class="spinner"></span>`; try { await api("/api/test-key", { body: {} }); o.innerHTML = `<span class="ok">✓ A chave funciona.</span>`; } catch (e) { o.innerHTML = `<span class="no">${esc(e.message)}</span>`; } refreshStatus(); };
}

router();
setInterval(refreshStatus, 60000);
