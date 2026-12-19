// Exemplo de vídeo feito só com código. Use como ponto de partida, mas crie o visual do SEU projeto.
//
// Cada cena do storyboard é uma função: cenas[NÚMERO] = ({ ctx, t, p, dur, W, H, fala, tela }) => { ... }
//   ctx = canvas 2D   t = segundos desde o começo da cena   p = 0 a 1   dur = duração   W, H = tamanho do quadro
// A função é chamada uma vez por quadro e desenha TUDO de novo, só a partir de t (não guarde estado entre quadros).
// Ajudas prontas: entre(t, inicio, fim, de, ate, curva), suave, pulo, limitar, sorteio(semente),
//   texto(ctx, "oi", x, y, { tam, cor, largura, contorno }), imagem("nome.png")
// Para usar imagens da pasta "imagens" do projeto, escreva no topo: const imagens = ["cena_01_foto.png"];
// Deixe sem informação importante os 25% de baixo do quadro: ali entram as legendas.

const COR = { ceu1: "#2b3a67", ceu2: "#f29e6d", chao: "#1d2238", traco: "#14141c", pele: "#fff6e9", destaque: "#ffd23f" };

function fundo(ctx, W, H, t) {
  const g = ctx.createLinearGradient(0, 0, 0, H * .8);
  g.addColorStop(0, COR.ceu1); g.addColorStop(1, COR.ceu2);
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  const u = Math.min(W, H);
  ctx.fillStyle = COR.destaque; ctx.beginPath(); ctx.arc(W * .76, H * .36 - t * 6, u * .12, 0, 7); ctx.fill();
  const r = sorteio(3);                                   // mesma semente = mesmos prédios em todos os quadros
  for (let camada = 0; camada < 2; camada++) {            // camadas em velocidades diferentes dão profundidade
    for (let i = 0; i < 16; i++) {
      const lw = W * (.1 + r() * .07), lh = H * (.1 + r() * .18) * (camada ? .8 : 1.25), x = i * W * .13 - t * (camada ? 40 : 16) - W * .1;
      ctx.fillStyle = camada ? "#2a2f4d" : "#54507a"; ctx.fillRect(x, H * .72 - lh, lw, lh);
      ctx.fillStyle = "rgba(255,210,63,.35)";
      for (let j = 0; j < 3; j++) if (r() > .4) ctx.fillRect(x + lw * (.18 + j * .26), H * .72 - lh * (.35 + r() * .5), lw * .12, lw * .16);
    }
  }
  ctx.fillStyle = COR.chao; ctx.fillRect(0, H * .72, W, H * .28);
}

// Boneco de palito articulado. passo = ciclo da caminhada, braco = 0 (solto) a 1 (para cima), humor = -1 (triste) a 1 (feliz)
function boneco(ctx, x, y, s, { passo = 0, braco = 0, humor = 1, pisca = false } = {}) {
  ctx.save(); ctx.translate(x, y - Math.abs(Math.sin(passo)) * s * .05);
  ctx.lineCap = ctx.lineJoin = "round"; ctx.strokeStyle = COR.traco; ctx.lineWidth = s * .085;
  const linha = (...p) => { ctx.beginPath(); ctx.moveTo(p[0], p[1]); for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i], p[i + 1]); ctx.stroke(); };
  const k = Math.sin(passo) * s * .3 || s * .14;
  linha(0, -s * .9, k * .6, -s * .45, k, 0); linha(0, -s * .9, -k * .6, -s * .45, -k, 0);
  linha(0, -s * .9, 0, -s * 1.75);
  linha(0, -s * 1.6, s * .36, -s * (1.3 + braco * .3), s * .46, -s * (1.0 + braco * 1.1));
  linha(0, -s * 1.6, -s * .34, -s * 1.3, -s * .34 - k * .5, -s);
  ctx.fillStyle = COR.pele; ctx.beginPath(); ctx.arc(0, -s * 2.15, s * .45, 0, 7); ctx.fill(); ctx.stroke();
  ctx.fillStyle = COR.traco;
  for (const o of [-.15, .17]) { ctx.beginPath(); ctx.ellipse(s * o, -s * 2.22, s * .05, pisca ? s * .012 : s * .08, 0, 0, 7); ctx.fill(); }
  ctx.lineWidth = s * .05; ctx.beginPath(); ctx.moveTo(-s * .16, -s * 2.0); ctx.quadraticCurveTo(0, -s * (2.0 - humor * .16), s * .18, -s * 2.0); ctx.stroke();
  ctx.restore();
}

cenas[1] = ({ ctx, t, dur, W, H }) => {                    // entra andando, para no meio e o título salta
  fundo(ctx, W, H, t);
  const u = Math.min(W, H), chega = dur * .55;
  boneco(ctx, entre(t, 0, chega, -W * .2, W * .5), H * .72, u * .2, { passo: t < chega ? t * 9 : 0, pisca: t % 2.3 < .12 });
  const k = entre(t, chega, chega + .4, 0, 1, pulo);
  if (k > .01) { ctx.translate(W / 2, H * .17); ctx.scale(k, k); texto(ctx, "Cheguei!", 0, 0, { tam: u * .14, cor: COR.destaque, contorno: u * .012 }); }
};

cenas[2] = ({ ctx, t, dur, W, H }) => {                    // a câmera aproxima e ele acena
  const u = Math.min(W, H), z = entre(t, 0, dur, 1, 1.3);
  ctx.translate(W / 2, H * .55); ctx.scale(z, z); ctx.translate(-W / 2, -H * .55);
  fundo(ctx, W, H, 4 + t);
  boneco(ctx, W * .5, H * .72, u * .24, { braco: entre(t, .3, .8) * (.85 + Math.sin(t * 10) * .15), pisca: t % 1.9 < .1 });
};
