# Ontologia de Referência para a Longevidade Humana

Rafael Fracalossi Freitas e Breno Uliana De Angelo. Modelo em OntoUML (Tonto), fundamentado
na UFO, exportado para gUFO/OWL.

## Requisitos

Feito no **Linux (Ubuntu 22.04)**; versões exatas na tabela seguinte.

| Ferramenta | Para quê | Como instalar |
|---|---|---|
| VS Code + extensão **Tonto** (NEMO/UFES) | editar e validar o modelo; **necessária também para o script de export** | `code --install-extension nemo-ufes.tonto-vscode` |
| Extensão **Tonto Visualizer** | diagrama OntoUML do modelo; **necessária para `scripts/diagrama.cjs`** (Figuras 1 a 5 do artigo; ou `TONTO_VIZ=<pasta da extensão>`) | `code --install-extension nemo-ufes.tonto-visualizer` |
| Chrome ou Chromium (opcional) | PDF vetorial da figura (sem ele, só o SVG) | o do sistema, ou `CHROME=<executável>` |
| Graphviz (opcional) | grafo de instâncias do artigo (`scripts/grafo_instancias.py`) | `sudo apt install graphviz` |
| Node.js ≥ 20 | `scripts/exportar_gufo.mjs` | https://nodejs.org |
| Python ≥ 3.10 | instanciação e consultas (`scripts/*.py`) | já vem no Linux; pacotes em `requirements.txt` |
| LaTeX + `texlive-fonts-extra` (opcional) | compilar o artigo (`paper/`) | `sudo apt install texlive-latex-extra texlive-fonts-extra` |
| Protégé 5.6 (opcional) | abrir o OWL e rodar o raciocinador | https://protege.stanford.edu |
| bash, curl, unzip | `baixar_dados.sh` | já vêm no Linux |

### Ambiente em que foi feito e testado

| | Versão |
|---|---|
| Sistema | Ubuntu 22.04.5 LTS (Linux 6.8) |
| VS Code | 1.124.2 |
| Tonto (extensão) | 0.9.4 |
| Tonto Visualizer | 0.3.6 |
| Node.js | 20.14.0 |
| Java (para o Protégé) | OpenJDK 11 |
| Protégé | 5.6.9 (com os plugins OntoGraf e OWLViz) |

Os scripts são para Linux (bash). No Windows, usar o WSL.

## Uso

```bash
bash baixar_dados.sh               # baixa as bases e ontologias (~1,3 GB); ver FONTES.md
node scripts/exportar_gufo.mjs     # valida e gera ontologia-tonto/generated/longevidadehumana.ttl

python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/instanciar.py   # gera instancias/ (~20 min na 1ª vez: VEP e PubMed)
.venv/bin/python scripts/consultar.py    # valida as instâncias e roda consultas/*.rq
node scripts/diagrama.cjs                # 5 diagramas OntoUML (Tonto Visualizer) -> paper/figuras/*.{svg,pdf}
.venv/bin/python scripts/grafo_instancias.py   # grafo de instâncias (Graphviz) -> paper/figuras/instancias.*

# apresentação (Beamer)
node slides/diagramas.cjs                # um diagrama por pacote -> slides/figuras/pkg-*.{svg,pdf}
.venv/bin/python slides/instancias.py    # grafos de instâncias por pacote -> slides/figuras/inst-*.{dot,pdf}
make -C slides                           # slides/apresentacao.pdf e slides/notas.pdf (notas do apresentador)
```

A 1ª instanciação consulta o Ensembl VEP (~2.900 rsIDs), o PubMed (~7.100 PMIDs e os DOIs
do Open Genes), o UniProt (isoformas e cadeias das ~1.000 proteínas anotadas) e o Open
Genes (hallmarks e doenças em 5 páginas; experimentos, mudanças com a idade e síndromes
progeroides gene a gene, ~465 genes, cerca de 1 h na 1ª vez); as respostas ficam em
`dados/cache/` e as rodadas seguintes levam poucos minutos. Sem rede:
`--offline` (usa só o cache). `--recorte longevitymap,genage,cellage` (ou `opengenes`) muda o
conjunto de genes para o qual entram as fontes grandes (padrão: LongevityMap e GenAge, o do
artigo), e `--saida <pasta>` grava noutra pasta em vez de `instancias/`. `consultar.py qc2` roda só as consultas que começam com
`qc2`; os resultados vão para `consultas/resultados/*.tsv`.

O export também pode ser feito no VS Code: abra `ontologia-tonto/src/longevidade-humana.tonto` (o arquivo da ontologia) e
rode **Tonto: Export to gUFO...** (Ctrl+Shift+P). O script dá o mesmo resultado, porque usa o
servidor da própria extensão; por isso ela precisa estar instalada, mesmo sem abrir o VS Code.

## Onde está cada coisa

