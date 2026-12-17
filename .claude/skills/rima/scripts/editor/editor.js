/* Editor do HTML de acabamento (decisoes-arquitetura 5.1, 5.2; design 6.1).
   O documento abre a esquerda, num iframe servido pelo programa local; nada nele e gravado pelo
   navegador: o editor guarda so as MUDANCAS (texto de um elemento, ajustes de um elemento, pelo
   data-rima-id) e as manda ao programa, que as aplica ao arquivo, confere a estrutura e grava. */
"use strict";

const S = { base: null, mapa: null, mud: {}, sujo: false, ocupado: false, sel: null };
const $ = (id) => document.getElementById(id);

function estado(txt, erro) {
  const e = $("estado");
  e.textContent = txt;
  e.classList.toggle("erro", !!erro);
}

function marcarSujo(v) {
  S.sujo = v;
  $("salvar").classList.toggle("sujo", v);
  if (v) estado("há ajustes não salvos");
}

function mudanca(id) {
  if (!S.mud[id]) S.mud[id] = { id };
  return S.mud[id];
}

function lista() {
  return Object.values(S.mud);
}

async function carregarEstado() {
  const r = await fetch("estado", { cache: "no-store" });
  if (!r.ok) throw new Error("o programa local não respondeu (" + r.status + ")");
  const e = await r.json();
  S.base = e.base;
  S.mapa = e;
  $("aviso").textContent = e.aviso;
  return e;
}

/* ---------------------------------------------------------------- documento */
const CSS_DOC = `
  [data-rima-editavel]{ cursor:text; }
  [data-rima-editavel]:hover{ outline:1px dashed #1567b3; outline-offset:1px; }
  [data-rima-menu]:hover{ outline:1px dashed #8a5a00; outline-offset:2px; cursor:pointer; }
  [data-rima-sel]{ outline:2px solid #b42318 !important; outline-offset:2px; }
  [data-rima-editavel]:focus{ outline:2px solid #1567b3; }
  /* so na tela do editor: o retangulo branco que cobre a faixa da abertura (feito para a pagina)
     cobriria o texto de cima; a coluna na largura da cartilha (140 mm) */
  section[class*="sec-"] > h2::before{ display:none !important; }
  body{ max-width:140mm; margin:0 auto !important; padding:8mm 0 30mm !important; }
  section.capa{ zoom:.6667; }
`;

function prepararDocumento() {
  const doc = $("doc").contentDocument;
  if (!doc || !S.mapa) return;
  const st = doc.createElement("style");
  st.textContent = CSS_DOC;
  doc.head.appendChild(st);
  const els = S.mapa.elementos;
  const testa = doc.createElement("div");
  testa.contentEditable = "plaintext-only";
  const modo = testa.contentEditable === "plaintext-only" ? "plaintext-only" : "true";
  for (const el of doc.querySelectorAll("[data-rima-id]")) {
    const info = els[el.getAttribute("data-rima-id")];
    if (!info) continue;
    if (info.editavel) {
      el.contentEditable = modo;
      el.setAttribute("data-rima-editavel", "");
      el.spellcheck = true;
    }
    if (info.menu) el.setAttribute("data-rima-menu", "");
  }
  doc.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && ev.target.closest && ev.target.closest("[data-rima-editavel]")) {
      ev.preventDefault();            // Enter nao cria paragrafo (5.1): estrutura e no Word
    }
    if (ev.key === "Escape") fecharMenu();
  });
  doc.addEventListener("beforeinput", (ev) => {
    if (["insertParagraph", "insertLineBreak", "insertFromDrop", "formatBold", "formatItalic",
         "formatUnderline"].includes(ev.inputType)) ev.preventDefault();
  });
  doc.addEventListener("paste", (ev) => {
    const alvo = ev.target.closest && ev.target.closest("[data-rima-editavel]");
    if (!alvo) return;
    ev.preventDefault();               // colar entra so como texto, numa linha
    const t = (ev.clipboardData.getData("text/plain") || "").replace(/\s*[\r\n]+\s*/g, " ");
    doc.execCommand("insertText", false, t);
  });
  doc.addEventListener("drop", (ev) => ev.preventDefault());
  doc.addEventListener("dragstart", (ev) => ev.preventDefault());
  doc.addEventListener("input", (ev) => {
    const el = ev.target.closest && ev.target.closest("[data-rima-editavel]");
    if (!el) return;
    mudanca(el.getAttribute("data-rima-id")).texto = el.innerHTML;
    marcarSujo(true);
  });
  doc.addEventListener("click", (ev) => {
    const a = ev.target.closest && ev.target.closest("a[href]");
    if (a && !a.getAttribute("href").startsWith("#")) ev.preventDefault();
    let el = ev.target.closest && ev.target.closest("[data-rima-id]");
    while (el && !(S.mapa.elementos[el.getAttribute("data-rima-id")] || {}).menu) {
      el = el.parentElement && el.parentElement.closest("[data-rima-id]");
    }
    if (el) abrirMenu(el, ev); else fecharMenu();
  });
}

