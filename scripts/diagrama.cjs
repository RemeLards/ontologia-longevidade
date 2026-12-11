#!/usr/bin/env node
// Desenha os diagramas OntoUML do modelo com o Tonto Visualizer, sem abrir o VS Code,
// e grava SVG e PDF (vetorial) para o artigo. Uma figura por vista (FIGURAS, abaixo):
// cada vista esconde parte das classes (content.hidden) para o desenho não poluir.
//
// Faz o mesmo que "Tonto: Export Diagram as SVG" na extensão, com a arrumação salva em
// ontologia-tonto/src/views/*.tontoview (a que vocês arrumam à mão no painel do
// diagrama). Mudou a arrumação no VS Code? Rode este script de novo.
// Classe sem posição salva: o script a arruma com o layout automático da extensão
// (autoLayout) e grava a posição na vista. --reorganizar refaz a vista inteira.
//
// REQUISITOS
//   1. Extensão Tonto Visualizer (o desenho é dela):
//        code --install-extension nemo-ufes.tonto-visualizer
//      ou TONTO_VIZ=<pasta da extensão> (a que tem out/extension.cjs). Testado com a 0.3.6.
//   2. Node.js >= 20.
//   3. Para o PDF: um Chrome/Chromium (CHROME=<executável>; procura o do Playwright,
//      chromium e google-chrome). Sem ele, só o SVG é gravado.
//
// Uso:  node scripts/diagrama.cjs [--legenda] [--reorganizar] [nome da figura...]
// Saída: paper/figuras/<figura>.svg e .pdf
//
// O script usa funções internas da extensão (não há API pública de desenho). Se uma
// versão nova mudar esses nomes, ele avisa qual falta.
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const Module = require("module");
const { execFileSync } = require("child_process");

const raiz = path.resolve(__dirname, "..");
const modelo = path.join(raiz, "ontologia-tonto/src/longevidade-humana.tonto");   // cabeçalho + lista de pacotes
const pacotes = path.join(raiz, "ontologia-tonto/src/pacotes");
const vistas = path.join(raiz, "ontologia-tonto/src/views");
const saida = path.join(raiz, "paper/figuras");
const legenda = process.argv.includes("--legenda");
const reorganizar = process.argv.includes("--reorganizar");
const pedidas = process.argv.slice(2).filter((a) => !a.startsWith("--"));

// figura (arquivo em paper/figuras) -> vista. As classes escondidas ficam na vista. Uma
// figura por pacote; genoma e evidencias têm duas. "pacotes" é o diagrama dos pacotes e
// das dependências (use) entre eles, com os nomes traduzidos (o arquivo aparece embaixo).
// semGensets e omitir: hierarquias e relações que outra figura já mostra.
const FIGURAS = {
  "pacotes": { vista: "artigo.pacotes.json", nomes: { pesquisa: "Research", genoma: "Genome", organismos: "Organisms",
    molecular: "Molecular", biologia: "Biology", evidencias: "Evidence", hallmarks: "Hallmarks",
    anotacoes: "Annotations", doencas: "Diseases" } },
  "pacote-pesquisa": { vista: "artigo.pesquisa.tontoview" },
  "pacote-genoma": { vista: "artigo.genoma.tontoview" },
  "pacote-genoma-variantes": { vista: "artigo.genoma-variantes.tontoview" },
  "pacote-organismos": { vista: "artigo.organismos.tontoview" },
  "pacote-molecular": { vista: "artigo.molecular.tontoview" },
  "pacote-biologia": { vista: "artigo.biologia.tontoview" },
  "pacote-evidencias": { vista: "artigo.evidencias.tontoview" },
  "pacote-evidencias-ligacoes": { vista: "artigo.evidencias-ligacoes.tontoview", 
    semGensets: ["AgeingEvidenceKinds", "StudyDesigns", "AssociationDesigns", "LifespanExperimentTypes"].map((g) => "evidencias::" + g),
    omitir: ["ofTaxon", "reports", "participatedIn"] },
  "pacote-hallmarks": { vista: "artigo.hallmarks.tontoview" },
  "pacote-anotacoes": { vista: "artigo.anotacoes.tontoview" },
  "pacote-doencas": { vista: "artigo.doencas.tontoview" },
};

function acharExtensao() {
  if (process.env.TONTO_VIZ) return process.env.TONTO_VIZ;
  const pastas = [".vscode/extensions", ".vscode-server/extensions"].map((p) => path.join(os.homedir(), p)).filter(fs.existsSync);
  const achadas = pastas.flatMap((p) => fs.readdirSync(p).filter((n) => n.startsWith("nemo-ufes.tonto-visualizer-")).map((n) => path.join(p, n)))
    .sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  return achadas.pop();
}

