/* RADAR VIRAL GLOBAL V3 - ESTÚDIO VIRAL IA
   Carregado ANTES do app.js; usa as utilidades globais dele (api, esc, toast, $app, md, dt, nc...) só na hora da chamada.
   Nenhuma credencial passa por aqui: a sua IA grava as etapas pelo estudio.py, no seu computador. */
"use strict";
const ST_STATUS = { pendente: "Pendente", em_andamento: "Em andamento", concluida: "Concluída", bloqueada: "Bloqueada" };
const ST_OWNER = { claude: "✦ Sua IA", voce: "☺ Você", local: "⚙ Local", externa: "☁ Externa" };
const ST_OWNER_DESC = {
  claude: "A sua IA escreve (pesquisa, conceito, roteiro, storyboard)",
  voce: "Você confere e publica",
  local: "Ferramentas locais: montagem e render com FFmpeg, sem custo",
  externa: "Ferramenta externa: Fish Audio (narração) conectada; imagens pelo Flow (Nano Banana) com envio por cena; outras, registre o consumo manualmente",
};
const PJ_STATUS = { ativo: "Ativo", pausado: "Pausado", concluido: "Concluído", arquivado: "Arquivado" };
const PJ_FMT = { short: "Short", longo: "Vídeo longo", ambos: "Short + longo" };
const TOOL_CAT = { imagem: "Imagem", audio: "Áudio", video: "Vídeo", ia_texto: "IA de texto", outra: "Outra", interna: "Interna", local: "Local" };
let LAST_PROJECT = null;
const usd = v => "US$ " + Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 4 });


