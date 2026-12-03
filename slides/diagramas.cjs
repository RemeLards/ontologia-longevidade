#!/usr/bin/env node
// Diagramas da apresentação, desenhados pelo Tonto Visualizer (o mesmo desenho de
// "Tonto: Export Diagram as SVG"), um recorte do modelo por figura.
// Baseado em scripts/diagrama.cjs (mesmos requisitos: extensão Tonto Visualizer,
// Node >= 20 e Chrome/Chromium para o PDF). Não mexe nas vistas de ontologia-tonto/.
//
// Uso:  node slides/diagramas.cjs [--reorganizar] [--ids] [figura...]
//   --ids          lista os identificadores das classes (pacote::Classe) e sai
//   --reorganizar  refaz o layout automático (senão usa o de slides/vistas/<figura>.json)
// Saída: slides/figuras/<figura>.svg e .pdf
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const Module = require("module");
const { execFileSync } = require("child_process");

const raiz = path.resolve(__dirname, "..");
const modelo = path.join(raiz, "ontologia-tonto/src/longevidade-humana.tonto");
const pacotes = path.join(raiz, "ontologia-tonto/src/pacotes");
const saida = path.join(__dirname, "figuras");
const vistas = path.join(__dirname, "vistas");
const args = process.argv.slice(2);
const reorganizar = args.includes("--reorganizar");
const soIds = args.includes("--ids");
const pedidas = args.filter((a) => !a.startsWith("--"));

// figura -> classes mostradas (pacote::Classe) e ajustes de exibição
const FIGURAS = {
  // pacotes da ontologia e as dependências (use) entre eles
  "pacotes": { pacotes: true, display: { fontSize: "large" } },
  // um diagrama por pacote, na ordem da apresentação (classes do pacote + as de fora que ele usa)
  "pkg-evidencias": { classes: ["evidencias::AgeingEvidence", "evidencias::EvidenceSubject",
    "evidencias::StudyEvidence", "evidencias::CuratorAssessment", "evidencias::LongevityAssociation",
    "evidencias::CandidateGeneAssociation", "evidencias::GenomeWideAssociation",
    "genoma::GenomicElement", "genoma::Gene", "genoma::Variant", "pesquisa::Dataset", "pesquisa::Study",
    "pesquisa::Cohort", "genoma::HumanGene"] },
  "pkg-genoma": { classes: ["genoma::GenomicElement", "genoma::Gene", "genoma::HumanGene", "genoma::Variant", "genoma::HumanVariant"] },
  "pkg-pesquisa": { classes: ["pesquisa::Organization", "pesquisa::InformationResource", "pesquisa::Dataset",
    "pesquisa::Ontology", "pesquisa::Publication", "pesquisa::Study", "pesquisa::Cohort", "pesquisa::Population",
    "pesquisa::Person"] },
  "pkg-biologia": { classes: ["biologia::BiologicalProcess", "biologia::ProcessOccurrence", "biologia::CellType",
    "biologia::Cell", "biologia::Tissue", "biologia::AnatomicalStructure", "biologia::Pathway"] },
  "pkg-anotacoes": { classes: ["anotacoes::FunctionalAnnotation", "anotacoes::GeneExpression",
    "anotacoes::TissueExpression", "anotacoes::PathwayParticipation",
    "biologia::BiologicalProcess", "biologia::CellType", "biologia::Tissue", "biologia::Pathway",
    "molecular::GeneProduct", "genoma::Gene", "pesquisa::Dataset"], display: { showAttributes: false } },
  "pkg-organismos": { classes: ["organismos::Taxon", "organismos::Organism", "organismos::ModelOrganismGene", "genoma::HumanGene",
    "organismos::OrthologyPrediction", "genoma::GenomicElement", "genoma::Gene", "pesquisa::Dataset"] },
  "pkg-hallmarks": { classes: ["hallmarks::AgeingHallmark", "evidencias::AgeingEvidence", "pesquisa::Publication",
    "biologia::ProcessOccurrence"] },
  "pkg-doencas": { classes: ["doencas::Disease", "doencas::DiseaseType", "genoma::Gene"] },
  // extensões
  "pkg-evidencias-completo": { classes: ["evidencias::AgeingEvidence", "evidencias::StudyEvidence",
    "evidencias::CuratorAssessment", "evidencias::LongevityAssociation", "evidencias::CandidateGeneAssociation",
    "evidencias::GenomeWideAssociation", "evidencias::LifespanExperiment", "evidencias::GeneIntervention",
    "evidencias::CompoundIntervention", "evidencias::SenescenceExperiment", "evidencias::AgeRelatedExpressionChange",
    "evidencias::ProgeroidSyndromeAssociation", "hallmarks::AgeingHallmark"], display: { showAttributes: false } },
  "pkg-molecular": { classes: ["genoma::Gene", "molecular::GeneProduct", "molecular::Transcript", "molecular::Protein",
    "molecular::ProteinIsoform", "molecular::ProteinChain", "molecular::PrimaryTranscript", "molecular::Transcription",
    "molecular::RNAProcessing", "molecular::Splicing", "molecular::Translation", "molecular::ProteinProcessing",
    "molecular::RNAMolecule", "molecular::ProteinMolecule", "molecular::TranslatedProtein", "molecular::CleavedProtein"],
    display: { showAttributes: false } },
  // material extra (backup): visões gerais, no lugar das figuras do artigo
  "bkp-nucleo": { classes: ["anotacoes::FunctionalAnnotation", "anotacoes::GeneExpression", "molecular::GeneProduct",
    "biologia::BiologicalProcess", "biologia::CellType", "biologia::Cell", "pesquisa::Study", "pesquisa::Dataset",
    "pesquisa::InformationResource", "pesquisa::Ontology", "pesquisa::Organization", "pesquisa::Cohort",
    "pesquisa::Population", "pesquisa::Person", "genoma::Gene", "genoma::HumanGene", "genoma::Variant",
    "genoma::GenomicElement", "evidencias::EvidenceSubject", "evidencias::AgeingEvidence", "evidencias::StudyEvidence",
    "evidencias::LongevityAssociation", "evidencias::CuratorAssessment"], display: { showAttributes: false } },
  "bkp-organismos": { classes: ["anotacoes::TissueExpression", "biologia::Tissue", "doencas::DiseaseType",
    "doencas::Disease", "genoma::Gene", "genoma::GenomicElement", "genoma::HumanGene", "organismos::Taxon",
    "organismos::Organism", "organismos::ModelOrganismGene", "organismos::OrthologyPrediction"],
    display: { showAttributes: false } },
  // subtipos de variante: tipo de alteração e consequência mais grave
  "pkg-variantes": { classes: ["genoma::Variant", "genoma::SNV", "genoma::Indel",
    "genoma::CodingVariant", "genoma::NonsenseVariant", "genoma::FrameshiftVariant", "genoma::MissenseVariant",
    "genoma::SynonymousVariant", "genoma::SpliceVariant", "genoma::NoncodingVariant"], display: { showAttributes: false } },
};