function carregar(pasta) {
  const arquivo = path.join(pasta, "out/extension.cjs");
  if (!fs.existsSync(arquivo)) throw new Error(`não achei ${arquivo}`);
  const nomes = ["ViewSession", "derive", "filterDerivedMaterial", "filterView", "sizeOf", "placeNewNodes",
    "reconcile", "readViewFile", "lightTheme", "render2", "autoLayout", "derivePackages"];
  const codigo = fs.readFileSync(arquivo, "utf8") +
    `\nmodule.exports.__diagrama = {${nomes.map((n) => `${n}: typeof ${n} === "undefined" ? undefined : ${n}`).join(", ")}};\n`;
  // A extensão importa "vscode", que só existe dentro do editor. Nada do que usamos
  // aqui chama o editor, então um objeto vazio basta.
  const vazio = new Proxy(function () {}, { get: () => vazio, apply: () => vazio, construct: () => vazio });
  const carregaOriginal = Module._load;
  Module._load = function (pedido, ...resto) { return pedido === "vscode" ? vazio : carregaOriginal.call(this, pedido, ...resto); };
  const m = new Module(arquivo, module);
  m.filename = arquivo;
  m.paths = Module._nodeModulePaths(path.dirname(arquivo));
  m._compile(codigo, arquivo);
  const h = m.exports.__diagrama;
  const faltam = nomes.filter((n) => !h[n]);
  if (faltam.length) throw new Error(`esta versão da extensão não tem: ${faltam.join(", ")}`);
  return h;
}

function acharChrome() {
  if (process.env.CHROME) return process.env.CHROME;
  const pw = path.join(os.homedir(), ".cache/ms-playwright");
  if (fs.existsSync(pw)) {
    for (const d of fs.readdirSync(pw).filter((n) => /^chromium-\d+$/.test(n)).sort().reverse()) {
      const exe = path.join(pw, d, "chrome-linux64/chrome");
      if (fs.existsSync(exe)) return exe;
    }
  }
  for (const n of ["chromium", "chromium-browser", "google-chrome"]) {
    try { return execFileSync("which", [n]).toString().trim(); } catch { /* procura o próximo */ }
  }
  return undefined;
}

(async () => {
  const ext = acharExtensao();
  if (!ext) { console.error("Tonto Visualizer não encontrado. Instale: code --install-extension nemo-ufes.tonto-visualizer"); process.exit(1); }
  console.log(`Tonto Visualizer: ${ext}`);
  const h = carregar(ext);

  // Cópia do arquivo da ontologia e dos pacotes que ele junta (pacotes/*.tonto).
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), "diagrama-"));
  fs.mkdirSync(path.join(ws, "src", "pacotes"), { recursive: true });
  fs.copyFileSync(path.join(raiz, "ontologia-tonto/tonto.json"), path.join(ws, "tonto.json"));
  const copia = path.join(ws, "src", path.basename(modelo));
  fs.copyFileSync(modelo, copia);
  const arquivos = [copia];
  for (const n of fs.readdirSync(pacotes).filter((n) => n.endsWith(".tonto"))) {
    const destino = path.join(ws, "src", "pacotes", n);
    fs.copyFileSync(path.join(pacotes, n), destino);
    arquivos.push(destino);
  }

  const session = new h.ViewSession({ workspace: [ws] });
  for (const arquivo of arquivos) await session.update("file://" + arquivo, fs.readFileSync(arquivo, "utf8"));
  for (const arquivo of arquivos) {
    const erros = await session.parseErrors("file://" + arquivo);
    if (erros.length) { console.error(`${path.basename(arquivo)} não compila:`, erros[0]); process.exit(1); }
  }
  const models = await session.models();

  const chrome = acharChrome();
  if (!chrome) console.warn("sem Chrome/Chromium: os PDFs não serão gerados (defina CHROME=...)");
  fs.mkdirSync(saida, { recursive: true });
  for (const [figura, cfg] of Object.entries(FIGURAS)) {
    if (pedidas.length && !pedidas.includes(figura)) continue;
    if (cfg.nomes) await desenharPacotes(h, session, copia, ws, chrome, figura, cfg);
    else await desenhar(h, session, models, ws, chrome, figura, cfg);
  }
  fs.rmSync(ws, { recursive: true, force: true });
})().catch((e) => { console.error(e.message ?? e); process.exit(1); });

