"""Compara as pistas: qual delas separa melhor vitórias, empates e derrotas?

Uso: python comparar_pistas.py   (rode variaveis.py antes)
"""
import sqlite3

import pandas as pd

NOMES = ["visitante muito melhor", "visitante melhor", "parecidos",
         "mandante melhor", "mandante muito melhor"]


def main() -> None:
    with sqlite3.connect("data/brasileirao.db") as con:
        tabela = pd.read_sql("SELECT * FROM variaveis", con)

    # só até 2022, para não espiar os anos de avaliação
    treino = tabela[tabela.temporada < 2023].dropna(subset=["dif_forma", "dif_saldo"])

    for pista in ("dif_forma", "dif_saldo"):
        # ordena os jogos pela pista e divide em 5 grupos de tamanho igual
        grupos = pd.qcut(treino[pista].rank(method="first"), 5, labels=NOMES)
        resumo = pd.crosstab(grupos, treino.resultado, normalize="index")[["H", "D", "A"]]
        print(f"\nResultado (%) conforme {pista}:")
        print((100 * resumo).round(1).to_string())

    print(f"\nCorrelação entre as duas pistas: {treino.dif_forma.corr(treino.dif_saldo):.2f}")


if __name__ == "__main__":
    main()
