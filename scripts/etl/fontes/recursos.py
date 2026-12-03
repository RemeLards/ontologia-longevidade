"""Proveniência: organizações, conjuntos de dados e ontologias usados (PROBLEMAS.md, "Fontes")."""
from __future__ import annotations

from ..config import CONJUNTOS, ONTOLOGIAS, ORGANIZACOES, USA_VOCABULARIO
from ..contexto import Contexto
from ..rdf import lh, lit, nn


def instanciar(ctx: Contexto):
    g = ctx.g
    for oid, nome in ORGANIZACOES.items():
        o = nn("org", oid)
        g.individuo(o, "Organization", nome)
        g.add(o, lh("Organization.name"), lit(nome))
    for cid, (nome, url, org) in CONJUNTOS.items():
        c = nn("res", cid)
        g.individuo(c, "Dataset", nome)
        g.add(c, lh("Dataset.name"), lit(nome))
        g.add(c, lh("Dataset.url"), lit(url))
        g.add(c, lh("InformationResource.maintainedBy"), nn("org", org))
    for oid, (nome, url, org) in ONTOLOGIAS.items():
        o = nn("res", oid)
        g.individuo(o, "Ontology", nome)
        g.add(o, lh("Ontology.name"), lit(nome))
        g.add(o, lh("Ontology.url"), lit(url))
        g.add(o, lh("InformationResource.maintainedBy"), nn("org", org))
    for c, o in USA_VOCABULARIO:
        g.add(nn("res", c), lh("Dataset.usesVocabulary"), nn("res", o))
