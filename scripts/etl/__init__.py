"""ETL da ontologia longevidadehumana: das fontes de dados para indivíduos OWL (Turtle).

Rodar: .venv/bin/python scripts/instanciar.py [--offline] [--recorte ...] [--saida ...]

Organização:
  config.py       caminhos, recorte, critérios de filtro e catálogos fixos (o que é decisão)
  rdf.py          IRIs, prefixos, literais e o Grafo (triplas por grupo)
  log.py          descartes e normalização de genes
  referencias.py  HGNC, GO/CL/SO e tabelas manuais
  contexto.py     estado compartilhado e registro das entidades citadas por várias fontes
  apis.py         PubMed, VEP, Open Genes, UniProt e BioMart, com cache em dados/cache/
  fontes/         um módulo por fonte (extração + transformação + carga)
  entidades.py    emissão das entidades compartilhadas (genes, variantes, estudos...)
  saida.py        Turtle completo e amostra, catálogo do Protégé e logs
  relatorio.py    relatorio.md
  pipeline.py     a sequência das etapas, com as dependências entre elas
  cli.py          argumentos de linha de comando
"""
