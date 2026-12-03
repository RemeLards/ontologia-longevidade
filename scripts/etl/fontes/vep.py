"""Ensembl VEP para as variantes da LongevityMap, que não trazem consequência nem gene.

rsID -> soType (consequência mais grave) e locatedIn (genes cujos transcritos a
sobrepõem). Variantes sem rsID de registros de um gene só recebem esse gene.
"""
from __future__ import annotations

from .. import apis
from ..contexto import Contexto
from ..log import info
from .longevitymap import ResultadoLM


def anotar(ctx: Contexto, lm: ResultadoLM):
    info("Ensembl VEP (variantes da LongevityMap)...")
    res = apis.anotar_vep(lm.rsids, log=info, offline=ctx.offline)
    for rs in sorted(lm.rsids):
        d = res.get(rs) or {}
        if not d:
            ctx.log.descarta("LongevityMap", rs, "rsID desconhecido no VEP (sem soType nem locatedIn)")
            continue
        v = ctx.variantes[rs]
        so = d.get("so")
        if so in ctx.ref.so_por_nome:
            v["so"].add(ctx.ref.so_por_nome[so])
        elif so:
            ctx.log.descarta("LongevityMap", rs, "consequência VEP fora da SO", so)
        for h in d.get("genes", []):
            if h in ctx.hgnc.simbolo:
                v["genes"].add(h)
        ctx.n["lm_rsids_vep"] += 1
    for chave, h in lm.var_local:
        ctx.variantes[chave]["genes"].add(h)