/* Markdown com tabelas (o md() do app.js continua igual; aqui só tratamos blocos de tabela). */
function mdx(t) {
  const lines = String(t || "").split(/\n/), out = [];
  let buf = [], tab = [];
  const flushText = () => { if (buf.length) { out.push(md(buf.join("\n"))); buf = []; } };
  const cells = l => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(c => esc(c.trim()).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>"));
  const flushTab = () => {
    if (!tab.length) return;
    const rows = tab.filter(l => !/^\s*\|?\s*:?-{2,}/.test(l));
    const [h, ...b] = rows;
    out.push(`<div class="tablewrap"><table><thead><tr>${cells(h).map(c => `<th>${c}</th>`).join("")}</tr></thead><tbody>${b.map(r => `<tr>${cells(r).map(c => `<td class="small">${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
    tab = [];
  };
  for (const l of lines) {
    if (/^\s*\|.*\|\s*$/.test(l)) { flushText(); tab.push(l); } else { flushTab(); buf.push(l); }
  }
  flushTab(); flushText();
  return out.join("");
}

/* ---------- envio Radar → Estúdio (usado nos cards e na página do canal) ---------- */
async function sendToStudio(payload, btn) {
  if (btn) btn.disabled = true;
  try {
    let r = await api("/api/studio/project", { body: payload });
    if (r.existente) {
      if (!confirm(`Já existe o projeto #${r.id} com esta origem.\n\nOK = abrir o existente\nCancelar = criar um novo mesmo assim`))
        r = await api("/api/studio/project", { body: { ...payload, force: true } });
    }
    toast(r.existente ? `Abrindo projeto #${r.id}` : `Projeto #${r.id} criado no Estúdio Viral IA`);
    location.hash = "#/projeto/" + r.id;
  } catch (e) { toast(e.message); if (btn) btn.disabled = false; }
}
function bindStudioButtons(root) {
  root.querySelectorAll("[data-studio-video]").forEach(b => b.onclick = () =>
    sendToStudio({ origin: "radar", search_id: +b.dataset.studioSearch, video_id: b.dataset.studioVideo }, b));
  root.querySelectorAll("[data-studio-channel]").forEach(b => b.onclick = () =>
    sendToStudio({ origin: "canal", channel_id: b.dataset.studioChannel }, b));
}

/* ---------- lista de projetos ---------- */
function integChips(ig) {
  return Object.entries(ig).map(([k, v]) => `<span class="chip ${v.ok ? "confirmada" : "descartada"}" title="${esc(v.detalhe)}">${v.ok ? "✓" : "✗"} ${({ claude: "Claude Code", ffmpeg: "FFmpeg", fish: "Fish Audio", gemini: "Gemini" })[k] || k} · ${esc(v.papel)}</span>`).join("");
}
async function viewStudio() {
  const d = await api("/api/studio");
  const ps = d.projetos;
  const ativos = ps.filter(p => p.status !== "arquivado");
  $app.innerHTML = `
  <div class="hero">
    <div class="grow"><h1>Estúdio Viral IA <span class="chip warn">em teste</span></h1><p class="sub" style="margin:0">Transforme oportunidades do Radar em projetos de produção. Clique em <b>Modelar vídeo</b>: abre uma conversa na IA que você já usa e ela faz a sua versão.</p></div>
    <button class="btn red bigbtn" id="newPj">＋ NOVO PROJETO</button>
  </div>
  <div class="row" style="gap:6px;margin-bottom:6px">${integChips(d.integracoes)}</div>
  <div class="grid stats" style="margin-top:12px">
    ${stat("Projetos ativos", ativos.filter(p => p.status === "ativo").length, 1)}${stat("Total de projetos", ps.length)}
    ${stat("Etapas concluídas", ps.reduce((a, p) => a + p.concluidas, 0))}${stat("Gasto registrado", usd(d.gasto_total))}
  </div>
  <div id="newForm"></div>
  <h2>Projetos</h2>
  ${ps.length ? `<div class="grid results">${ps.map(projectCard).join("")}</div>` :
    `<div class="card empty">Nenhum projeto ainda. Em qualquer resultado do Radar, clique em <b>🎬 Enviar ao Estúdio</b> — ou crie um projeto manual.</div>`}`;
  $app.querySelectorAll("[data-modelar]").forEach(b => b.onclick = async e => {
    e.preventDefault(); b.disabled = true;
    let s = null;
    try { s = await api(`/api/studio/project/${b.dataset.modelar}/pedido`, { body: { interno: NO_ANTIGRAVITY } }); toast("Enviando o pedido para a sua IA"); } catch (x) { toast(x.message); }
    location.hash = "#/projeto/" + b.dataset.modelar;
    abrirInterno(s);
  });
  document.getElementById("newPj").onclick = () => {
    const f = document.getElementById("newForm");
    f.innerHTML = `<div class="card" style="margin-top:14px"><h3>Novo projeto manual</h3><div class="grid form">
      <label class="f">Título <input type="text" id="npT" placeholder="ex.: Curiosidades sobre o oceano profundo"></label>
      <label class="f">Formato <select id="npF">${Object.entries(PJ_FMT).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></label>
      <label class="f">Orçamento (US$, 0 = sem limite) <input type="number" id="npB" min="0" step="0.5" value="0"></label>
      <label class="f" style="grid-column:1/-1">Objetivo <input type="text" id="npO" placeholder="público, plataforma, meta"></label></div>
      <div class="row" style="margin-top:12px"><button class="btn red" id="npGo">Criar projeto</button></div></div>`;
    document.getElementById("npGo").onclick = e => sendToStudio({ origin: "manual", title: npT.value, format: npF.value, budget_total: +npB.value || 0, objective: npO.value }, e.target);
  };
}
function projectCard(p) {
  const pct = p.etapas ? Math.round(p.concluidas / p.etapas * 100) : 0;
  return `<a class="card pj ${p.status === "arquivado" ? "arch" : ""}" href="#/projeto/${p.id}">
    <div class="pjthumb">${p.thumb ? `<img loading="lazy" src="${esc(p.thumb)}" alt="">` : `<span>🎬</span>`}<span class="chip">#${p.id}</span></div>
    <div class="body">
      <div class="row" style="gap:6px"><span class="chip ${p.status === "ativo" ? "red" : ""}">${PJ_STATUS[p.status] || p.status}</span><span class="chip">${PJ_FMT[p.format] || p.format}</span></div>
      <div class="vt">${esc(p.title)}</div>
      <div class="small muted">${p.origin_kind === "manual" ? "Projeto manual" : "Origem: " + esc(p.origem_canal || "") + (p.origin_kind === "radar" ? " · " + esc((p.origem_titulo || "").slice(0, 60)) : " (canal)")}</div>
      <div class="bar" style="margin-top:10px"><i style="width:${pct}%"></i></div>
      <div class="small dim">${p.concluidas}/${p.etapas} etapas concluídas${p.andamento ? ` · ${p.andamento} em andamento` : ""} · gasto ${usd(p.gasto)}${p.budget_total ? " de " + usd(p.budget_total) : ""} · ${dt(p.updated)}</div>
      ${p.status === "arquivado" ? "" : `<button class="btn red sm" style="margin-top:10px" data-modelar="${p.id}">🎬 Modelar vídeo</button>`}
    </div></a>`;
}

/* ---------- página do projeto ---------- */
async function viewProject(id) {
  const d = await api("/api/studio/project/" + id), p = d.projeto, o = p.origin_data || {}, ig = d.integracoes;
  LAST_PROJECT = d;
  const v = o.video, ch = o.channel;
  const pct = Math.round(d.etapas.filter(s => s.status === "concluida").length / d.etapas.length * 100);
  const over = p.budget_total && d.gasto >= p.budget_total;
  $app.innerHTML = `
  <div class="row"><div class="grow"><a class="small dim" href="#/estudio">← Estúdio Viral IA</a>
    <h1 style="margin-top:6px">#${p.id} · ${esc(p.title)}</h1>
    <p class="sub">${PJ_FMT[p.format]} · ${PJ_STATUS[p.status]} · criado em ${dt(p.ts)} · ${pct}% concluído</p></div>
    <button class="btn" id="pjEdit">✎ Editar dados</button>
    <button class="btn" id="pjArch">${p.status === "arquivado" ? "↺ Reativar" : "🗄 Arquivar"}</button>
  </div>
  <div id="pjForm"></div>
  <div class="grid pjtop">
    <div class="card"><h3>Origem</h3>${originBox(p, v, ch)}</div>
    <div class="card"><h3>Modelar este vídeo</h3>
      <p class="small muted" style="margin-top:0">Abre uma conversa na sua IA com tudo pronto. Ela escreve a <b>sua versão</b>, faz o vídeo e avisa no chat se precisar de algo.</p>
      <div id="iaConn" class="small"></div>
      <label class="f small" style="margin-top:8px">Quer pedir algo a mais? (opcional) <input type="text" id="iaExtra" placeholder="ex.: fazer com 8 minutos e mais humor"></label>
      <div class="row" style="margin-top:10px"><button class="btn red bigbtn" id="iaGo">🎬 MODELAR VÍDEO</button></div>
      <div id="iaOut" class="small" style="margin-top:10px"></div>
    </div>
    <div class="card"><h3>Orçamento e consumo</h3>
      <div class="kpis" style="grid-template-columns:repeat(2,1fr)"><div class="kpi"><b class="${over ? "no" : ""}">${usd(d.gasto)}</b><span>gasto</span></div><div class="kpi"><b>${p.budget_total ? usd(p.budget_total) : "sem limite"}</b><span>orçamento</span></div></div>
      ${p.budget_total ? `<div class="bar"><i style="width:${Math.min(100, d.gasto / p.budget_total * 100)}%"></i></div>` : ""}
      ${over ? `<div class="note small">Orçamento atingido: novas execuções do Claude Code pedem confirmação.</div>` : ""}
      <div class="small dim" style="margin-top:6px">${d.por_ferramenta.length ? d.por_ferramenta.map(t => `${esc(t.name || "—")}: ${usd(t.cost)} (${t.n}×)`).join(" · ") : "Nenhum consumo registrado."}</div>
      <p class="small dim">Pasta de mídia: <code>${esc(d.pasta)}</code></p>
    </div>
  </div>
  <h2>Etapas de produção</h2>
  <div class="stages">${d.etapas.map(s => stageCard(s, d)).join("")}</div>
  <h2>Arquivos de mídia</h2>
  ${mediaBox(p, d)}
  <h2>Consumo por ferramenta</h2>
  ${usageBox(d)}
  <h2>Ferramentas cadastradas</h2>
  ${toolsBox(d.ferramentas)}
  <h2>Atividade</h2>
  <div class="card">${d.eventos.length ? d.eventos.map(e => `<div class="alert"><span class="chip ${["radar", "usuário"].includes(e.actor) ? "" : "red"}">${esc(e.actor)}</span><div class="grow small">${esc(e.message)}</div><span class="small dim">${dt(e.ts)}</span></div>`).join("") : `<div class="empty small">Sem atividade.</div>`}</div>`;
  bindProject(p, d);
  iaState(d.ia);
  watchProject(p);
  d.jobs.forEach(j => pollJob(j.id, j.stage, p.id));
}
function originBox(p, v, ch) {
  if (p.origin_kind === "manual") return `<p class="small muted">Projeto manual, sem origem no Radar.</p>`;
  const r = p.origin_ref || {};
  return `${v ? `<a class="thumb" href="https://www.youtube.com/watch?v=${esc(v.id)}" target="_blank" rel="noopener" style="display:block;margin-bottom:8px"><img loading="lazy" src="${esc(v.thumb)}" alt=""></a>
    <div class="vt" style="margin:0 0 6px">${esc(v.title)}</div>` : ""}
    ${ch ? `<div class="chan">${ch.avatar ? `<img src="${esc(ch.avatar)}" alt="">` : ""}<a href="#/canal/${esc(ch.id)}">${esc(ch.title)}</a><span class="small muted">· ${ch.subs != null ? nc(ch.subs) + " inscritos" : "inscritos ocultos"}</span></div>
    <div class="row" style="gap:6px;margin:6px 0">${countryChip(ch.country)}</div>` : ""}
    ${v ? `<div class="kpis"><div class="kpi"><b>${nc(v.views)}</b><span>views</span></div><div class="kpi"><b>${nc(v.views_per_day)}</b><span>views/dia</span></div><div class="kpi"><b>${p.origin_data.score != null ? Math.round(p.origin_data.score) : "—"}</b><span>nota Radar</span></div><div class="kpi"><b>${p.origin_data.vs_channel != null ? dec(p.origin_data.vs_channel, 1) + "x" : "—"}</b><span>vs. canal</span></div></div>` : ""}
    <p class="small dim" style="margin-bottom:0">Dados congelados no momento do envio${r.search_id ? ` · <a href="#/busca/${r.search_id}">varredura #${r.search_id}</a>` : ""}.</p>`;
}
function stageCard(s, d) {
  const running = d.jobs.some(j => j.stage === s.key);
  return `<details class="card stage st-${s.status}" ${s.status === "em_andamento" || running ? "open" : ""} data-stage="${s.key}">
    <summary><span class="sn">${s.ord}</span><b class="grow">${esc(s.name)}</b><span class="chip" title="${esc(ST_OWNER_DESC[s.owner])}">${ST_OWNER[s.owner] || s.owner}</span><span class="chip ${s.status === "concluida" ? "confirmada" : s.status === "em_andamento" ? "red" : s.status === "bloqueada" ? "descartada" : ""}">${ST_STATUS[s.status]}</span></summary>
    <div class="row" style="margin:10px 0">
      <label class="small muted">Status <select data-sstatus="${s.key}">${Object.entries(ST_STATUS).map(([k, v]) => `<option value="${k}" ${k === s.status ? "selected" : ""}>${v}</option>`).join("")}</select></label>
      ${s.claude_pode ? `<input type="text" class="grow" data-sinst="${s.key}" placeholder="Instrução extra (opcional)">
        <button class="btn red sm" data-sia="${s.key}">✦ ${s.content ? "Pedir outra versão à minha IA" : "Enviar só esta etapa"}</button>
        ${d.integracoes.claude.ok ? `<button class="btn sm" data-sclaude="${s.key}" ${running ? "disabled" : ""} title="Usa o Claude Code deste computador, sem sair do Radar">Fazer aqui com Claude Code</button>` : ""}` :
      `<span class="small dim grow">${esc(ST_OWNER_DESC[s.owner])}</span>`}
    </div>
    ${s.key === "imagens" ? `<div class="fishwrap" id="flowBox"><button class="btn red sm" id="flowOpen">🍌 Imagens das cenas (Flow / Nano Banana)</button> <span class="small dim">prompts do storyboard → Flow → imagem de volta na cena certa</span></div>` : ""}
    ${s.key === "montagem" ? `<div class="fishwrap" id="mtBox"><button class="btn red sm" id="mtOpen">🎬 Montar vídeo com FFmpeg</button> <span class="small dim">imagens + narração + trilha → MP4 (local, sem custo)</span></div>` : ""}
    ${s.key === "audio" ? `<div class="fishwrap" id="fishBox"><button class="btn red sm" id="fishOpen">🎙 Narração com Fish Audio</button> <span class="small dim">gera o MP3 da narração a partir do roteiro</span></div>` : ""}
    <div class="ai" data-sout="${s.key}">${running ? `<span class="spinner"></span> O Claude está trabalhando nesta etapa…` : ""}</div>
    ${s.content ? `<div class="ai stagebody">${mdx(s.content)}</div>` : ""}
    <details class="just"><summary>${s.content ? "Editar conteúdo" : "Escrever conteúdo manualmente"}${s.versoes ? ` · ${s.versoes} versões salvas` : ""}</summary>
      <textarea data-stext="${s.key}" rows="12">${esc(s.content || "")}</textarea>
      <div class="row" style="margin-top:8px"><button class="btn sm" data-ssave="${s.key}">Salvar conteúdo</button>${s.pasta ? `<span class="small dim">Arquivos desta etapa: <code>${esc(s.pasta)}</code></span>` : ""}</div>
      ${versionsList(d.saidas.filter(o => o.stage_key === s.key))}
    </details>
  </details>`;
}
function versionsList(list) {
  if (!list.length) return "";
  return `<div class="small dim" style="margin-top:8px">Versões: ${list.slice(0, 8).map(o => `<a href="#" data-ver="${o.id}">${dt(o.ts)} · ${esc(o.author)}${o.meta.custo_usd != null ? " · " + usd(o.meta.custo_usd) : ""}</a>`).join(" · ")}</div>`;
}
function usageBox(d) {
  const tools = d.ferramentas;
  return `<div class="card">
    <div class="grid form">
      <label class="f">Ferramenta <select id="uTool">${tools.map(t => `<option value="${t.id}" data-cpu="${t.cost_per_unit}" data-unit="${esc(t.unit)}">${esc(t.name)}${t.cost_per_unit ? " · " + usd(t.cost_per_unit) + "/" + esc(t.unit) : ""}</option>`).join("")}</select></label>
      <label class="f">Etapa <select id="uStage"><option value="">—</option>${d.etapas.map(s => `<option value="${s.key}">${s.ord}. ${esc(s.name)}</option>`).join("")}</select></label>
      <label class="f">Quantidade <input type="number" id="uUnits" min="0" step="1" value="1"></label>
      <label class="f">Custo US$ (vazio = quantidade × preço) <input type="number" id="uCost" min="0" step="0.01" placeholder="automático"></label>
      <label class="f" style="grid-column:1/-1">Descrição <input type="text" id="uDesc" placeholder="ex.: 8 imagens da cena 2"></label>
    </div>
    <div class="row" style="margin-top:10px"><button class="btn" id="uGo">＋ Registrar consumo manual</button><span class="small dim">Ferramentas externas ainda não estão conectadas: o consumo delas é registrado por você.</span></div>
    ${d.consumo.length ? `<div class="tablewrap" style="margin-top:12px"><table><thead><tr><th>Data</th><th>Ferramenta</th><th>Etapa</th><th>Qtd.</th><th>Custo</th><th>Origem</th><th>Descrição</th></tr></thead><tbody>
      ${d.consumo.map(u => `<tr><td>${dt(u.ts)}</td><td>${esc(u.tool_name || "—")}</td><td>${esc(u.stage_key || "—")}</td><td>${dec(u.units, 2)}</td><td><b>${usd(u.cost)}</b></td><td><span class="chip ${u.source === "automatico" ? "confirmada" : ""}">${u.source === "automatico" ? "medido" : "manual"}</span></td><td class="small">${esc(u.description || "")}</td></tr>`).join("")}
    </tbody></table></div>` : ""}
  </div>`;
}
function toolsBox(tools) {
  return `<div class="card">
    <div class="tablewrap"><table><thead><tr><th>Ferramenta</th><th>Categoria</th><th>Fornecedor</th><th>Preço</th><th>Integração</th><th>Observação</th></tr></thead><tbody>
    ${tools.map(t => `<tr><td><b>${esc(t.name)}</b></td><td>${TOOL_CAT[t.category] || esc(t.category)}</td><td>${esc(t.provider || "—")}</td><td>${t.cost_per_unit ? usd(t.cost_per_unit) + " / " + esc(t.unit) : "—"}</td>
      <td>${t.builtin ? `<span class="chip confirmada">${t.slug === "ffmpeg" ? "detectada" : "operacional"}</span>` : `<span class="chip warn">não conectada</span>`}</td><td class="small muted">${esc(t.notes || "")}</td></tr>`).join("")}
    </tbody></table></div>
    <h3 style="margin-top:14px">Cadastrar ferramenta externa</h3>
    <div class="grid form">
      <label class="f">Nome <input type="text" id="tName" placeholder="ex.: gerador de imagens X"></label>
      <label class="f">Categoria <select id="tCat">${["imagem", "audio", "video", "ia_texto", "outra"].map(k => `<option value="${k}">${TOOL_CAT[k]}</option>`).join("")}</select></label>
      <label class="f">Fornecedor <input type="text" id="tProv"></label>
      <label class="f">Unidade de cobrança <input type="text" id="tUnit" placeholder="imagem, minuto, crédito" value="unidade"></label>
      <label class="f">Preço por unidade (US$) <input type="number" id="tCpu" min="0" step="0.001" value="0"></label>
      <label class="f">Observação <input type="text" id="tNotes"></label>
    </div>
    <div class="row" style="margin-top:10px"><button class="btn" id="tGo">＋ Cadastrar</button><span class="small dim">Não informe chaves de API aqui. A conexão real com ferramentas externas virá numa próxima entrega, com as chaves guardadas só no .env.</span></div>
  </div>`;
}
function bindProject(p, d) {
  const reload = () => viewProject(p.id).catch(e => toast(e.message));
  document.getElementById("pjArch").onclick = async () => { await api(`/api/studio/project/${p.id}/update`, { body: { status: p.status === "arquivado" ? "ativo" : "arquivado" } }); reload(); };
  document.getElementById("pjEdit").onclick = () => {
    document.getElementById("pjForm").innerHTML = `<div class="card" style="margin-bottom:14px"><div class="grid form">
      <label class="f">Título <input type="text" id="eT" value="${esc(p.title)}"></label>
      <label class="f">Formato <select id="eF">${Object.entries(PJ_FMT).map(([k, v]) => `<option value="${k}" ${k === p.format ? "selected" : ""}>${v}</option>`).join("")}</select></label>
      <label class="f">Status <select id="eS">${Object.entries(PJ_STATUS).map(([k, v]) => `<option value="${k}" ${k === p.status ? "selected" : ""}>${v}</option>`).join("")}</select></label>
      <label class="f">Orçamento (US$, 0 = sem limite) <input type="number" id="eB" min="0" step="0.5" value="${p.budget_total || 0}"></label>
      <label class="f" style="grid-column:1/-1">Objetivo <input type="text" id="eO" value="${esc(p.objective || "")}"></label>
      <label class="f" style="grid-column:1/-1">Observações para a IA <textarea id="eN" rows="3">${esc(p.notes || "")}</textarea></label></div>
      <div class="row" style="margin-top:10px"><button class="btn red" id="eGo">Salvar</button></div></div>`;
    document.getElementById("eGo").onclick = async () => { await api(`/api/studio/project/${p.id}/update`, { body: { title: eT.value, format: eF.value, status: eS.value, budget_total: +eB.value || 0, objective: eO.value, notes: eN.value } }); toast("Projeto salvo"); reload(); };
  };
  document.getElementById("iaGo").onclick = e => sendToAI(p, e.target, document.getElementById("iaExtra").value);
  $app.querySelectorAll("[data-sia]").forEach(b => b.onclick = () =>
    sendToAI(p, b, $app.querySelector(`[data-sinst="${b.dataset.sia}"]`).value, b.dataset.sia));
  $app.querySelectorAll("[data-sstatus]").forEach(el => el.onchange = async () => {
    try { await api(`/api/studio/project/${p.id}/stage/${el.dataset.sstatus}`, { body: { status: el.value } }); reload(); } catch (e) { toast(e.message); }
  });
  $app.querySelectorAll("[data-ssave]").forEach(b => b.onclick = async () => {
    const k = b.dataset.ssave, txt = $app.querySelector(`[data-stext="${k}"]`).value;
    await api(`/api/studio/project/${p.id}/stage/${k}`, { body: { content: txt } }); toast("Conteúdo salvo"); reload();
  });
  $app.querySelectorAll("[data-sclaude]").forEach(b => b.onclick = async () => {
    const k = b.dataset.sclaude, inst = $app.querySelector(`[data-sinst="${k}"]`).value;
    b.disabled = true;
    const run = async force => api(`/api/studio/project/${p.id}/stage/${k}/claude`, { body: { instrucao: inst, force } });
    try {
      let r;
      try { r = await run(false); }
      catch (e) { if (/Orçamento/.test(e.message) && confirm(e.message + "\n\nExecutar mesmo assim?")) r = await run(true); else throw e; }
      pollJob(r.job, k, p.id);
    } catch (e) { toast(e.message); b.disabled = false; }
  });
  $app.querySelectorAll("[data-ver]").forEach(a => a.onclick = e => {
    e.preventDefault(); const o = d.saidas.find(x => x.id === +a.dataset.ver); if (!o) return;
    const ov = document.createElement("div"); ov.className = "overlay";
    ov.innerHTML = `<div class="modal"><div class="mh"><b class="grow">Versão de ${dt(o.ts)} · ${esc(o.author)}</b><button class="btn sm" id="useV">Usar esta versão</button><button class="btn sm" id="x">✕</button></div><div class="ai" style="padding:16px;max-height:75vh;overflow:auto">${mdx(o.text)}</div></div>`;
    ov.onclick = ev => { if (ev.target === ov || ev.target.id === "x") ov.remove(); };
    ov.querySelector("#useV").onclick = async () => { await api(`/api/studio/project/${p.id}/stage/${o.stage_key}`, { body: { content: o.text } }); ov.remove(); toast("Versão restaurada"); reload(); };
    document.body.appendChild(ov);
  });
  const fo = document.getElementById("fishOpen");
  if (fo) fo.onclick = () => openFish(p, d);
  const flo = document.getElementById("flowOpen");
  if (flo) flo.onclick = () => openFlow(p, d);
  const mo = document.getElementById("mtOpen");
  if (mo) mo.onclick = () => openMontage(p, d);
  const uTool = document.getElementById("uTool");
  document.getElementById("uGo").onclick = async () => {
    try { const r = await api(`/api/studio/project/${p.id}/usage`, { body: { tool_id: +uTool.value, stage_key: uStage.value, units: +uUnits.value || 0, cost: uCost.value === "" ? null : +uCost.value, description: uDesc.value } }); toast("Consumo registrado: " + usd(r.cost)); reload(); }
    catch (e) { toast(e.message); }
  };
  document.getElementById("tGo").onclick = async () => {
    try { await api("/api/studio/tools", { body: { name: tName.value, category: tCat.value, provider: tProv.value, unit: tUnit.value, cost_per_unit: +tCpu.value || 0, notes: tNotes.value } }); toast("Ferramenta cadastrada"); reload(); }
    catch (e) { toast(e.message); }
  };
}
function pollJob(jid, key, pid) {
  const tick = async () => {
    const out = (key === "montagem" && document.querySelector('#mtBox [data-sout="montagem"]')) || $app.querySelector(`[data-sout="${key}"]`);
    let j; try { j = await api("/api/studio/job/" + jid); } catch { j = null; }
    if (!location.hash.startsWith("#/projeto/" + pid)) return;
    if (!j || j.status === "rodando") { if (out) out.innerHTML = `<span class="spinner"></span> ${esc(j ? j.msg : "Aguardando…")}`; return setTimeout(tick, 3000); }
    if (j.status === "ok") { toast(key === "audio" ? "Narração gerada: " + j.text + " · " + usd(j.cost) : key === "montagem" ? "Vídeo renderizado: " + j.text : "Claude entregou a etapa" + (j.cost != null ? " · " + usd(j.cost) : "")); viewProject(pid); }
    else if (out) { out.innerHTML = errBox(j.error); const b = key === "audio" ? document.getElementById("fGo") : key === "montagem" ? document.getElementById("mtGo") : $app.querySelector(`[data-sclaude="${key}"]`); if (b) b.disabled = false; }
  };
  tick();
}

/* ---------- arquivos de mídia ---------- */
function mediaBox(p, d) {
  const fs = d.midias || [];
  if (!fs.length) return `<div class="card empty small">Nenhum arquivo de mídia ainda. A narração gerada aparece aqui. Pasta: <code>${esc(d.pasta)}</code></div>`;
  const url = f => `/api/studio/project/${p.id}/file/${encodeURIComponent(f.pasta)}/${encodeURIComponent(f.nome)}`;
  return `<div class="card">${fs.map(f => `<div class="alert"><span class="chip">${esc(f.pasta)}</span><div class="grow"><b class="small">${esc(f.nome)}</b> <span class="small dim">${dec(f.bytes / 1024, 0)} KB · ${dt(f.ts)}</span>
    ${/\.(mp3|wav|ogg|opus|m4a|aac|flac)$/i.test(f.nome) ? `<audio controls preload="none" src="${url(f)}" style="width:100%;margin-top:6px"></audio>` : ""}
    ${/\.mp4$/i.test(f.nome) ? `<video controls preload="metadata" src="${url(f)}" class="mtvideo ${/_short_/.test(f.nome) ? "vert" : ""}"></video>` : ""}
    ${/\.(jpe?g|png|webp|bmp)$/i.test(f.nome) ? `<img loading="lazy" src="${url(f)}" alt="" style="max-height:90px;border-radius:6px;margin-top:6px;display:block">` : ""}</div><a class="btn sm" href="${url(f)}" download="${esc(f.nome)}">⬇</a></div>`).join("")}</div>`;
}

/* ---------- narração com Fish Audio ---------- */
async function openFish(p, d) {
  const box = document.getElementById("fishBox");
  box.innerHTML = `<span class="spinner"></span> Consultando a Fish Audio…`;
  let f;
  try { f = await api("/api/studio/fish"); } catch (e) { box.innerHTML = errBox(e); return; }
  if (!f.ok) {
    box.innerHTML = `<div class="note small"><b>Falta a chave da Fish Audio.</b><br>1. Crie a chave em <a href="https://fish.audio/app/api-keys" target="_blank" rel="noopener">fish.audio → API Keys</a>.<br>2. Clique abaixo; o <code>.env</code> abre no Bloco de Notas. Cole a chave depois de <code>FISH_AUDIO_API_KEY=</code>, salve e feche.<br>3. Clique em <b>Já colei a chave</b>. Não precisa reiniciar. Não cole a chave em chats.</div>
      <div class="row" style="margin-top:8px"><button class="btn sm" id="fEnv">📝 Abrir o .env</button><button class="btn sm red" id="fRetry">↻ Já colei a chave</button></div>`;
    document.getElementById("fEnv").onclick = async () => { const r = await api("/api/open-env", { body: {} }).catch(() => ({ ok: false })); toast(r.ok ? "Bloco de Notas aberto com o .env" : "Abra manualmente o arquivo .env"); };
    document.getElementById("fRetry").onclick = () => openFish(p, d);
    return;
  }
  const saldo = f.saldo ? `Saldo de API: <b style="color:#fff">${esc(f.saldo.credito ?? "—")}</b>${f.saldo.tem_credito_gratis ? " · tem crédito grátis" : ""}` : (f.erro ? `<span class="no">${esc(f.erro)}</span>` : "");
  box.innerHTML = `<div class="card" style="background:var(--bg2)">
    <div class="row"><b class="grow">🎙 Narração · Fish Audio</b><span class="chip confirmada">✓ chave no .env</span><span class="small muted">${saldo}</span></div>
    <label class="f" style="margin-top:10px">Texto da narração <span class="small dim" id="fSrc"></span>
      <textarea id="fText" rows="8" placeholder="Cole o texto ou puxe as falas do roteiro"></textarea></label>
    <div class="row" style="margin-top:6px"><button class="btn sm" id="fPull">⇣ Puxar falas do roteiro</button></div>
    <div class="grid form" style="margin-top:10px">
      <label class="f">Modelo <select id="fModel">${f.modelos.map(m => `<option value="${m.id}" ${m.id === f.modelo_padrao ? "selected" : ""}>${esc(m.label)} · ${m.usd_por_milhao_bytes ? usd(m.usd_por_milhao_bytes) + "/milhão de bytes" : "grátis"}</option>`).join("")}</select></label>
      <label class="f">Velocidade <span class="small dim" id="fSpdV">1x</span><input type="range" id="fSpd" min="0.5" max="2" step="0.1" value="1"></label>
      <label class="f">Buscar voz <input type="text" id="fQ" placeholder="ex.: narrador, documentário"></label>
      <label class="f">Idioma da voz <select id="fLang"><option value="pt">Português</option><option value="en">Inglês</option><option value="es">Espanhol</option><option value="">Qualquer</option></select></label>
    </div>
    <div class="row" style="margin-top:8px"><label class="small muted row"><input type="checkbox" id="fMine"> Só minhas vozes</label><button class="btn sm" id="fSearch">🔎 Buscar vozes</button><span class="small muted grow">Voz escolhida: <b id="fVoice" style="color:#fff">padrão da Fish Audio</b></span></div>
    <div id="fVoices" class="voices"></div>
    <div class="row" style="margin-top:12px"><div class="grow small" id="fEst"></div><button class="btn red" id="fGo">🎙 Gerar narração</button></div>
  </div>`;
  const V = { id: null, nome: "" };
  const $ = id => document.getElementById(id);
  let tmr;
  const est = () => { clearTimeout(tmr); tmr = setTimeout(async () => {
    const t = $("fText").value; if (!t.trim()) { $("fEst").innerHTML = "Escreva ou puxe o texto para ver o custo."; return; }
    const e = await api("/api/studio/fish/estimate", { body: { texto: t, modelo: $("fModel").value } }).catch(x => ({ erro: x.message }));
    if (e.erro) { $("fEst").innerHTML = `<span class="no">${esc(e.erro)}</span>`; return; }
    const left = p.budget_total ? p.budget_total - d.gasto : null;
    $("fEst").innerHTML = `Estimativa: <b style="color:#fff">${usd(e.custo_usd)}</b> · ${n(e.caracteres)} caracteres (${n(e.bytes)} bytes) · ${e.partes} ${e.partes > 1 ? "requisições" : "requisição"}${left != null ? ` · orçamento restante ${usd(left)}` : ""}${left != null && e.custo_usd > left ? ` <span class="no">(passa do orçamento)</span>` : ""}`;
  }, 350); };
  $("fText").oninput = est; $("fModel").onchange = est;
  $("fSpd").oninput = () => { $("fSpdV").textContent = dec($("fSpd").value, 1) + "x"; };
  $("fPull").onclick = async () => {
    const r = await api(`/api/studio/project/${p.id}/narration-text`);
    if (!r.texto) { toast("O roteiro ainda está vazio. Envie o projeto para a sua IA primeiro."); return; }
    $("fText").value = r.texto; $("fSrc").textContent = "· " + r.origem; est();
  };
  $("fSearch").onclick = async () => {
    const out = $("fVoices"); out.innerHTML = `<span class="spinner"></span>`;
    try {
      const r = await api(`/api/studio/fish/voices?q=${encodeURIComponent($("fQ").value)}&lang=${encodeURIComponent($("fLang").value)}&mine=${$("fMine").checked ? 1 : 0}`);
      out.innerHTML = r.vozes.length ? r.vozes.map(v => `<div class="voice" data-vid="${esc(v.id)}" data-vn="${esc(v.titulo)}">
        <div class="grow"><b>${esc(v.titulo)}</b><div class="small dim">${esc((v.idiomas || []).join(", "))} · ${n(v.usos)} usos${v.autor ? " · " + esc(v.autor) : ""}</div>
        ${v.amostra ? `<audio controls preload="none" src="${esc(v.amostra)}" style="width:100%;height:30px;margin-top:4px"></audio>` : ""}</div><button class="btn sm">Usar</button></div>`).join("") : `<div class="small dim">Nenhuma voz encontrada.</div>`;
      out.querySelectorAll(".voice button").forEach(b => b.onclick = () => { const el = b.closest(".voice"); V.id = el.dataset.vid; V.nome = el.dataset.vn; $("fVoice").textContent = V.nome; out.querySelectorAll(".voice").forEach(x => x.classList.toggle("on", x === el)); });
    } catch (e) { out.innerHTML = errBox(e); }
  };
  $("fGo").onclick = async () => {
    const t = $("fText").value.trim(); if (!t) { toast("Escreva o texto da narração."); return; }
    const e = await api("/api/studio/fish/estimate", { body: { texto: t, modelo: $("fModel").value } });
    if (!confirm(`Gerar narração na Fish Audio?\n\nModelo: ${$("fModel").selectedOptions[0].text}\nVoz: ${V.nome || "padrão"}\nTexto: ${e.caracteres} caracteres (${e.bytes} bytes)\nCusto estimado: ${usd(e.custo_usd)}`)) return;
    $("fGo").disabled = true;
    const body = { texto: t, modelo: $("fModel").value, voz_id: V.id, voz_nome: V.nome, velocidade: +$("fSpd").value };
    try {
      let r;
      try { r = await api(`/api/studio/project/${p.id}/tts`, { body }); }
      catch (x) { if (/Orçamento/.test(x.message) && confirm(x.message + "\n\nGerar mesmo assim?")) r = await api(`/api/studio/project/${p.id}/tts`, { body: { ...body, force: true } }); else throw x; }
      pollJob(r.job, "audio", p.id);
    } catch (x) { toast(x.message); $("fGo").disabled = false; }
  };
  est();
}

/* ---------- envio de arquivos (imagens / áudio) ---------- */
async function uploadFiles(pid, folder, files, onDone) {
  let ok = 0;
  for (const f of files) {
    try {
      const r = await fetch(`/api/studio/project/${pid}/upload/${folder}?nome=${encodeURIComponent(f.name)}`, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: f });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.erro || "Erro " + r.status);
      ok++;
    } catch (e) { toast(`${f.name}: ${e.message}`); }
  }
  if (ok) toast(`${ok} arquivo(s) enviado(s) para ${folder}`);
  onDone && onDone();
}

/* ---------- montagem com FFmpeg ---------- */
function openMontage(p, d) {
  const box = document.getElementById("mtBox");
  const imgs = (d.midias || []).filter(f => f.pasta === "imagens");
  const auds = (d.midias || []).filter(f => f.pasta === "audio" && /\.(mp3|wav|m4a|aac|ogg|opus|flac)$/i.test(f.nome));
  const narr = auds.filter(f => /^narracao_/.test(f.nome)).sort((a, b) => b.ts - a.ts);
  const url = f => `/api/studio/project/${p.id}/file/${encodeURIComponent(f.pasta)}/${encodeURIComponent(f.nome)}`;
  const fmt0 = p.format === "longo" ? "longo" : "short";
  box.innerHTML = `<div class="card" style="background:var(--bg2)">
    <div class="row"><b class="grow">🎬 Montagem · FFmpeg (local, sem custo)</b>${d.integracoes.ffmpeg.ok ? `<span class="chip confirmada">✓ FFmpeg encontrado</span>` : `<span class="chip descartada">FFmpeg não encontrado</span>`}</div>
    <h3 style="margin-top:12px">1. Imagens <span class="small dim">(${imgs.length} na pasta · entram na ordem do nome: use 01_, 02_…)</span></h3>
    <div class="row"><label class="btn sm">⬆ Enviar imagens ou clipes<input type="file" id="mtUpImg" accept=".jpg,.jpeg,.png,.webp,.bmp,.mp4,.mov,.webm,.m4v" multiple hidden></label><span class="small dim">ou coloque os arquivos em <code>${esc(d.pasta)}\\imagens</code></span>
      ${imgs.length ? `<button class="btn sm" id="mtAll">Marcar todas</button><button class="btn sm" id="mtNone">Desmarcar</button>` : ""}</div>
    <div class="mtimgs">${imgs.map(f => `<label class="mtimg"><input type="checkbox" data-mtimg="${esc(f.nome)}" checked>${/\.(mp4|mov|webm|m4v)$/i.test(f.nome) ? `<video muted preload="metadata" src="${url(f)}"></video>` : `<img loading="lazy" src="${url(f)}" alt="">`}<span class="small">${esc(f.nome)}</span></label>`).join("") || `<div class="small dim">Nenhuma imagem ainda.</div>`}</div>
    <h3 style="margin-top:12px">2. Áudio</h3>
    <div class="row"><label class="btn sm">⬆ Enviar áudio (trilha, efeitos)<input type="file" id="mtUpAud" accept=".mp3,.wav,.m4a,.aac,.ogg,.opus,.flac" multiple hidden></label></div>
    <div class="grid form" style="margin-top:8px">
      <label class="f">Narração <select id="mtNar"><option value="">— sem narração —</option>${auds.map(f => `<option value="${esc(f.nome)}" ${narr[0] && narr[0].nome === f.nome ? "selected" : ""}>${esc(f.nome)}</option>`).join("")}</select></label>
      <label class="f">Trilha de fundo (opcional) <select id="mtMus"><option value="">— sem trilha —</option>${auds.map(f => `<option value="${esc(f.nome)}">${esc(f.nome)}</option>`).join("")}</select></label>
      <label class="f">Volume da trilha <span class="small dim" id="mtVolV">15%</span><input type="range" id="mtVol" min="0.02" max="0.6" step="0.01" value="0.15"></label>
      <label class="f">Segundos por imagem (só sem narração) <input type="number" id="mtSec" min="1" max="30" step="0.5" value="4"></label>
    </div>
    <h3 style="margin-top:12px">3. Cenas do storyboard <span class="small dim">(opcional: tempo por cena + legendas)</span></h3>
    <div class="row"><button class="btn sm" id="mtSb">📋 Ler storyboard</button><label class="small muted row"><input type="checkbox" id="mtSbOn" disabled> Montar pelo storyboard</label><span class="small dim grow" id="mtSbInfo">Sem storyboard carregado: o vídeo usa as imagens marcadas acima, com tempo igual.</span></div>
    <div id="mtScenes"></div>
    <h3 style="margin-top:12px">4. Vídeo</h3>
    <div class="row">
      <div class="seg" id="mtFmt"><button type="button" data-v="short" class="${fmt0 === "short" ? "on" : ""}">Vertical 9:16 (Short)</button><button type="button" data-v="longo" class="${fmt0 === "longo" ? "on" : ""}">Horizontal 16:9</button></div>
      <label class="small muted row"><input type="checkbox" id="mtMov" checked> Zoom suave nas imagens</label>
      <label class="small muted row"><input type="checkbox" id="mtFade" checked> Transição em fade</label>
      <label class="small muted row" title="Usa o Whisper no PC para marcar o tempo de cada palavra da narração (grátis)"><input type="checkbox" id="mtPal" checked> Legenda palavra por palavra (estilo do guia)</label>
    </div>
    <div class="row" style="margin-top:12px"><div class="grow small muted" id="mtInfo"></div><button class="btn red" id="mtGo" ${d.integracoes.ffmpeg.ok ? "" : "disabled"}>🎬 Renderizar vídeo</button></div>
    <div class="ai" data-sout="montagem" style="margin-top:8px"></div>
  </div>`;
  const $ = id => document.getElementById(id);
  const reload = () => viewProject(p.id).then(() => { const s = document.querySelector('[data-stage="montagem"]'); if (s) { s.open = true; openMontage(p, LAST_PROJECT); s.scrollIntoView(); } });
  let fmt = fmt0, SBP = null;
  const sbOn = () => $("mtSbOn").checked && SBP && SBP.cenas.length;
  const scenesNow = () => [...box.querySelectorAll("[data-sc]")].map(r => ({ imagem: r.querySelector("[data-sci]").value, dur: +r.querySelector("[data-scd]").value || 0, tela: r.querySelector("[data-sct]").value, fala: r.querySelector("[data-scf]").value, efeito: r.querySelector("[data-scx]") ? r.querySelector("[data-scx]").value : "" }));
  const sel = () => [...box.querySelectorAll("[data-mtimg]")].filter(c => c.checked).map(c => c.dataset.mtimg);
  const info = () => {
    if (sbOn()) { const sc = scenesNow(), tot = sc.reduce((a, c) => a + c.dur, 0); $("mtInfo").textContent = `${sc.length} cenas · storyboard ${dec(tot, 1)} s${$("mtNar").value && $("mtFit").checked ? " → ajustado à narração" : ""} · ${fmt === "short" ? "1080×1920" : "1920×1080"}${sc.some(c => !c.imagem) ? " · ⚠ cena sem imagem" : ""}`; return; }
    const n = sel().length; $("mtInfo").textContent = n ? `${n} imagem(ns) · ${fmt === "short" ? "1080×1920" : "1920×1080"} · ${$("mtNar").value ? "duração = narração" : n * (+$("mtSec").value || 4) + " s"}` : "Escolha pelo menos uma imagem."; };
  box.querySelectorAll("[data-mtimg]").forEach(c => c.onchange = info);
  $("mtNar").onchange = info; $("mtSec").oninput = info;
  $("mtVol").oninput = () => { $("mtVolV").textContent = Math.round($("mtVol").value * 100) + "%"; };
  box.querySelectorAll("#mtFmt button").forEach(b => b.onclick = () => { fmt = b.dataset.v; box.querySelectorAll("#mtFmt button").forEach(x => x.classList.toggle("on", x === b)); info(); });
  if ($("mtAll")) { $("mtAll").onclick = () => { box.querySelectorAll("[data-mtimg]").forEach(c => c.checked = true); info(); }; $("mtNone").onclick = () => { box.querySelectorAll("[data-mtimg]").forEach(c => c.checked = false); info(); }; }
  $("mtSb").onclick = async () => {
    const out = $("mtScenes"); out.innerHTML = `<span class="spinner"></span>`;
    try { SBP = await api(`/api/studio/project/${p.id}/storyboard-plan`); } catch (e) { out.innerHTML = errBox(e); return; }
    if (!SBP.cenas.length) { out.innerHTML = `<div class="note small">${esc(SBP.erro || "Nenhuma cena encontrada no storyboard.")}</div>`; $("mtSbOn").checked = false; $("mtSbOn").disabled = true; info(); return; }
    const opts = cur => `<option value="">— escolha —</option>` + SBP.imagens.map(nm => `<option value="${esc(nm)}" ${nm === cur ? "selected" : ""}>${esc(nm)}</option>`).join("");
    const iurl = nm => `/api/studio/project/${p.id}/file/imagens/${encodeURIComponent(nm)}`;
    out.innerHTML = `<div class="row small" style="margin:6px 0"><label class="row muted"><input type="checkbox" id="mtFit" checked> Ajustar os tempos à duração da narração${SBP.narracao ? ` (${esc(SBP.narracao.nome)}: ${dec(SBP.narracao.duracao, 1)} s)` : ""}</label>
      <label class="row muted"><input type="checkbox" id="mtLT" checked> Gravar texto na tela</label><label class="row muted"><input type="checkbox" id="mtLF" checked> Gravar legenda da fala</label></div>
      <div class="tablewrap"><table class="sbtab"><thead><tr><th>Cena</th><th>Imagem</th><th>Tempo (s)</th><th>Texto na tela</th><th>Fala (legenda)</th><th>Efeito sonoro</th></tr></thead><tbody>
      ${SBP.cenas.map(c => `<tr data-sc="${c.n}"><td><b>${c.n}</b><div class="small dim">${dec(c.inicio, 1)}–${dec(c.fim, 1)} s</div></td>
        <td><img class="sbth" ${c.imagem ? `src="${iurl(c.imagem)}"` : ""} alt=""><select data-sci>${opts(c.imagem)}</select><div class="small dim">${esc(c.imagem_por)}</div></td>
        <td><input type="number" data-scd min="0.5" max="120" step="0.1" value="${c.dur}" style="width:70px"></td>
        <td><input type="text" data-sct value="${esc(c.tela)}"></td>
        <td><textarea data-scf rows="2">${esc(c.fala)}</textarea>${c.prompt ? `<details class="small dim"><summary>prompt da imagem</summary>${esc(c.prompt)}</details>` : ""}</td>
        <td><select data-scx><option value="">—</option>${(SBP.efeitos || []).map(x => `<option value="${esc(x)}">${esc(x)}</option>`).join("")}</select></td></tr>`).join("")}
      </tbody></table></div>`;
    out.querySelectorAll("[data-sci]").forEach(el => el.onchange = () => { const im = el.parentElement.querySelector(".sbth"); if (el.value) im.src = iurl(el.value); else im.removeAttribute("src"); info(); });
    out.querySelectorAll("[data-scd],[data-sct],[data-scf]").forEach(el => el.oninput = info);
    $("mtFit").onchange = info;
    $("mtSbOn").disabled = false; $("mtSbOn").checked = true;
    $("mtSbInfo").textContent = `${SBP.cenas.length} cenas lidas · total ${dec(SBP.total, 1)} s · ${SBP.imagens.length} imagens na pasta`;
    info();
  };
  $("mtSbOn").onchange = info;
  $("mtUpImg").onchange = e => uploadFiles(p.id, "imagens", [...e.target.files], reload);
  $("mtUpAud").onchange = e => uploadFiles(p.id, "audio", [...e.target.files], reload);
  $("mtGo").onclick = async () => {
    let imagens = sel(), cenas = null;
    if (sbOn()) { cenas = scenesNow(); if (cenas.some(c => !c.imagem)) { toast("Escolha uma imagem para cada cena."); return; } imagens = cenas.map(c => c.imagem); }
    if (!imagens.length) { toast("Escolha pelo menos uma imagem."); return; }
    $("mtGo").disabled = true;
    try {
      const r = await api(`/api/studio/project/${p.id}/render`, { body: { imagens, cenas, ajustar_narracao: $("mtFit") ? $("mtFit").checked : true, legenda_tela: $("mtLT") ? $("mtLT").checked : true, legenda_fala: $("mtLF") ? $("mtLF").checked : true, legenda_palavras: $("mtPal").checked && !!$("mtNar").value, narracao: $("mtNar").value, trilha: $("mtMus").value, volume_trilha: +$("mtVol").value, segundos_por_imagem: +$("mtSec").value, formato: fmt, movimento: $("mtMov").checked, transicao: $("mtFade").checked } });
      pollJob(r.job, "montagem", p.id);
    } catch (e) { toast(e.message); $("mtGo").disabled = false; }
  };
  info();
}

/* ---------- imagens das cenas: Flow (Nano Banana) ---------- */
async function openFlow(p, d) {
  const box = document.getElementById("flowBox");
  box.innerHTML = `<span class="spinner"></span> Lendo o storyboard…`;
  let plan;
  let gm = { ok: false, modelos: [] };
  try { [plan, gm] = await Promise.all([api(`/api/studio/project/${p.id}/storyboard-plan`), api("/api/studio/gemini").catch(() => gm)]); } catch (e) { box.innerHTML = errBox(e); return; }
  if (!plan.cenas.length) { box.innerHTML = `<div class="note small">${esc(plan.erro || "Nenhuma cena no storyboard.")} Gere o storyboard com o Claude primeiro.</div>`; return; }
  const KEY = "flowExtra_" + p.id;
  let extra = ""; try { extra = localStorage.getItem(KEY) || ""; } catch { }
  const ptxt = plan.cenas.map(c => c.prompt || "").join(" ").toLowerCase(), cnt = re => (ptxt.match(re) || []).length;
  const vv = cnt(/9:16|vertical/g), hh = cnt(/16:9|horizontal/g);
  const ar = vv > hh || (vv === hh && p.format !== "longo") ? "9:16 (vertical)" : "16:9 (horizontal)";
  const iurl = nm => `/api/studio/project/${p.id}/file/imagens/${encodeURIComponent(nm)}`;
  const full = c => [(c.prompt || c.visual || "").trim(), extra.trim()].filter(Boolean).join(" ");
  const own = c => !!c.imagem && c.imagem.startsWith(`cena_${String(c.n).padStart(2, "0")}_`);
  const done = plan.cenas.filter(c => own(c)).length;
  box.innerHTML = `<div class="card" style="background:var(--bg2)">
    <div class="row"><b class="grow">🍌 Imagens das cenas · Nano Banana (Flow ou API)</b><span class="chip ${done === plan.cenas.length ? "confirmada" : ""}">${done}/${plan.cenas.length} cenas com imagem</span></div>
    <ol class="small muted" style="margin:8px 0 0;padding-left:18px">
      <li>Abra o <a href="https://labs.google/fx/tools/flow" target="_blank" rel="noopener">Flow</a>, escolha o Nano Banana e a proporção <b style="color:#fff">${ar}</b>.</li>
      <li>Em cada cena abaixo, clique em <b>Copiar prompt</b>, cole no Flow e gere.</li>
      <li>Baixe a imagem e clique em <b>⬆ Enviar</b> na mesma cena: ela entra no vídeo nessa cena automaticamente.</li>
    </ol>
    <label class="f" style="margin-top:10px">Complemento para todos os prompts (estilo, paleta, consistência) <input type="text" id="flExtra" value="${esc(extra)}" placeholder="ex.: cinematic, desaturated teal and amber palette, consistent style"></label>
    <div class="row" style="margin-top:8px"><button class="btn sm" id="flCopyAll">📋 Copiar todos os prompts</button><a class="btn sm" id="flKit" href="#">⬇ Baixar kit (.txt)</a>
      <label class="btn sm">⬆ Enviar várias na ordem das cenas<input type="file" id="flMulti" accept=".jpg,.jpeg,.png,.webp" multiple hidden></label></div>
    <div class="card" style="margin-top:12px;background:var(--card)">
      <div class="row"><b class="grow">⚡ Gerar direto pela API do Gemini (Nano Banana)</b>${gm.ok ? `<span class="chip confirmada">✓ chave no .env</span>` : `<span class="chip warn">sem chave</span>`}</div>
      ${gm.ok ? `<div class="grid form" style="margin-top:8px">
        <label class="f">Modelo <select id="gmModel">${gm.modelos.map(m => `<option value="${m.id}" ${m.id === gm.modelo_padrao ? "selected" : ""}>${esc(m.label)} · ${usd(m.precos["1K"])}/imagem 1K</option>`).join("")}</select></label>
        <label class="f">Resolução <select id="gmSize"></select></label>
        <label class="f">Proporção <select id="gmAr">${["9:16", "16:9", "1:1", "4:5"].map(a => `<option ${ar.startsWith(a) ? "selected" : ""}>${a}</option>`).join("")}</select></label></div>
        <div class="row" style="margin-top:8px"><span class="grow small" id="gmEst"></span><button class="btn sm" id="gmCheck">Testar chave (grátis)</button><button class="btn red" id="gmAll">⚡ Gerar as cenas sem imagem</button></div>
        <div class="ai small" id="gmOut" data-sout="imagens"></div>
        <p class="small dim" style="margin:6px 0 0">Cobrado por imagem pela Google, à parte da assinatura do Flow/Google One. O custo de cada imagem entra no consumo do projeto. Todas as imagens vêm com a marca d'água invisível SynthID.</p>` :
      `<div class="note small" style="margin-top:8px">Opcional e pago por imagem (Nano Banana 2.1 ≈ US$ 0,034 por imagem 1K). Não precisa de plano Google AI Plus/Pro.<br>1. Crie a chave em <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">Google AI Studio → API keys</a> e ative o faturamento do projeto (o nível gratuito não gera imagens).<br>2. Cole no <code>.env</code> depois de <code>GEMINI_API_KEY=</code>, salve e clique em <b>↻ Verificar de novo</b>. Não cole a chave em chats.</div>
      <div class="row" style="margin-top:8px"><button class="btn sm" id="gmEnv">📝 Abrir o .env</button><button class="btn sm" id="gmRetry">↻ Verificar de novo</button></div>`}
    </div>
    <div class="flgrid">${plan.cenas.map(c => `<div class="flcard" data-fl="${c.n}">
      <div class="flimg">${own(c) ? `<img src="${iurl(c.imagem)}" alt="">` : `<span class="small dim">sem imagem${c.imagem ? `<br>(no vídeo: ${esc(c.imagem)})` : ""}</span>`}</div>
      <div class="grow"><div class="row" style="gap:6px"><b>Cena ${c.n}</b><span class="small dim">${dec(c.dur, 1)} s</span>${c.tela ? `<span class="chip small">${esc(c.tela)}</span>` : ""}</div>
        <div class="small flp">${esc(full(c) || "(sem prompt no storyboard)")}</div>
        <div class="row" style="margin-top:6px"><button class="btn sm" data-flcopy="${c.n}">📋 Copiar prompt</button><label class="btn sm red">⬆ Enviar<input type="file" data-flup="${c.n}" accept=".jpg,.jpeg,.png,.webp,.mp4,.mov,.webm" hidden></label>${gm.ok ? `<button class="btn sm" data-gm="${c.n}">⚡ Gerar via API</button>` : ""}</div></div>
    </div>`).join("")}</div>
  </div>`;
  const $ = id => document.getElementById(id);
  const copy = async t => { try { await navigator.clipboard.writeText(t); toast("Prompt copiado"); } catch { prompt("Copie o prompt:", t); } };
  const reopen = () => viewProject(p.id).then(() => { const s = document.querySelector('[data-stage="imagens"]'); if (s) { s.open = true; openFlow(p, LAST_PROJECT); s.scrollIntoView(); } });
  const send = async (n, file) => {
    const r = await fetch(`/api/studio/project/${p.id}/upload/imagens?cena=${n}&nome=${encodeURIComponent(file.name)}`, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file });
    const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.erro || "Erro " + r.status); return j;
  };
  $("flExtra").oninput = () => { extra = $("flExtra").value; try { localStorage.setItem(KEY, extra); } catch { } box.querySelectorAll("[data-fl]").forEach(el => { const c = plan.cenas.find(x => x.n === +el.dataset.fl); el.querySelector(".flp").textContent = full(c) || "(sem prompt no storyboard)"; }); };
  $("flKit").onclick = e => { e.preventDefault(); location.href = `/api/studio/project/${p.id}/flow-kit?extra=${encodeURIComponent(extra)}`; };
  $("flCopyAll").onclick = () => copy(plan.cenas.map(c => `CENA ${String(c.n).padStart(2, "0")}: ${full(c)}`).join("\n\n"));
  box.querySelectorAll("[data-flcopy]").forEach(b => b.onclick = () => copy(full(plan.cenas.find(x => x.n === +b.dataset.flcopy))));
  box.querySelectorAll("[data-flup]").forEach(inp => inp.onchange = async () => {
    const f = inp.files[0]; if (!f) return;
    try { await send(+inp.dataset.flup, f); toast(`Imagem da cena ${inp.dataset.flup} enviada`); reopen(); } catch (e) { toast(e.message); }
  });
  if (!gm.ok) {
    $("gmEnv").onclick = async () => { const r = await api("/api/open-env", { body: {} }).catch(() => ({ ok: false })); toast(r.ok ? "Bloco de Notas aberto com o .env" : "Abra manualmente o arquivo .env"); };
    $("gmRetry").onclick = () => openFlow(p, LAST_PROJECT || d);
  } else {
    const M = Object.fromEntries(gm.modelos.map(m => [m.id, m]));
    const sizes = () => { const cur = $("gmSize").value; $("gmSize").innerHTML = Object.entries(M[$("gmModel").value].precos).map(([k, v]) => `<option value="${k}" ${k === (cur || "1K") ? "selected" : ""}>${k} · ${usd(v)}</option>`).join(""); };
    const unit = () => M[$("gmModel").value].precos[$("gmSize").value] ?? M[$("gmModel").value].precos["1K"];
    const missing = () => plan.cenas.filter(c => !own(c) && full(c));
    const est = () => { const n = missing().length; $("gmEst").innerHTML = n ? `${n} cena(s) sem imagem · estimativa <b style="color:#fff">${usd(n * unit())}</b>${p.budget_total ? ` · orçamento restante ${usd(p.budget_total - d.gasto)}` : ""}` : "Todas as cenas já têm imagem própria."; };
    $("gmModel").onchange = () => { sizes(); est(); }; $("gmSize").onchange = est; sizes(); est();
    $("gmCheck").onclick = async () => { $("gmOut").innerHTML = `<span class="spinner"></span>`; try { const r = await api("/api/studio/gemini?check=1"); $("gmOut").innerHTML = r.erro ? `<span class="no">${esc(r.erro)}</span>` : `<span class="ok">✓ Chave válida.</span> Modelos de imagem disponíveis: ${esc((r.verificacao.modelos_de_imagem || []).join(", ") || "nenhum listado")}`; } catch (e) { $("gmOut").innerHTML = errBox(e); } };
    const run = async cenas => {
      if (!cenas.length) { toast("Nenhuma cena para gerar."); return; }
      const total = cenas.length * unit();
      if (!confirm(`Gerar ${cenas.length} imagem(ns) pela API do Gemini?\n\nModelo: ${M[$("gmModel").value].label} · ${$("gmSize").value} · ${$("gmAr").value}\nCusto estimado: ${usd(total)} (cobrado pela Google)`)) return;
      const body = { cenas: cenas.map(c => ({ n: c.n, prompt: full(c) })), modelo: $("gmModel").value, resolucao: $("gmSize").value, proporcao: $("gmAr").value };
      box.querySelectorAll("#gmAll,[data-gm]").forEach(b => b.disabled = true);
      try {
        let r;
        try { r = await api(`/api/studio/project/${p.id}/images`, { body }); }
        catch (x) { if (/Orçamento/.test(x.message) && confirm(x.message + "\n\nGerar mesmo assim?")) r = await api(`/api/studio/project/${p.id}/images`, { body: { ...body, force: true } }); else throw x; }
        const tick = async () => {
          const j = await api("/api/studio/job/" + r.job).catch(() => null);
          if (!j || j.status === "rodando") { $("gmOut").innerHTML = `<span class="spinner"></span> ${esc(j ? j.msg : "Aguardando…")}`; return setTimeout(tick, 2500); }
          if (j.status === "ok") { toast(`Gemini: ${j.text} · ${usd(j.cost)}`); if (j.error) alert("Algumas cenas falharam:\n" + j.error); reopen(); }
          else { $("gmOut").innerHTML = errBox(j.error); box.querySelectorAll("#gmAll,[data-gm]").forEach(b => b.disabled = false); }
        };
        tick();
      } catch (x) { toast(x.message); box.querySelectorAll("#gmAll,[data-gm]").forEach(b => b.disabled = false); }
    };
    $("gmAll").onclick = () => run(missing());
    box.querySelectorAll("[data-gm]").forEach(b => b.onclick = () => run([plan.cenas.find(x => x.n === +b.dataset.gm)]));
  }
  $("flMulti").onchange = async e => {
    const files = [...e.target.files].sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    const target = plan.cenas.filter(c => !(own(c))).concat(plan.cenas.filter(c => own(c)));
    let ok = 0;
    for (let i = 0; i < files.length && i < target.length; i++) { try { await send(target[i].n, files[i]); ok++; } catch (x) { toast(`${files[i].name}: ${x.message}`); } }
    toast(`${ok} imagem(ns) distribuída(s) nas cenas${files.length > target.length ? ` (${files.length - target.length} sobraram)` : ""}`); reopen();
  };
}

/* ---------- Modelar vídeo: abre a conversa na IA da pessoa ---------- */
/* Dentro do navegador do Antigravity, o link precisa sair da própria página, logo depois do clique. */
const NO_ANTIGRAVITY = /\bAntigravity\//i.test(navigator.userAgent);
function abrirInterno(s) {
  if (NO_ANTIGRAVITY && s?.escolhida === "antigravity" && s.pedido?.link) location.href = s.pedido.link;
}
async function copiarPedido(btn, texto) {
  let ok = false;
  try { await navigator.clipboard.writeText(texto); ok = true; } catch {
    const t = document.createElement("textarea"); t.value = texto; document.body.append(t); t.select();
    ok = document.execCommand("copy"); t.remove();
  }
  if (ok) { btn.textContent = "✓ Copiado"; return; }
  const c = document.createElement("textarea"); c.value = texto; c.readOnly = true; c.rows = 4; c.style.width = "100%";   // sem permissão para copiar: mostra o texto já selecionado
  btn.replaceWith(c); c.focus(); c.select();
}
async function sendToAI(p, btn, instrucao, etapa) {
  btn.disabled = true;
  try {
    const s = await api(`/api/studio/project/${p.id}/pedido`, { body: { instrucao, etapa, ia: PICKED, interno: NO_ANTIGRAVITY } });
    iaState(s);
    abrirInterno(s);
    toast("Enviando o pedido para a sua IA");
    document.getElementById("iaOut").scrollIntoView({ block: "center", behavior: "smooth" });
    watchProject(p);
  } catch (e) { toast(e.message === "Failed to fetch" ? "O Radar está desligado. Abra pelo atalho da Área de Trabalho." : e.message); }
  setTimeout(() => btn.disabled = false, 5000);  // evita abrir duas conversas com clique duplo
}
/* Escolha da IA e situação do último pedido. Só redesenha quando muda. */
let PICKED = null;
function iaState(s) {
  const c = document.getElementById("iaConn"), out = document.getElementById("iaOut");
  if (!c || !out || !s) return;
  if (PICKED) s.escolhida = PICKED;
  const key = JSON.stringify(s);
  if (out.dataset.k === key) return;
  out.dataset.k = key;
  const ia = s.ias.find(i => i.id === s.escolhida), ped = s.pedido;
  c.innerHTML = `<label class="f small">${s.esperando ? "<b>✓ A sua IA está esperando: clique e ela começa sozinha.</b>" : "IA que recebe o pedido"} <select id="iaSel">${s.ias.map(i => `<option value="${i.id}" ${i.id === ia.id ? "selected" : ""}>${esc(i.nome)}${i.modo ? " ✓" : " (não encontrado)"}</option>`).join("")}</select></label>`;
  document.getElementById("iaGo").disabled = !ia.modo && !s.esperando;
  document.getElementById("iaSel").onchange = e => { PICKED = e.target.value; iaState({ ...s, escolhida: PICKED }); };
  out.innerHTML = !ped ? "" : ped.modo === "espera" ? `<div class="note"><b>${ped.status === "entregue" ? "✓ A sua IA recebeu o pedido" : "Entregando o pedido para a sua IA..."}</b> (${dt(ped.ts)}). Não precisa apertar nada: acompanhe pelo chat. O que ficar pronto aparece aqui sozinho.
      <div style="margin-top:8px"><b>Ela não começou?</b> <button class="btn sm" id="iaCopy">Copiar pedido</button> e cole no chat.</div></div>` :
    ped.modo === "chat" ? `<div class="note"><b>O pedido está pronto</b> (${dt(ped.ts)}). Copie, cole no chat da sua IA (Ctrl+V) e aperte Enter. O que ficar pronto aparece aqui sozinho.
      <div style="margin-top:8px"><button class="btn sm" id="iaCopy">Copiar pedido</button></div></div>` :
    ped.modo === "app" ? `<div class="note"><b>Pedido enviado ao ${esc(ped.ia)}</b> (${dt(ped.ts)}). Se o texto apareceu no chat, aperte <b>Enter</b> para ela começar. O que ficar pronto aparece aqui sozinho.
      <div style="margin-top:8px"><b>O chat ficou vazio?</b> Copie o pedido, cole no chat (Ctrl+V) e aperte Enter.</div>
      <div class="row" style="margin-top:8px"><button class="btn sm" id="iaCopy">Copiar pedido</button> <a href="${esc(ped.link)}">Tentar abrir de novo</a></div></div>` :
    `<div class="note"><b>✓ Janela do ${esc(ped.ia)} aberta</b> (${dt(ped.ts)}). Acompanhe e responda por lá. O que ficar pronto aparece aqui sozinho.</div>`;
  const cp = document.getElementById("iaCopy");
  if (cp) cp.onclick = () => copiarPedido(cp, ped.texto);
}
/* A IA grava as etapas por fora da página: confere de tempos em tempos e recarrega quando chega uma entrega. */
let WATCH = 0;
async function watchProject(p) {
  const me = ++WATCH, get = () => api(`/api/studio/project/${p.id}/versao`).then(r => { if (me === WATCH) iaState(r.ia); return r.entregas; }).catch(() => null);
  let base = null;
  const tick = async () => {
    if (me !== WATCH || location.hash !== "#/projeto/" + p.id) return;
    const n = await get();
    if (me !== WATCH || location.hash !== "#/projeto/" + p.id) return;
    const typing = ["TEXTAREA", "INPUT"].includes(document.activeElement?.tagName);
    const unsaved = [...$app.querySelectorAll("[data-stext]")].some(t => t.value !== t.defaultValue);
    if (base === null) base = n;
    else if (n !== null && n > base && !typing && !unsaved) { toast("A sua IA entregou uma etapa"); return viewProject(p.id); }
    setTimeout(tick, 4000);
  };
  tick();
}
