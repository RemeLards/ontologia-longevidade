# Ontologia de Referência para a Longevidade Humana

Rafael Fracalossi Freitas e Breno Uliana De Angelo. Modelo em OntoUML (Tonto), fundamentado
na UFO, exportado para gUFO/OWL.

## Requisitos

Feito no **Linux (Ubuntu 22.04)**; versões exatas na tabela seguinte.

| Ferramenta | Para quê | Como instalar |
|---|---|---|
| VS Code + extensão **Tonto** (NEMO/UFES) | editar e validar o modelo; **necessária também para o script de export** | `code --install-extension nemo-ufes.tonto-vscode` |
| Extensão **Tonto Visualizer** | diagrama OntoUML do modelo; **necessária para `scripts/diagrama.cjs`** (Figura 1 do artigo) | `code --install-extension nemo-ufes.tonto-visualizer` |
| Chrome ou Chromium (opcional) | PDF vetorial da figura (sem ele, só o SVG) | o do sistema, ou `CHROME=<executável>` |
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
bash baixar_dados.sh               # baixa as bases e ontologias (~1,2 GB); ver FONTES.md
node scripts/exportar_gufo.mjs     # valida e gera ontologia-tonto/generated/longevidadehumana.ttl

python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/instanciar.py   # gera instancias/ (~20 min na 1ª vez: VEP e PubMed)
.venv/bin/python scripts/consultar.py    # valida as instâncias e roda consultas/*.rq
node scripts/diagrama.cjs                # diagrama OntoUML (Tonto Visualizer) -> paper/figuras/modelo.{svg,pdf}
```

A 1ª instanciação consulta o Ensembl VEP (~2.900 rsIDs), o PubMed (~5.800 PMIDs) e o
Open Genes (hallmarks dos genes, 5 páginas); as respostas ficam em `dados/cache/` e as rodadas seguintes levam poucos minutos. Sem rede:
`--offline` (usa só o cache). `consultar.py qc2` roda só as consultas que começam com
`qc2`; os resultados vão para `consultas/resultados/*.tsv`.

O export também pode ser feito no VS Code: abra `ontologia-tonto/src/ontologia-nova.tonto` e
rode **Tonto: Export to gUFO...** (Ctrl+Shift+P). O script dá o mesmo resultado, porque usa o
servidor da própria extensão; por isso ela precisa estar instalada, mesmo sem abrir o VS Code.

## Onde está cada coisa

| Caminho | Conteúdo |
|---|---|
| `ontologia-tonto/src/ontologia-nova.tonto` | o modelo atual (nomes em inglês; rótulos `@label:en` e `@label:pt-br`) |
| `ontologia-tonto/generated/` | o OWL exportado (não editar; gerar de novo) |
| `scripts/instanciar.py` | instanciação (regras de `PROBLEMAS_JUNCAO.md` seção 3); `scripts/fontes_externas.py`: VEP e PubMed |
| `tabelas/` | tabelas manuais: HPA → CL, populações da LongevityMap, populações do GWAS sem ancestralidade, mecanismos do Open Genes → hallmarks de 2023 |
| `instancias/` | indivíduos gerados (completo e amostra), `relatorio.md` com os números, `log/` com descartes e normalização |
| `scripts/consultar.py`, `consultas/` | validação de cardinalidades e uma consulta SPARQL por QC (com variações) |
| `paper/` | artigo em LaTeX (CEUR-WS, inglês) |
| `ontologia-tonto/src/views/ontologia-nova.tontoview` | arrumação do diagrama (Tonto Visualizer); usada pelo `scripts/diagrama.cjs` |
| `modulos/biologia`, `modulos/pesquisa` | os dois módulos avaliados separadamente |
| `AVALIACAO_MODELO.md` | estado do modelo, cobertura das QCs e o que falta |
| `ontologia-tonto/src/PROBLEMAS_JUNCAO.md` | problemas de modelagem e regras de implementação |
| `FONTES.md` | fontes de dados, downloads e referências |
| `Longevidade___Ontologia.pdf` | a proposta |

## Abrir no Protégé

1. *File → Open* → `ontologia-tonto/generated/longevidadehumana.ttl` (com internet: ele
   baixa o gUFO, que o arquivo importa).
2. A aba **Active ontology** só mostra o cabeçalho (título, autores, licença).
3. Classes: aba **Entities → Classes**, ou *Window → Tabs → Classes*. As nossas ficam
   abaixo das classes do gUFO (ex.: `Gene` em `owl:Thing → … → gufo:Object → … → GenomicElement`).
4. Grafo: *Window → Tabs → OntoGraf*; clicar numa classe para expandir.
5. Raciocínio: *Reasoner → HermiT → Start reasoner*.

Esse arquivo só tem o modelo. Para ver os dados, abra
`instancias/longevidadehumana-amostra.ttl` (294 mil triplas: tudo da LongevityMap, GWAS e
GenAge, e GAF/HPA só dos 125 genes da QC2). O `catalog-v001.xml` da pasta faz o Protégé
achar o modelo no disco; o gUFO ainda vem da internet. O arquivo completo
(`longevidadehumana-instancias.ttl`, 1,09 milhão de triplas) é grande para o Protégé e
para o HermiT: use-o com o `scripts/consultar.py`. No modelo, *Individuals* mostra também
os valores dos enums e as próprias classes como instâncias de `gufo:Kind`,
`gufo:Category` etc. (é assim que o gUFO marca o estereótipo).
