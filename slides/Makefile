all: apresentacao.pdf notas.pdf

apresentacao.pdf: apresentacao.tex
	latexmk -pdf -interaction=nonstopmode apresentacao.tex

notas.pdf: notas.tex apresentacao.tex
	latexmk -pdf -interaction=nonstopmode notas.tex

clean:
	latexmk -c apresentacao.tex notas.tex