function acharExtensao() {
  if (process.env.TONTO_VIZ) return process.env.TONTO_VIZ;
  const pastas = [".vscode/extensions", ".vscode-server/extensions"].map((p) => path.join(os.homedir(), p)).filter(fs.existsSync);
  return pastas.flatMap((p) => fs.readdirSync(p).filter((n) => n.startsWith("nemo-ufes.tonto-visualizer-")).map((n) => path.join(p, n)))
    .sort((a, b) => a.localeCompare(b, undefined, { numeric: true })).pop();
}

function carregar(pasta) {
  const arquivo = path.join(pasta, "out/extension.cjs");
  const nomes = ["ViewSession", "derive", "filterDerivedMaterial", "filterView", "sizeOf", "readViewFile",
    "lightTheme", "render2", "autoLayout", "placeNewNodes", "reconcile", "derivePackages"];
  const codigo = fs.readFileSync(arquivo, "utf8") +
    `\nmodule.exports.__diagrama = {${nomes.map((n) => `${n}: typeof ${n} === "undefined" ? undefined : ${n}`).join(", ")}};\n`;
  const vazio = new Proxy(function () {}, { get: () => vazio, apply: () => vazio, construct: () => vazio });
  const original = Module._load;
  Module._load = function (pedido, ...resto) { return pedido === "vscode" ? vazio : original.call(this, pedido, ...resto); };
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
    try { return execFileSync("which", [n]).toString().trim(); } catch { /* próximo */ }
  }
  return undefined;
}

// exibição base: a mesma das vistas do projeto, para o papel
const DISPLAY = { taxonomyOnly: false, partonomyOnly: false, routing: "straight", fontFamily: "sans",
  fontSize: "medium", showAttributes: true, showCardinalities: true, showExactlyOne: false,
  showRelationNames: true, showRelationStereotypes: true, showEndDecorations: true, showRoleNames: false,
  showColors: true, transparentBackground: true, showLegend: false, showPackageGroups: false, qualifyNames: false };
const LAYOUT = { direction: "DOWN", associationDistance: 100, nodeSpacing: 50, rankSpacing: 80, groupByPackage: false };

