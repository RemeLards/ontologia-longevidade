"""Instancia a ontologia longevidadehumana com os dados das fontes.

Segue as regras de ontologia-tonto/src/PROBLEMAS_JUNCAO.md (seção 3). Lê os arquivos baixados por baixar_dados.sh,
as tabelas manuais de tabelas/ e as APIs de etl/apis.py (PubMed, Ensembl VEP e
BioMart, Open Genes e UniProt, com cache em dados/cache/).

Uso:
    .venv/bin/python scripts/instanciar.py            # tudo
    .venv/bin/python scripts/instanciar.py --offline  # sem rede: usa só o cache
    .venv/bin/python scripts/instanciar.py --recorte longevitymap,genage,cellage --saida /tmp/x
                                                      # outro recorte de genes, noutra pasta

Saídas (instancias/):
    longevidadehumana-instancias.ttl  indivíduos de todas as fontes (importa o modelo)
    longevidadehumana-amostra.ttl     recorte para o Protégé: GAF e HPA só dos genes da QC2
    catalog-v001.xml                  faz o Protégé achar o modelo no disco
    log/descartes.tsv                 tudo o que não entrou, com o motivo
    log/normalizacao_genes.tsv        símbolo de cada fonte -> hgncId, com o método
    relatorio.md                      números da instanciação e medições do M4
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import MODELO_TTL, RECORTE_FONTES, RECORTE_PADRAO, SAIDA
from .pipeline import rodar


def main(argv: list[str] | None = None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="não chama as APIs; usa só dados/cache/")
    ap.add_argument("--recorte", default=",".join(RECORTE_PADRAO),
                    help=f"fontes cujos genes formam o recorte, separadas por vírgula ({', '.join(RECORTE_FONTES)}; "
                         f"padrão: %(default)s)")
    ap.add_argument("--saida", type=Path, default=SAIDA, help="pasta de saída (padrão: instancias/)")
    args = ap.parse_args(argv)
    recorte = [f.strip().lower() for f in args.recorte.split(",") if f.strip()]
    if not recorte or set(recorte) - set(RECORTE_FONTES):
        ap.error(f"--recorte: use {', '.join(RECORTE_FONTES)}")
    if not MODELO_TTL.exists():
        sys.exit(f"falta o modelo exportado: {MODELO_TTL} (rode node scripts/exportar_gufo.mjs)")
    rodar(args.offline, recorte, args.saida.resolve())
