"""Consultas às APIs externas usadas pela instanciação, com cache em disco.

- PubMed (NCBI E-utilities, esummary): título de cada artigo (Study.name).
  Lotes de 200 PMIDs, no máximo 3 requisições/s sem chave de API
  (PROBLEMAS_JUNCAO.md 3.6). Defina NCBI_API_KEY no ambiente para subir o limite.
- Ensembl VEP (REST, POST /vep/human/id): consequência mais grave (soType) e genes
  sobrepostos (locatedIn) das variantes da LongevityMap. Lotes de 200 rsIDs.
- Open Genes (REST, GET /api/gene/search): mecanismos de envelhecimento de cada gene
  (agingMechanisms), ligados aos hallmarks pela tabela tabelas/opengenes_hallmarks.tsv
  (PROBLEMAS_JUNCAO.md 3.3b), e doenças. Todos os genes, em páginas de 500.
- Open Genes (GET /api/gene/{símbolo}): experimentos de tempo de vida, um gene por vez,
  só os genes do recorte (a API é lenta: ~6 s por gene na 1ª rodada).
- Open Genes (GET /api/gene/{símbolo}): também as mudanças com a idade
  (ageRelatedChangesOfGene) e as síndromes progeroides (geneAssociatedWithProgeriaSyndromes),
  num cache próprio (opengenes_pesquisas.json).
- PubMed (esearch, campo [doi]): PMID dos registros do Open Genes que só têm DOI.
- Ensembl (BioMart): todos os transcritos humanos (ENST, biotipo, canônico) numa
  consulta só, gravada em dados/ensembl/transcritos.tsv (baixar_dados.sh também baixa).
- UniProt (REST, /uniprotkb/stream em JSON): isoformas com o transcrito do Ensembl
  correspondente e as cadeias/peptídeos (PRO_) de cada proteína. Lotes de 100.

O cache fica em dados/cache/ (fora do git, como o resto de dados/). Apague o arquivo
para consultar de novo. Com offline=True nenhuma função vai à rede: devolve só o que
está no cache.
"""
from __future__ import annotations

import json
import os
import time

import requests

from .config import DADOS

CACHE = DADOS / "cache"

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


def titulos_pubmed(pmids: set[str], log=print, offline: bool = False) -> dict[str, str]:
    """PMID -> título. PMIDs sem título (retirados, inválidos) ficam com ""."""
    cache = _ler("pubmed.json")
    faltam = [] if offline else sorted(p for p in pmids if p not in cache)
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


VARIACAO = "https://rest.ensembl.org/variation/homo_sapiens"


def classes_variantes(rsids: set[str], log=print, offline: bool = False) -> dict[str, dict]:
    """rsID -> {"var_class": classe no Ensembl (SNP, indel, insertion, deletion...),
    "chr": cromossomos no GRCh38 (inclui trechos alternativos)} ou {} se o Ensembl não
    conhece o rsID (retirado). Usado nos subtipos de Variant (SNV/Indel)."""
    cache = _ler("ensembl_variacao.json")
    faltam = [] if offline else sorted(r for r in rsids if r not in cache)
    if faltam:
        log(f"  Ensembl variation: {len(faltam)} rsIDs a consultar ({len(rsids) - len(faltam)} no cache)")
    cab = {"Content-Type": "application/json", "Accept": "application/json"}
    for i in range(0, len(faltam), 100):            # lotes de 200 passam do tempo limite
        lote = faltam[i:i + 100]
        res = _post(VARIACAO, headers=cab, data=json.dumps({"ids": lote})).json()
        for rs in lote:
            v = res.get(rs)
            cache[rs] = {} if not v else {
                "var_class": v.get("var_class"),
                "chr": sorted({m.get("seq_region_name") for m in v.get("mappings", [])
                               if m.get("assembly_name") == "GRCh38"}),
            }
        _gravar("ensembl_variacao.json", cache)
        log(f"    Ensembl variation {min(i + 100, len(faltam))}/{len(faltam)}")
        time.sleep(0.2)
    return {r: cache.get(r, {}) for r in rsids}


def anotar_vep(rsids: set[str], log=print, offline: bool = False) -> dict[str, dict]:
    """rsID -> {"so": consequência mais grave, "genes": [hgncId...]} ou {} se o VEP
    não conhece o rsID. Genes = transcritos que sobrepõem a variante (exclui
    upstream/downstream/intergênico, que são só vizinhança)."""
    cache = _ler("vep.json")
    faltam = [] if offline else sorted(r for r in rsids if r not in cache)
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
    """Todos os genes do Open Genes: [{"symbol", "ncbiId", "mecanismos": [nome...],
    "doencas": [{"id", "icdCode", "name"}...]}].
    O cache guarda a lista inteira (a API não filtra por lista de genes)."""
    cache = _ler("opengenes.json")
    atual = cache.get("genes") and all("doencas" in g for g in cache["genes"])
    if atual or offline:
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
                "doencas": [{"id": str(d["id"]), "icdCode": d.get("icdCode") or "", "name": d.get("name") or ""}
                            for d in it.get("diseases") or []],
            })
        log(f"    Open Genes página {pagina}/{total}")
        pagina += 1
    _gravar("opengenes.json", {"genes": genes})
    return genes