(async () => {
  const ext = acharExtensao();
  if (!ext) { console.error("Tonto Visualizer não encontrado"); process.exit(1); }
  const h = carregar(ext);
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), "diagramas-"));
  fs.mkdirSync(path.join(ws, "src", "pacotes"), { recursive: true });
  fs.copyFileSync(path.join(raiz, "ontologia-tonto/tonto.json"), path.join(ws, "tonto.json"));
  const arquivos = [path.join(ws, "src", path.basename(modelo))];
  fs.copyFileSync(modelo, arquivos[0]);
  for (const n of fs.readdirSync(pacotes).filter((n) => n.endsWith(".tonto"))) {
    const destino = path.join(ws, "src", "pacotes", n);
    fs.copyFileSync(path.join(pacotes, n), destino);
    arquivos.push(destino);
  }
  const session = new h.ViewSession({ workspace: [ws] });
  for (const a of arquivos) await session.update("file://" + a, fs.readFileSync(a, "utf8"));
  for (const a of arquivos) {
    const erros = await session.parseErrors("file://" + a);
    if (erros.length) { console.error(`${path.basename(a)} não compila:`, erros[0]); process.exit(1); }
  }
  const models = await session.models();
  const opcoes = { scope: "workspace", showExternalReferences: true, showDatatypes: true, showGensets: true, derivedMaterialMode: "both" };
  const completo = h.filterDerivedMaterial(h.derive({ models, documentation: session.documentation(), options: opcoes }), "both");
  const ids = completo.nodes.map((n) => n.id);
  if (soIds) { console.log(ids.sort().join("\n")); return; }

  const chrome = acharChrome();
  fs.mkdirSync(saida, { recursive: true });
  fs.mkdirSync(vistas, { recursive: true });
  for (const [figura, cfg] of Object.entries(FIGURAS)) {
    if (pedidas.length && !pedidas.includes(figura)) continue;
    let view;
    if (cfg.pacotes) {
      view = h.derivePackages(await session.outline("file://" + arquivos[0]));
    } else {
      const manter = cfg.classes === "todas" ? new Set(ids) : new Set(cfg.classes);
      const faltam = [...manter].filter((i) => !ids.includes(i));
      if (faltam.length) { console.error(`${figura}: classes inexistentes: ${faltam.join(", ")}`); process.exit(1); }
      view = h.filterView(completo, ids.filter((i) => !manter.has(i)));
    }
    const display = { ...DISPLAY, ...(cfg.display ?? {}) };
    const layout = { ...LAYOUT, ...(cfg.layout ?? {}) };
    const sizes = Object.fromEntries(view.nodes.map((n) => [n.id, h.sizeOf(n, display)]));
    const arqVista = path.join(vistas, `${figura}.json`);
    let salvo = !reorganizar && fs.existsSync(arqVista) ? JSON.parse(fs.readFileSync(arqVista, "utf8")) : { nodes: {}, edges: {} };
    const semLugar = view.nodes.filter((n) => !salvo.nodes[n.id]).map((n) => n.id);
    let positions, routes = salvo.edges;
    if (semLugar.length) {
      const atuais = Object.fromEntries(Object.entries(salvo.nodes).filter(([id]) => sizes[id]).map(([id, p]) => [id, { ...p, ...sizes[id] }]));
      const feito = await h.autoLayout(view, sizes, atuais, { ...layout, routing: display.routing, only: semLugar });
      positions = feito.positions;
      routes = { ...salvo.edges, ...feito.routes };
      salvo = { nodes: Object.fromEntries(view.nodes.map((n) => [n.id, { x: Math.round(positions[n.id].x), y: Math.round(positions[n.id].y) }])), edges: {} };
      fs.writeFileSync(arqVista, JSON.stringify(salvo, null, 2) + "\n");
    } else {
      positions = Object.fromEntries(view.nodes.map((n) => [n.id, { ...salvo.nodes[n.id], ...sizes[n.id] }]));
    }
    const { svg } = h.render2({ view, positions, routes, display, direction: layout.direction, theme: h.lightTheme });
    const arqSvg = path.join(saida, `${figura}.svg`);
    fs.writeFileSync(arqSvg, svg);
    console.log(`${path.relative(raiz, arqSvg)}: ${view.nodes.length} classes, ${view.edges.length} ligações`);
    if (!chrome) continue;
    const largura = Number(/width="([\d.]+)"/.exec(svg)[1]), altura = Number(/height="([\d.]+)"/.exec(svg)[1]);
    const html = path.join(ws, `${figura}.html`);
    fs.writeFileSync(html, `<!doctype html><html><head><meta charset="utf-8"><style>@page{size:${largura}px ${altura}px;margin:0}` +
      `html,body{margin:0;padding:0}svg{display:block}</style></head><body>${svg}</body></html>`);
    execFileSync(chrome, ["--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
      `--print-to-pdf=${path.join(saida, `${figura}.pdf`)}`, "file://" + html], { stdio: "ignore" });
  }
  fs.rmSync(ws, { recursive: true, force: true });
})().catch((e) => { console.error(e.stack ?? e); process.exit(1); });
