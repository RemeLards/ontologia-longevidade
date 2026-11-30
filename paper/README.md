# Artigo (formato CEUR-WS, coluna simples, inglês)

- `longevidade.tex`: o texto. Números tirados de `instancias/relatorio.md` e de
  `consultas/resultados/` (rodada de 2026-11-30). Se os dados mudarem, conferir.
- `referencias.bib`: referências conferidas no PubMed e no Crossref.
- `figuras/modelo.pdf` (e `.svg`): a Figura 1, desenhada pelo Tonto Visualizer a partir
  do `.tonto`, com a arrumação de `ontologia-tonto/src/views/ontologia-nova.tontoview`.
  Para mudar a figura, arrume o diagrama no VS Code (**Tonto: Open Diagram**, arrastando
  as classes) e rode `node scripts/diagrama.cjs` (`--legenda` inclui a legenda de cores).
  Não editar o PDF à mão.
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
agradecimentos e a declaração de uso de IA generativa.
