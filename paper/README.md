# Artigo (formato CEUR-WS, coluna simples, inglês)

- `longevidade.tex`: o texto. Números tirados de `instancias/relatorio.md` e de
  `consultas/resultados/` (rodada de 2026-12-02, com as extensões, a hierarquia de
  evidências, a parte molecular e as QC6 a QC14; QC1, QC5, QC7 e os totais do modelo
  conferidos de novo em 2026-12-03, depois da significância do GWAS e do fundo genético).
  Se os dados mudarem, conferir.
- As questões de competência foram renumeradas em 2026-12-10: oito no texto (CQ1 a CQ8)
  e seis no Apêndice A (CQ9 a CQ14). Da numeração antiga para a nova: 1 a 5 iguais;
  7 → 6; 13 → 7; 14 → 8; 6 e 12 → 9; 11 → 10; 10 → 11; 9 → 12; 8 → 13. A CQ14 é nova.
- `referencias.bib`: referências conferidas no PubMed e no Crossref.
- `figuras/pacotes.pdf` e `figuras/pacote-*.pdf` (e `.svg`): os diagramas do modelo,
  desenhados pelo Tonto Visualizer a partir do `.tonto`. A Figura 1 (`pacotes`) usa
  `ontologia-tonto/src/views/artigo.pacotes.json`; cada uma das outras usa a vista
  `artigo.<nome>.tontoview` da mesma pasta:
  - Figura 2 `pacote-pesquisa`, 3 `pacote-genoma`, 4 `pacote-genoma-variantes`,
    5 `pacote-organismos`, 6 `pacote-molecular`, 7 `pacote-biologia`;
  - Figura 8 `pacote-evidencias` (hierarquia), 9 `pacote-evidencias-ligacoes` (o que cada
    tipo de evidência liga), 10 `pacote-hallmarks`, 11 `pacote-doencas`, 12 `pacote-anotacoes`.

  Os nomes dos pacotes estão em inglês só no artigo; os arquivos Tonto continuam em
  português. Para mudar uma figura, arrume a vista no VS Code (**Tonto: Open Diagram**,
  arrastando as classes) e rode `node scripts/diagrama.cjs` (no Node 20, com
  `-r ./scripts/polyfill.cjs`; um nome, como `pacote-genoma`, desenha só essa figura).
  Não editar o PDF à mão.
- `figuras/instancias.pdf` (e `.svg`, `.dot`): a Figura 13, um grafo de instâncias em
  torno da APOE, gerado do arquivo de instâncias por
  `.venv/bin/python scripts/grafo_instancias.py` (precisa do Graphviz, `dot`). Os
  indivíduos e a arrumação em níveis estão no começo do script; as ligações saem do
  grafo, não são escritas à mão.
- `ceurart.cls`, `elsarticle-num-names.bst`, `cc-by.*`: template oficial
  (https://ceur-ws.org/Vol-XXX/CEURART.zip). Não editar.

Compilar:

```bash
cd paper
pdflatex longevidade && bibtex longevidade && pdflatex longevidade && pdflatex longevidade
```

O template precisa das fontes Libertinus e dos pacotes `fontawesome5` e `ccicons`.
No Ubuntu/Debian: `sudo apt install texlive-fonts-extra`. Ou use o Overleaf.

Os avisos "Overfull \hbox ... at line 81" vêm do `\maketitle` do próprio template (o
exemplo oficial tem os mesmos).

Pendências marcadas com `TODO(autores)` no `.tex`: evento (`\conference`), e-mails/ORCID,
agradecimentos e a declaração de uso de IA generativa (as revisões de 2026-12-01 e
2026-12-02 foram feitas com o Claude Code, e a declaração ainda cita só o Kiro).

Referências [lopezotin2023hallmarks] a [schoch2020taxonomy] (acrescentadas em
2026-12-01) conferidas no PubMed (efetch) e no DOI. A divisão dos hallmarks em
primários, antagonistas e integrativos foi conferida no texto de López-Otín et al.
2023; a lista de cada grupo vem da Figura 1 do artigo (o texto só enumera os
integrativos). A descrição do método do Open Genes (mecanismos atribuídos por termos
GO) vem de um resumo do artigo, não do texto integral.

Referências [uniprot2025], [dyer2025ensembl] e [nadendla2022eco] (acrescentadas em
2026-12-02) conferidas no PubMed (esummary: título, revista, volume, páginas, DOI). A
divisão do ECO entre evidência experimental e inferência de curador foi conferida nos
termos ECO:0000006 (*experimental evidence*) e ECO:0000305 (*curator inference used in
manual assertion*) do `eco.obo` atual, não no texto do artigo. Os exemplos moleculares
(11 isoformas da APP, cadeias A e B da insulina, ERCC6–PGBD3, HSP70-1A de HSPA1A e
HSPA1B) foram conferidos no cache do UniProt (`dados/cache/uniprot.json`) e no grafo.