| Caminho | Conteúdo |
|---|---|
| `ontologia-tonto/src/longevidade-humana.tonto` | arquivo da ontologia: cabeçalho (namespace, versão, autores), regras do modelo, caminhos das QCs e a lista de pacotes |
| `ontologia-tonto/src/pacotes/*.tonto` | o modelo (nomes em inglês; rótulos `@label:en` e `@label:pt-br`), um pacote por assunto: `biologia`, `genoma` (genes e variantes), `molecular`, `pesquisa`, `evidencias`, `hallmarks`, `anotacoes`, `organismos`, `doencas`. Todos no mesmo namespace: os IRIs do OWL não dependem do pacote. Os `use` entre eles não têm ciclos (tabela em `longevidade-humana.tonto`) |
| `ontologia-tonto/generated/` | o OWL exportado (não editar; gerar de novo) |
| `scripts/instanciar.py`, `scripts/etl/` | instanciação (regras de `PROBLEMAS_JUNCAO.md` seção 3). `instanciar.py` é só o ponto de entrada; o ETL está no pacote `etl/`: `config.py` (caminhos, recorte, limiares e catálogos), `fontes/` (um módulo por fonte), `entidades.py` (genes, variantes, estudos… emitidos uma vez no fim), `pipeline.py` (a ordem das etapas e por quê), `apis.py` (VEP, PubMed, Open Genes, UniProt e Ensembl BioMart, com cache) |
| `tabelas/` | tabelas manuais: correções de curadoria da LongevityMap (`correcoes_longevitymap.tsv`), HPA → CL, HPA tecido → UBERON, populações da LongevityMap, populações do GWAS sem ancestralidade, mecanismos do Open Genes → hallmarks de 2023, organismos (DrugAge, Open Genes, HCOP) → NCBI Taxonomy |
| `instancias/` | indivíduos gerados (completo e amostra), `relatorio.md` com os números, `log/` com descartes e normalização |
| `scripts/consultar.py`, `consultas/` | validação de cardinalidades e uma consulta SPARQL por QC (com variações) |
| `paper/` | artigo em LaTeX (CEUR-WS, inglês) |
| `ontologia-tonto/src/views/*.tontoview` | arrumação das vistas do diagrama no Tonto Visualizer; as cinco do artigo (núcleo, evidências, parte molecular, organismos, variantes) são usadas pelo `scripts/diagrama.cjs` |
| `slides/` | apresentação em Beamer (`apresentacao.tex`, `notas.tex`); `vistas/*.json` guarda a arrumação dos diagramas por pacote |
| `baixar_dados.sh`, `VERSOES.txt` | download das fontes e registro das versões baixadas (data, URL, tamanho, sha256) |
| `AVALIACAO_MODELO.md` | estado do modelo, cobertura das QCs e o que falta |
| `REVISAO_2026-12-03.md` | revisão crítica do modelo e do pipeline (biologia, cardinalidades, reprodutibilidade) e o que foi corrigido |
| `ontologia-tonto/src/PROBLEMAS_JUNCAO.md` | problemas de modelagem e regras de implementação |
| `FONTES.md` | fontes de dados, downloads, licenças e referências |
| `REFERENCIA_ONTOUML.md` | resumo das regras do OntoUML (o que especializa e liga com o quê) |
| `proposta.pdf` | a proposta |

## Abrir no Protégé

1. *File → Open* → `ontologia-tonto/generated/longevidadehumana.ttl` (com internet: ele
   baixa o gUFO, que o arquivo importa).
2. A aba **Active ontology** só mostra o cabeçalho (título, autores, licença).
3. Classes: aba **Entities → Classes**, ou *Window → Tabs → Classes*. As nossas ficam
   abaixo das classes do gUFO (ex.: `Gene` em `owl:Thing → … → gufo:Object → … → GenomicElement`).
4. Grafo: *Window → Tabs → OntoGraf*; clicar numa classe para expandir.
5. Raciocínio: *Reasoner → HermiT → Start reasoner*.

Esse arquivo só tem o modelo. Para ver os dados, abra
`instancias/longevidadehumana-amostra.ttl` (519 mil triplas: tudo da LongevityMap, GWAS,
GenAge, Open Genes, DrugAge e CellAge; GAF, HPA, Reactome, HCOP, transcritos e proteínas
só dos 125 genes da QC2). O `catalog-v001.xml` da pasta faz o Protégé
achar o modelo no disco; o gUFO ainda vem da internet. O arquivo completo
(`longevidadehumana-instancias.ttl`, 1,83 milhão de triplas) é grande para o Protégé e
para o HermiT: use-o com o `scripts/consultar.py`. No modelo, *Individuals* mostra também
os valores dos enums e as próprias classes como instâncias de `gufo:Kind`,
`gufo:Category` etc. (é assim que o gUFO marca o estereótipo).
