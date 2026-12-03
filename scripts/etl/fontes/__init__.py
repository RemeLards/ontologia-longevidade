"""Um módulo por fonte de dados. Cada um lê a fonte (extração), aplica as regras de
PROBLEMAS_JUNCAO.md (transformação) e escreve indivíduos em ctx.g (carga).

Convenções:
  - todo registro que não entra, ou entra ajustado, vai para ctx.log.descarta;
  - números para o relatório vão para ctx.n;
  - entidades compartilhadas (genes, estudos, variantes...) são registradas pelos
    métodos do Contexto e emitidas por etl/entidades.py.
"""