OPEN_GENES_GENE = "https://open-genes.com/api/gene/{}"


def experimentos_opengenes(simbolos: set[str], log=print, offline: bool = False) -> dict[str, list[dict]]:
    """Símbolo do Open Genes -> experimentos de tempo de vida (researches.increaseLifespan),
    só com os campos usados. Uma requisição por gene (a busca não traz os experimentos)."""
    cache = _ler("opengenes_experimentos.json")
    faltam = sorted(s for s in simbolos if s not in cache)
    if faltam and not offline:
        log(f"  Open Genes: {len(faltam)} genes a consultar ({len(simbolos) - len(faltam)} no cache)")
        campos = ("id", "modelOrganism", "organismLine", "sex", "interventionResultForLifespan",
                  "lifespanMeanChangePercent", "lifespanMedianChangePercent", "lifespanMaxChangePercent",
                  "pmid", "doi")
        for i, s in enumerate(faltam, 1):
            d = _get(OPEN_GENES_GENE.format(s), params={"lang": "en"}).json()
            exps = []
            for r in ((d.get("researches") or {}).get("increaseLifespan") or []):
                e = {k: r.get(k) for k in campos}
                metodos = set()
                for grupo in ("experiment", "controlAndExperiment"):
                    for iv in ((r.get("interventions") or {}).get(grupo) or []):
                        if iv.get("interventionMethod"):
                            metodos.add(iv["interventionMethod"])
                e["metodos"] = sorted(metodos)
                exps.append(e)
            cache[s] = exps
            if i % 50 == 0 or i == len(faltam):
                _gravar("opengenes_experimentos.json", cache)
                log(f"    Open Genes {i}/{len(faltam)}")
            time.sleep(0.1)
    return {s: cache.get(s, []) for s in simbolos}


ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"


def pmids_por_doi(dois: set[str], log=print, offline: bool = False) -> dict[str, str]:
    """DOI -> PMID (ou "" se o PubMed não acha ou acha mais de um)."""
    cache = _ler("doi_pmid.json")
    faltam = sorted(d for d in dois if d not in cache)
    if faltam and not offline:
        log(f"  PubMed: {len(faltam)} DOIs a converter ({len(dois) - len(faltam)} no cache)")
        chave = os.environ.get("NCBI_API_KEY")
        for d in faltam:
            params = {"db": "pubmed", "term": f"{d}[doi]", "retmode": "json"}
            if chave:
                params["api_key"] = chave
            ids = _get(ESEARCH, params=params).json().get("esearchresult", {}).get("idlist", [])
            cache[d] = ids[0] if len(ids) == 1 else ""
            time.sleep(0.11 if chave else 0.34)
        _gravar("doi_pmid.json", cache)
    return {d: cache.get(d, "") for d in dois}


PESQUISAS_OG = ("ageRelatedChangesOfGene", "geneAssociatedWithProgeriaSyndromes")


def pesquisas_opengenes(simbolos: set[str], log=print, offline: bool = False) -> dict[str, dict]:
    """Símbolo -> {categoria: [registro bruto...]} para as categorias de PESQUISAS_OG."""
    cache = _ler("opengenes_pesquisas.json")
    faltam = sorted(s for s in simbolos if s not in cache)
    if faltam and not offline:
        log(f"  Open Genes (pesquisas): {len(faltam)} genes a consultar ({len(simbolos) - len(faltam)} no cache)")
        for i, s in enumerate(faltam, 1):
            d = _get(OPEN_GENES_GENE.format(s), params={"lang": "en"}).json()
            r = d.get("researches") or {}
            cache[s] = {k: r.get(k) or [] for k in PESQUISAS_OG}
            if i % 25 == 0 or i == len(faltam):
                _gravar("opengenes_pesquisas.json", cache)
                log(f"    Open Genes {i}/{len(faltam)}")
            time.sleep(0.1)
    return {s: cache.get(s, {}) for s in simbolos}


BIOMART = "https://www.ensembl.org/biomart/martservice"
BIOMART_CONSULTA = ('<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE Query><Query virtualSchemaName="default" '
                    'formatter="TSV" header="1" uniqueRows="1" datasetConfigVersion="0.6">'
                    '<Dataset name="hsapiens_gene_ensembl" interface="default">'
                    '<Attribute name="ensembl_gene_id"/><Attribute name="ensembl_transcript_id"/>'
                    '<Attribute name="transcript_biotype"/><Attribute name="transcript_is_canonical"/>'
                    '</Dataset></Query>')