async function desenharPacotes(h, session, copia, ws, chrome, figura, cfg) {
  const view = h.derivePackages(await session.outline("file://" + copia));
  for (const n of view.nodes) n.name = cfg.nomes[n.name] ?? n.name;
  const salvo = JSON.parse(fs.readFileSync(path.join(vistas, cfg.vista), "utf8"));
  const display = { ...salvo.display, transparentBackground: true };
  const positions = Object.fromEntries(view.nodes.map((n) => [n.id, { ...salvo.nodes[n.id], ...h.sizeOf(n, display) }]));
  const { svg } = h.render2({ view, positions, routes: {}, display, direction: "DOWN", theme: h.lightTheme });
  // sem «use» em cada seta: a legenda do artigo explica o que a seta quer dizer
  gravar(svg.replace(/<text\b[^>]*>(?:<tspan\b[^>]*>)?«use»(?:<\/tspan>)?<\/text>/g, ""), ws, chrome, figura, view);
}

async function desenhar(h, session, models, ws, chrome, figura, cfg) {
  const vista = path.join(vistas, cfg.vista);
  const bruto = JSON.parse(fs.readFileSync(vista, "utf8"));
  const estado = h.readViewFile(bruto);
  // Para o papel: sem moldura do pacote, fundo transparente; legenda das cores opcional.
  estado.display = { ...estado.display, showPackageGroups: false, transparentBackground: true, showLegend: legenda };
  const conteudo = estado.content;
  const completo = h.derive({ models, documentation: session.documentation(), options: { ...conteudo, derivedMaterialMode: "both" } });
  const view = h.filterView(h.filterDerivedMaterial(completo, conteudo.derivedMaterialMode), conteudo.hidden ?? []);
  const fora = (id) => (cfg.semGensets ?? []).some((g) => id === `set:${g}`);
  view.edges = view.edges.filter((e) => !(e.genset && fora(e.genset)) && !(cfg.omitir ?? []).includes(e.name));
  view.gensets = view.gensets.filter((g) => !fora(g.id));
  const sizes = Object.fromEntries(view.nodes.map((n) => [n.id, h.sizeOf(n, estado.display)]));
  if (reorganizar) { estado.nodes = {}; estado.edges = {}; }
  const semLugar = view.nodes.filter((n) => !estado.nodes[n.id]).map((n) => n.id);
  let positions, routes = estado.edges;
  if (semLugar.length) {
    // layout automático da extensão só para as classes sem posição; grava na vista
    console.log(`${figura}: layout automático de ${semLugar.length} classes`);
    const atuais = Object.fromEntries(Object.entries(estado.nodes).map(([id, p]) => [id, { ...p, ...(sizes[id] ?? {}) }]));
    const feito = await h.autoLayout(view, sizes, atuais, { ...estado.layout, routing: estado.display.routing, only: semLugar });
    positions = feito.positions;
    routes = { ...estado.edges, ...feito.routes };
    bruto.nodes = { ...(bruto.nodes ?? {}) };
    for (const id of semLugar) bruto.nodes[id] = { x: Math.round(positions[id].x), y: Math.round(positions[id].y) };
    if (reorganizar) {
      bruto.nodes = Object.fromEntries(view.nodes.map((n) => [n.id, { x: Math.round(positions[n.id].x), y: Math.round(positions[n.id].y) }]));
      bruto.edges = {};
    }
    fs.writeFileSync(vista, JSON.stringify(bruto, null, 2) + "\n");
  } else {
    positions = h.placeNewNodes(view, sizes, h.reconcile(estado, view).placed);
  }
  const { svg } = h.render2({ view, positions, routes, display: estado.display, direction: estado.layout.direction, theme: h.lightTheme });

  gravar(svg, ws, chrome, figura, view);
}

function gravar(svg, ws, chrome, figura, view) {
  const arqSvg = path.join(saida, `${figura}.svg`);
  fs.writeFileSync(arqSvg, svg);
  console.log(`${path.relative(raiz, arqSvg)}: ${view.nodes.length} classes, ${view.edges.length} ligações`);
  if (!chrome) return;
  const largura = Number(/width="([\d.]+)"/.exec(svg)[1]), altura = Number(/height="([\d.]+)"/.exec(svg)[1]);
  const html = path.join(ws, `${figura}.html`);
  fs.writeFileSync(html, `<!doctype html><html><head><meta charset="utf-8"><style>@page{size:${largura}px ${altura}px;margin:0}` +
    `html,body{margin:0;padding:0}svg{display:block}</style></head><body>${svg}</body></html>`);
  const arqPdf = path.join(saida, `${figura}.pdf`);
  execFileSync(chrome, ["--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
    `--print-to-pdf=${arqPdf}`, "file://" + html], { stdio: "ignore" });
  console.log(`${path.relative(raiz, arqPdf)} (vetorial)`);
}
