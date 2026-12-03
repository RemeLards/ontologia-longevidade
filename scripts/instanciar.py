#!/usr/bin/env python3
"""Instancia a ontologia longevidadehumana com os dados das fontes.

Ponto de entrada; o código do ETL está no pacote scripts/etl/ (ver etl/__init__.py).

Uso:
    .venv/bin/python scripts/instanciar.py            # tudo
    .venv/bin/python scripts/instanciar.py --offline  # sem rede: usa só o cache
    .venv/bin/python scripts/instanciar.py --recorte longevitymap,genage,cellage --saida /tmp/x
    .venv/bin/python scripts/instanciar.py --help
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from etl.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