/* ---------------------------------------------------------------- menu */
function valorAtual(info, nome) {
  return Object.prototype.hasOwnProperty.call(info.ajustes, nome) ? info.ajustes[nome] : null;
}

function abrirMenu(el, ev) {
  if (S.sel) S.sel.removeAttribute("data-rima-sel");
  S.sel = el;
  el.setAttribute("data-rima-sel", "");
  const id = el.getAttribute("data-rima-id");
  const info = S.mapa.elementos[id];
  const m = $("menu");
  m.innerHTML = "";
  const h = document.createElement("h2");
  h.textContent = "Ajustes: " + info.nome;
  const x = document.createElement("button");
  x.type = "button";
  x.textContent = "×";
  x.title = "Fechar (Esc)";
  x.onclick = fecharMenu;
  h.appendChild(x);
  m.appendChild(h);
  const tam = valorAtual(info, "tamanho") || (info.base || {}).tamanho;
  for (const nome of S.mapa.menus[info.menu]) {
    const fs = document.createElement("fieldset");
    const lg = document.createElement("legend");
    lg.textContent = S.mapa.nomes[nome];
    fs.appendChild(lg);
    if (nome === "posicao" && S.mapa.sozinha_sempre.includes(tam)) {
      const p = document.createElement("p");
      p.className = "nota";
      p.textContent = "Em largura toda ou página inteira, a imagem fica sempre sozinha.";
      fs.appendChild(p);
      m.appendChild(fs);
      continue;
    }
    const atual = valorAtual(info, nome);
    const base = (info.base || {})[nome];
    const opcoes = [[null, "automático" + (base ? " (" + S.mapa.opcoes[nome][base] + ")" : "")]]
      .concat(Object.entries(S.mapa.opcoes[nome]));
    for (const [val, rotulo] of opcoes) {
      const lb = document.createElement("label");
      const r = document.createElement("input");
      r.type = "radio";
      r.name = "aj-" + nome;
      r.checked = atual === val;
      r.onchange = () => ajustar(el, info, nome, val);
      lb.appendChild(r);
      lb.appendChild(document.createTextNode(" " + rotulo));
      fs.appendChild(lb);
    }
    m.appendChild(fs);
  }
  if (info.menu === "tabela") {
    const p = document.createElement("p");
    p.className = "nota";
    p.textContent = "A escolha vale; se a tabela não couber nela, a prévia e o PDF falham dizendo qual.";
    m.appendChild(p);
  }
  m.hidden = false;
  const fr = $("doc").getBoundingClientRect();
  const r = el.getBoundingClientRect();
  let left = fr.left + Math.min(r.right, fr.width) - m.offsetWidth;
  let top = fr.top + r.top - m.offsetHeight - 6;
  if (top < fr.top) top = fr.top + Math.min(r.bottom, fr.height - m.offsetHeight) + 6;
  left = Math.max(fr.left + 4, Math.min(left, window.innerWidth - m.offsetWidth - 4));
  top = Math.max(4, Math.min(top, window.innerHeight - m.offsetHeight - 4));
  m.style.left = left + "px";
  m.style.top = top + "px";
}

function fecharMenu() {
  $("menu").hidden = true;
  if (S.sel) S.sel.removeAttribute("data-rima-sel");
  S.sel = null;
}

function ajustar(el, info, nome, val) {
  const mu = mudanca(el.getAttribute("data-rima-id"));
  mu.ajustes = mu.ajustes || {};
  mu.ajustes[nome] = val;
  if (val === null) delete info.ajustes[nome]; else info.ajustes[nome] = val;
  if (val === null) el.removeAttribute("data-ajuste-" + nome); else el.setAttribute("data-ajuste-" + nome, val);
  if (nome === "tamanho" && S.mapa.sozinha_sempre.includes(val)) {
    delete info.ajustes.posicao;
    el.removeAttribute("data-ajuste-posicao");
    if (mu.ajustes.posicao !== undefined) delete mu.ajustes.posicao;
  }
  marcarSujo(true);
  abrirMenu(el);
}

