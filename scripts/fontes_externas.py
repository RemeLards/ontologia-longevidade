"""Consultas às APIs externas usadas pela instanciação, com cache em disco.

- PubMed (NCBI E-utilities, esummary): título de cada artigo (Study.name).
  Lotes de 200 PMIDs, no máximo 3 requisições/s sem chave de API
  (PROBLEMAS_JUNCAO.md 3.6). Defina NCBI_API_KEY no ambiente para subir o limite.
- Ensembl VEP (REST, POST /vep/human/id): consequência mais grave (soType) e genes
  sobrepostos (locatedIn) das variantes da LongevityMap. Lotes de 200 rsIDs.
- Open Genes (REST, GET /api/gene/search): mecanismos de envelhecimento de cada gene
  (agingMechanisms), ligados aos hallmarks pela tabela tabelas/opengenes_hallmarks.tsv
  (PROBLEMAS_JUNCAO.md 3.3b). Todos os genes, em páginas de 500.

O cache fica em dados/cache/ (fora do git, como o resto de dados/). Apague o arquivo
para consultar de novo.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "dados" / "cache"

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
VEP = "https://rest.ensembl.org/vep/human/id"
OPEN_GENES = "https://open-genes.com/api/gene/search"
LOTE = 200


def _ler(nome: str) -> dict:
    p = CACHE / nome
    return json.loads(p.read_text()) if p.exists() else {}


def _gravar(nome: str, dados: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = CACHE / (nome + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=0, sort_keys=True))
    tmp.replace(CACHE / nome)


def _post(url: str, tentativas: int = 5, **kw) -> requests.Response:
    for i in range(tentativas):
        try:
            r = requests.post(url, timeout=180, **kw)
        except requests.RequestException:
            time.sleep(2 ** i)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            espera = float(r.headers.get("Retry-After", 2 ** i))
            time.sleep(espera)
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"falhou depois de {tentativas} tentativas: {url}")


def _get(url: str, tentativas: int = 5, **kw) -> requests.Response:
    for i in range(tentativas):
        try:
            r = requests.get(url, timeout=300, **kw)
        except requests.RequestException:
            time.sleep(2 ** i)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(float(r.headers.get("Retry-After", 2 ** i)))
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"falhou depois de {tentativas} tentativas: {url}")


def titulos_pubmed(pmids: set[str], log=print) -> dict[str, str]:
    """PMID -> título. PMIDs sem título (retirados, inválidos) ficam com ""."""
    cache = _ler("pubmed.json")
    faltam = sorted(p for p in pmids if p not in cache)
    if faltam:
        log(f"  PubMed: {len(faltam)} PMIDs a consultar ({len(pmids) - len(faltam)} no cache)")
    chave = os.environ.get("NCBI_API_KEY")
    intervalo = 0.11 if chave else 0.34
    for i in range(0, len(faltam), LOTE):
        lote = faltam[i:i + LOTE]
        dados = {"db": "pubmed", "id": ",".join(lote), "retmode": "json"}
        if chave:
            dados["api_key"] = chave
        res = _post(EUTILS, data=dados).json().get("result", {})
        for p in lote:
            cache[p] = (res.get(p) or {}).get("title", "") or ""
        _gravar("pubmed.json", cache)
        time.sleep(intervalo)
    return {p: cache.get(p, "") for p in pmids}


def anotar_vep(rsids: set[str], log=print) -> dict[str, dict]:
    """rsID -> {"so": consequência mais grave, "genes": [hgncId...]} ou {} se o VEP
    não conhece o rsID. Genes = transcritos que sobrepõem a variante (exclui
    upstream/downstream/intergênico, que são só vizinhança)."""
    cache = _ler("vep.json")
    faltam = sorted(r for r in rsids if r not in cache)
    if faltam:
        log(f"  VEP: {len(faltam)} rsIDs a consultar ({len(rsids) - len(faltam)} no cache)")
    vizinhanca = {"upstream_gene_variant", "downstream_gene_variant", "intergenic_variant"}
    cab = {"Content-Type": "application/json", "Accept": "application/json"}
    for i in range(0, len(faltam), LOTE):
        lote = faltam[i:i + LOTE]
        res = _post(VEP, headers=cab, data=json.dumps({"ids": lote})).json()
        vistos = set()
        for v in res:
            rs = v.get("input") or v.get("id")
            genes = sorted({
                t["hgnc_id"] for t in v.get("transcript_consequences", [])
                if t.get("hgnc_id") and not set(t.get("consequence_terms", [])) <= vizinhanca
            })
            cache[rs] = {"so": v.get("most_severe_consequence", ""), "genes": genes}
            vistos.add(rs)
        for rs in lote:
            if rs not in vistos:
                cache[rs] = {}
        _gravar("vep.json", cache)
        log(f"    VEP {min(i + LOTE, len(faltam))}/{len(faltam)}")
        time.sleep(0.1)
    return {r: cache.get(r, {}) for r in rsids}


def mecanismos_opengenes(log=print, offline: bool = False) -> list[dict]:
    """Todos os genes do Open Genes: [{"symbol", "ncbiId", "mecanismos": [nome...]}].
    O cache guarda a lista inteira (a API não filtra por lista de genes)."""
    cache = _ler("opengenes.json")
    if cache.get("genes") or offline:
        return cache.get("genes", [])
    genes, pagina, total = [], 1, 1
    while pagina <= total:
        res = _get(OPEN_GENES, params={"lang": "en", "page": pagina, "pageSize": 500}).json()
        total = res["options"]["pagination"]["pagesTotal"]
        for it in res["items"]:
            genes.append({
                "symbol": it.get("symbol") or "",
                "ncbiId": str(it["ncbiId"]) if it.get("ncbiId") else "",
                "mecanismos": sorted({m["name"] for m in it.get("agingMechanisms") or []}),
            })
        log(f"    Open Genes página {pagina}/{total}")
        pagina += 1
    _gravar("opengenes.json", {"genes": genes})
    return genes
