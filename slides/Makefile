all: apresentacao.pdf notas.pdf

apresentacao.pdf: apresentacao.tex $(wildcard figuras/*.pdf)
	latexmk -g -pdf -interaction=nonstopmode apresentacao.tex

notas.pdf: notas.tex apresentacao.tex $(wildcard figuras/*.pdf)
	latexmk -g -pdf -interaction=nonstopmode notas.tex

curta: apresentacao-curta.pdf

apresentacao-curta.pdf: apresentacao-curta.tex $(wildcard figuras/*.pdf)
	latexmk -g -pdf -interaction=nonstopmode apresentacao-curta.tex

clean:
	latexmk -c apresentacao.tex notas.tex apresentacao-curta.tex

.PHONY: all curta clean
