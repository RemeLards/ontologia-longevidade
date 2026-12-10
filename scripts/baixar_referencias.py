#!/usr/bin/env python3
"""Baixa os artigos citados no paper (paper/referencias.bib) para paper/referencias/.

Uso (na raiz do projeto):
  .venv/bin/python scripts/baixar_referencias.py            # baixa o que falta
  .venv/bin/python scripts/baixar_referencias.py -f         # baixa de novo
  .venv/bin/python scripts/baixar_referencias.py CHAVE ...  # só estas chaves do .bib

Cada arquivo recebe o nome da chave do .bib (budovsky2013longevitymap.pdf). Só são usadas
cópias em acesso aberto, nesta ordem: página dos autores ou link do .bib, PubMed Central (repositório aberto na AWS)
e as cópias abertas que o OpenAlex lista. Um PDF só é aceito se trouxer o título do artigo nas
primeiras páginas ou o DOI na primeira. PDFs colocados à mão na pasta são reconhecidos do mesmo jeito, com qualquer
nome, e nunca são alterados.

O que não tiver cópia aberta, ou cujo site recusar o download automático, vai para
paper/referencias/FALTANDO.txt, com o link para baixar pelo navegador ou
pela rede da universidade. A pasta está no .gitignore: os PDFs têm direitos autorais.
Requer o comando pdftotext (pacote poppler-utils).
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
BIB = RAIZ / "paper" / "referencias.bib"
PASTA = RAIZ / "paper" / "referencias"

# cópias abertas nas páginas dos autores, que não dá para deduzir do .bib
NEMO = "https://nemo.inf.ufes.br/wp-content/papercite-data/pdf/"
LINKS = {
    "guizzardi2005": NEMO + "ontological_foundations_for_structural_conceptual_models_2005.pdf",
    "fonseca2019relations": NEMO + "relations_in_ontology_driven_conceptual_modeling_2019.pdf",
    "guizzardi2013events": NEMO + "towards_ontological_foundations_for_the_conceptual_modeling"
                                  "_of_events_2013.pdf",
    "guerson2014ocl": NEMO + "support_for_domain_constraints_in_the_validation_of_ontologically"
                             "_well_founded_conceptual_models_2014.pdf",
    "garcia2022human": "https://annabernasconi.faculty.polimi.it/wp-content/uploads/"
                       "caise_2022___Forum.pdf",
}
# documentação na web: salva como HTML
PAGINAS = {
    "almeida2019gufo": "http://purl.org/nemo/doc/gufo",
    "sparql11": "https://www.w3.org/TR/sparql11-overview/",
}
NAO_SAO_ARTIGOS = {"oxigraph"}  # software

http = requests.Session()
http.headers["User-Agent"] = "baixar-referencias/1.0"


def normalizar(texto):
    """Só letras e números, sem acentos, espaços nem comandos LaTeX (o PDF quebra palavras)."""
    texto = re.sub(r"\\[a-zA-Z]+|\\.", "", texto)
    texto = unicodedata.normalize("NFKD", texto).lower()
    return re.sub(r"[^a-z0-9]", "", texto)


def ler_bib():
    entradas = {}
    for chave, corpo in re.findall(r"@\w+\{([^,]+),(.*?)\n\}", BIB.read_text("utf-8"), re.S):
        campos = {}
        for m in re.finditer(r"^\s*(\w+)\s*=\s*\{", corpo, re.M):
            i, nivel = m.end(), 1
            while nivel and i < len(corpo):
                nivel += {"{": 1, "}": -1}.get(corpo[i], 0)
                i += 1
            campos[m[1].lower()] = corpo[m.end():i - 1]
        entradas[chave.strip()] = campos
    return entradas


def texto_pdf(arquivo, paginas=3):
    r = subprocess.run(["pdftotext", "-l", str(paginas), str(arquivo), "-"], capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def e_o_artigo(texto, campos):
    if "biorxiv preprint" in texto.lower() and "preprint" not in campos.get("note", ""):
        return False  # o .bib cita a versão publicada
    if normalizar(campos["title"]) in normalizar(texto):
        return True
    # em layouts de duas colunas o título sai embaralhado; vale o DOI na primeira página
    primeira = re.sub(r"\s", "", texto.split("\f")[0]).lower()
    return "doi" in campos and campos["doi"].lower() in primeira


def obter(url, **kw):
    for tentativa in range(3):
        r = http.get(url, timeout=90, **kw)
        if r.status_code not in (429, 500, 502, 503):
            break
        time.sleep(3 * (tentativa + 1))
    return r


def links_bib(chave, campos):
    if chave in LINKS:
        yield "página dos autores", LINKS[chave]
    url = campos.get("url", "")
    if "arxiv.org/abs/" in url:
        yield "arXiv", url.replace("/abs/", "/pdf/")
    elif url.endswith(".pdf"):
        yield "link do .bib", url


def links_pmc(doi):
    r = obter("https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/",
              params={"ids": doi, "format": "json", "tool": "baixar-referencias"})
    pmcid = r.json()["records"][0].get("pmcid")
    if not pmcid:
        return
    base = "https://pmc-oa-opendata.s3.amazonaws.com/"
    r = obter(base, params={"list-type": "2", "prefix": pmcid + "."})
    # PMC123.1/PMC123.1.pdf; a pasta pode ter também PDFs de material suplementar
    principais = re.findall(rf"<Key>({pmcid}\.(\d+)/{pmcid}\.\2\.pdf)</Key>", r.text)
    for caminho, _ in sorted(principais, key=lambda x: -int(x[1])):
        yield "PMC", base + caminho


def links_openalex(doi):
    r = obter(f"https://api.openalex.org/works/doi:{doi}", params={"select": "locations"})
    if r.ok:
        for l in r.json()["locations"]:
            if l["is_oa"] and l["pdf_url"]:
                yield "OpenAlex", l["pdf_url"]


def candidatos(chave, campos):
    fontes = [lambda: links_bib(chave, campos)]
    if doi := campos.get("doi"):
        fontes += [lambda: links_pmc(doi), lambda: links_openalex(doi)]
    vistos = set()
    for fonte in fontes:
        try:
            for nome, url in fonte():
                if url not in vistos:
                    vistos.add(url)
                    yield nome, url
        except (requests.RequestException, ValueError, KeyError, IndexError) as e:
            print(f"    consulta falhou: {type(e).__name__}")


def baixar(chave, campos, destino):
    """Devolve o nome da fonte usada, ou None."""
    for nome, url in candidatos(chave, campos):
        try:
            r = obter(url)
        except requests.RequestException as e:
            print(f"    {nome}: {type(e).__name__}")
            continue
        if not r.ok or not r.content.startswith(b"%PDF"):
            print(f"    {nome}: não devolveu PDF (HTTP {r.status_code})")
            continue
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / "artigo.pdf"
            tmp.write_bytes(r.content)
            if not e_o_artigo(texto_pdf(tmp), campos):
                print(f"    {nome}: o título não confere, descartado ({url})")
                continue
            shutil.move(tmp, destino)
        return nome
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("chaves", nargs="*", help="chaves do .bib (padrão: todas)")
    ap.add_argument("-f", "--forcar", action="store_true", help="baixa de novo o que já existe")
    args = ap.parse_args()
    if not shutil.which("pdftotext"):
        sys.exit("falta o comando pdftotext (sudo apt install poppler-utils)")
    bib = ler_bib()
    if erradas := set(args.chaves) - set(bib):
        sys.exit(f"chaves que não estão no .bib: {', '.join(sorted(erradas))}")

    PASTA.mkdir(exist_ok=True)
    # PDFs postos à mão (nome diferente das chaves)
    manuais = {p.name: texto_pdf(p) for p in sorted(PASTA.glob("*.pdf")) if p.stem not in bib}
    novos, tinha, faltando = 0, 0, []
    for chave, campos in bib.items():
        if chave in NAO_SAO_ARTIGOS or (args.chaves and chave not in args.chaves):
            continue
        destino = PASTA / f"{chave}.{'html' if chave in PAGINAS else 'pdf'}"
        manual = next((n for n, t in manuais.items() if e_o_artigo(t, campos)), None)
        if not args.forcar and (destino.exists() or manual):
            tinha += 1
            print(f"  já existe  {chave}" + (f" ({manual})" if not destino.exists() else ""))
            continue
        if chave in PAGINAS:
            try:
                r = obter(PAGINAS[chave])
                fonte = "página web" if r.ok else None
                if fonte:
                    destino.write_bytes(r.content)
            except requests.RequestException:
                fonte = None
        else:
            fonte = baixar(chave, campos, destino)
        if fonte:
            novos += 1
            print(f"  baixado    {chave} [{fonte}]")
        elif not destino.exists() and not manual:
            faltando.append(chave)
            print(f"  FALTOU     {chave}")
        else:
            print(f"  mantido    {chave} (o novo download falhou)")
        time.sleep(0.4)  # limite de consultas do NCBI

    print(f"\n{novos} baixados, {tinha} já existiam, {len(faltando)} para baixar à mão")
    if not args.chaves:
        lista = PASTA / "FALTANDO.txt"
        if faltando:
            lista.write_text("".join(
                f"{c}\n  {bib[c]['title']}\n  "
                + (f"https://doi.org/{bib[c]['doi']}" if "doi" in bib[c] else bib[c].get("url", ""))
                + "\n\n" for c in faltando), "utf-8")
            print(f"lista com os links em {lista.relative_to(RAIZ)}")
        else:
            lista.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