ARQ_TRANSCRITOS = DADOS / "ensembl" / "transcritos.tsv"


def transcritos_ensembl(genes: set[str], log=print, offline: bool = False) -> dict[str, dict]:
    """ENSG -> {"transcritos": [{"id", "biotipo", "canonico"}...]} ou {} (desconhecido).
    Lê dados/ensembl/transcritos.tsv (BioMart, todos os transcritos humanos; baixado por
    baixar_dados.sh ou aqui, se faltar). O REST /lookup/id?expand=1 é lento (~2 s/gene)."""
    if not ARQ_TRANSCRITOS.exists():
        if offline:
            return {g: {} for g in genes}
        log("  Ensembl BioMart: baixando todos os transcritos humanos")
        ARQ_TRANSCRITOS.parent.mkdir(parents=True, exist_ok=True)
        r = _get(BIOMART, params={"query": BIOMART_CONSULTA})
        if not r.text.startswith("Gene stable ID"):
            raise RuntimeError("BioMart não devolveu a tabela: " + r.text[:200])
        ARQ_TRANSCRITOS.write_text(r.text)
    por_gene: dict[str, list] = {}
    with open(ARQ_TRANSCRITOS, encoding="utf-8") as f:
        next(f)
        for l in f:
            g, t, bio, can = (l.rstrip("\n").split("\t") + ["", "", "", ""])[:4]
            if g in genes:
                por_gene.setdefault(g, []).append({"id": t, "biotipo": bio, "canonico": can == "1"})
    return {g: ({"transcritos": por_gene[g]} if g in por_gene else {}) for g in genes}


UNIPROT_STREAM = "https://rest.uniprot.org/uniprotkb/stream"


def proteinas_uniprot(acessos: set[str], log=print, offline: bool = False) -> dict[str, dict]:
    """Acesso -> {"nome", "tamanho", "isoformas": [{"id", "canonica", "nome"}],
    "ensembl": [{"transcrito", "gene", "isoforma"}], "cadeias": [{"id", "tipo", "nome", "inicio", "fim"}]}
    ou {} (acesso obsoleto/desconhecido)."""
    cache = _ler("uniprot.json")
    faltam = sorted(a for a in acessos if a not in cache)
    if faltam and not offline:
        log(f"  UniProt: {len(faltam)} acessos a consultar ({len(acessos) - len(faltam)} no cache)")
        campos = "accession,protein_name,length,xref_ensembl,ft_chain,ft_peptide,cc_alternative_products"
        for i in range(0, len(faltam), 100):
            lote = faltam[i:i + 100]
            q = " OR ".join(f"accession:{a}" for a in lote)
            res = _get(UNIPROT_STREAM, params={"query": q, "format": "json", "fields": campos}).json()
            vistos = set()
            for e in res.get("results", []):
                acc = e["primaryAccession"]
                desc = e.get("proteinDescription") or {}
                nome = ((desc.get("recommendedName") or {}).get("fullName") or {}).get("value") \
                    or (((desc.get("submissionNames") or [{}])[0]).get("fullName") or {}).get("value", "")
                iso = []
                for c in e.get("comments") or []:
                    if c.get("commentType") == "ALTERNATIVE PRODUCTS":
                        for it in c.get("isoforms") or []:
                            for iid in it.get("isoformIds") or []:
                                iso.append({"id": iid, "canonica": it.get("isoformSequenceStatus") == "Displayed",
                                            "nome": (it.get("name") or {}).get("value", "")})
                ens = []
                for x in e.get("uniProtKBCrossReferences") or []:
                    if x.get("database") != "Ensembl":
                        continue
                    props = {p["key"]: p["value"] for p in x.get("properties") or []}
                    ens.append({"transcrito": x["id"].split(".")[0], "gene": props.get("GeneId", "").split(".")[0],
                                "isoforma": x.get("isoformId", "")})
                cad = []
                for f in e.get("features") or []:
                    if f.get("type") in ("Chain", "Peptide") and f.get("featureId"):
                        loc = f.get("location") or {}
                        cad.append({"id": f["featureId"], "tipo": f["type"], "nome": f.get("description", ""),
                                    "inicio": (loc.get("start") or {}).get("value"),
                                    "fim": (loc.get("end") or {}).get("value")})
                cache[acc] = {"nome": nome, "tamanho": (e.get("sequence") or {}).get("length"),
                              "isoformas": iso, "ensembl": ens, "cadeias": cad}
                vistos.add(acc)
            for a in lote:
                if a not in vistos:
                    cache.setdefault(a, {})
            _gravar("uniprot.json", cache)
            log(f"    UniProt {min(i + 100, len(faltam))}/{len(faltam)}")
            time.sleep(0.2)
    return {a: cache.get(a, {}) for a in acessos}
