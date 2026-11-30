#!/usr/bin/env node
// Desenha o diagrama OntoUML do modelo com o Tonto Visualizer, sem abrir o VS Code,
// e grava SVG e PDF (vetorial) para o artigo.
//
// Faz o mesmo que "Tonto: Export Diagram as SVG" na extensão, com a arrumação salva em
// ontologia-tonto/src/views/ontologia-nova.tontoview (a que vocês arrumam à mão no
// painel do diagrama). Mudou a arrumação no VS Code? Rode este script de novo.
//
// REQUISITOS
//   1. Extensão Tonto Visualizer (o desenho é dela):
//        code --install-extension nemo-ufes.tonto-visualizer
//      ou TONTO_VIZ=<pasta da extensão> (a que tem out/extension.cjs). Testado com a 0.3.6.
//   2. Node.js >= 20.
//   3. Para o PDF: um Chrome/Chromium (CHROME=<executável>; procura o do Playwright,
//      chromium e google-chrome). Sem ele, só o SVG é gravado.
//
// Uso:  node scripts/diagrama.cjs [--legenda]
// Saída: paper/figuras/modelo.svg e paper/figuras/modelo.pdf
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
const modelo = path.join(raiz, "ontologia-tonto/src/ontologia-nova.tonto");
const vista = path.join(raiz, "ontologia-tonto/src/views/ontologia-nova.tontoview");
const saida = path.join(raiz, "paper/figuras");
const legenda = process.argv.includes("--legenda");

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
    "reconcile", "readViewFile", "lightTheme", "render2"];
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

  // Só o arquivo do modelo: a pasta src/ tem também o ontologia.tonto antigo.
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), "diagrama-"));
  fs.mkdirSync(path.join(ws, "src"));
  fs.copyFileSync(path.join(raiz, "ontologia-tonto/tonto.json"), path.join(ws, "tonto.json"));
  const copia = path.join(ws, "src", path.basename(modelo));
  fs.copyFileSync(modelo, copia);

  const session = new h.ViewSession({ workspace: [ws] });
  const uri = "file://" + copia;
  await session.update(uri, fs.readFileSync(copia, "utf8"));
  const erros = await session.parseErrors(uri);
  if (erros.length) { console.error("o modelo não compila:", erros[0]); process.exit(1); }
  const models = await session.models();

  const estado = h.readViewFile(JSON.parse(fs.readFileSync(vista, "utf8")));
  // Para o papel: sem moldura do pacote, fundo transparente; legenda das cores opcional.
  estado.display = { ...estado.display, showPackageGroups: false, transparentBackground: true, showLegend: legenda };
  const conteudo = estado.content;
  const completo = h.derive({ models, documentation: session.documentation(), options: { ...conteudo, derivedMaterialMode: "both" } });
  const view = h.filterView(h.filterDerivedMaterial(completo, conteudo.derivedMaterialMode), conteudo.hidden ?? []);
  const sizes = Object.fromEntries(view.nodes.map((n) => [n.id, h.sizeOf(n, estado.display)]));
  const semLugar = view.nodes.filter((n) => !estado.nodes[n.id]).map((n) => n.id);
  if (semLugar.length) console.warn(`aviso: sem posição salva na vista (posto ao lado): ${semLugar.join(", ")}`);
  const positions = h.placeNewNodes(view, sizes, h.reconcile(estado, view).placed);
  const { svg } = h.render2({ view, positions, routes: estado.edges, display: estado.display, direction: estado.layout.direction, theme: h.lightTheme });

  fs.mkdirSync(saida, { recursive: true });
  const arqSvg = path.join(saida, "modelo.svg");
  fs.writeFileSync(arqSvg, svg);
  console.log(`${path.relative(raiz, arqSvg)}: ${view.nodes.length} classes, ${view.edges.length} ligações`);

  const chrome = acharChrome();
  if (!chrome) { console.warn("sem Chrome/Chromium: o PDF não foi gerado (defina CHROME=...)"); return; }
  const largura = Number(/width="([\d.]+)"/.exec(svg)[1]), altura = Number(/height="([\d.]+)"/.exec(svg)[1]);
  const html = path.join(ws, "modelo.html");
  fs.writeFileSync(html, `<!doctype html><html><head><meta charset="utf-8"><style>@page{size:${largura}px ${altura}px;margin:0}` +
    `html,body{margin:0;padding:0}svg{display:block}</style></head><body>${svg}</body></html>`);
  const arqPdf = path.join(saida, "modelo.pdf");
  execFileSync(chrome, ["--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
    `--print-to-pdf=${arqPdf}`, "file://" + html], { stdio: "ignore" });
  console.log(`${path.relative(raiz, arqPdf)} (vetorial)`);
  fs.rmSync(ws, { recursive: true, force: true });
})().catch((e) => { console.error(e.message ?? e); process.exit(1); });