/* ---------------------------------------------------------------- gravar e previa */
async function enviar(rota) {
  const r = await fetch(rota, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ base: S.base, mudancas: lista() }),
  });
  let corpo = {};
  try { corpo = await r.json(); } catch (e) { corpo = { ok: false, recusa: "resposta inválida do programa local" }; }
  if (!r.ok && !corpo.recusa) corpo.recusa = "o programa local recusou (" + r.status + ")";
  return corpo;
}

function ocupar(v) {
  S.ocupado = v;
  $("salvar").disabled = v;
  $("atualizar").disabled = v;
}

async function salvar() {
  if (S.ocupado) return;
  ocupar(true);
  estado("salvando…");
  try {
    const r = await enviar("salvar");
    if (r.ok) {
      S.mud = {};
      marcarSujo(false);
      await carregarEstado();
      estado("salvo às " + r.salvo_em);
    } else {
      estado("NÃO salvo — " + r.recusa, true);
    }
  } catch (e) {
    estado("NÃO salvo — " + e.message, true);
  } finally {
    ocupar(false);
  }
}

function mostrarResultado(r) {
  const box = $("resultado");
  box.innerHTML = "";
  const p = document.createElement("p");
  p.style.margin = "0";
  p.textContent = (r.ok ? "Prévia de " : "Prévia com FALHA — ") + (r.hora || "") +
    (r.paginas ? " · " + r.paginas + " páginas" : "") + (r.segundos ? " · " + r.segundos + " s" : "") +
    " · o motor deu " + (r.avisos_motor || 0) + " aviso(s)" + (S.sujo ? " · do estado da tela, ainda não salvo" : "");
  box.appendChild(p);
  const grupos = [["falha", "Falhas (o PDF final não sai assim)", r.falhas || []],
                  ["aviso", "Avisos (vêm dos ajustes; o PDF sai)", r.avisos || []],
                  ["aviso", "Avisos de ambiente (não bloqueiam)", r.avisos_ambiente || []]];
  for (const [cls, tit, itens] of grupos) {
    if (!itens.length) continue;
    const h = document.createElement("h3");
    h.className = cls;
    h.textContent = tit + ": " + itens.length;
    box.appendChild(h);
    const ul = document.createElement("ul");
    for (const t of itens) {
      const li = document.createElement("li");
      li.className = cls;
      li.textContent = t;
      ul.appendChild(li);
    }
    box.appendChild(ul);
  }
  box.hidden = false;
  if (r.pdf) {
    $("sem-previa").hidden = true;
    $("pdf").hidden = false;
    $("abrir-pdf").hidden = false;
    $("pdf").src = "previa.pdf?t=" + Date.now();
  }
}

async function atualizarPrevia() {
  if (S.ocupado) return;
  ocupar(true);
  const t0 = Date.now();
  const tique = setInterval(() => estado("gerando a prévia… " + Math.round((Date.now() - t0) / 1000) + " s"), 1000);
  try {
    const r = await enviar("previa");
    if (r.recusa) {
      estado("prévia recusada — " + r.recusa, true);
    } else {
      mostrarResultado(r);
      estado(S.sujo ? "há ajustes não salvos" : "salvo");
    }
  } catch (e) {
    estado("prévia falhou — " + e.message, true);
  } finally {
    clearInterval(tique);
    ocupar(false);
  }
}

/* ---------------------------------------------------------------- inicio */
window.addEventListener("beforeunload", (ev) => {
  if (S.sujo) { ev.preventDefault(); ev.returnValue = ""; }
});
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") fecharMenu(); });
document.addEventListener("click", (ev) => { if (!$("menu").contains(ev.target)) fecharMenu(); });
$("salvar").onclick = salvar;
$("atualizar").onclick = atualizarPrevia;
$("doc").addEventListener("load", prepararDocumento);

carregarEstado().then((e) => {
  estado("salvo");
  if (e.previa) mostrarResultado(e.previa);
  $("doc").src = "doc/RIMA-acabamento.html";
}).catch((e) => estado(e.message, true));
