"""Calcula como as chances mudaram ao longo de uma temporada, rodada a rodada.

Grava a tabela `evolucao` no banco, que o painel vai usar.

Uso: python evolucao.py        (temporada 2024)
     python evolucao.py 2026   (outra temporada)
"""
import sqlite3
import sys

import numpy as np
import pandas as pd

from previsao import PROMOVIDOS, participantes
from simulacao import preparar, resumir, simular_muitas
from variaveis import ler_serie_b

JOGOS_POR_RODADA = 10


def cortes(ano: pd.DataFrame) -> list[tuple[int, str]]:
    """Uma data para cada 10 jogos disputados, que é mais ou menos uma rodada.

    Com jogos adiados, isso não bate exatamente com o número oficial da rodada.
    """
    datas = ano.data.sort_values().tolist()
    lista = [(0, datas[0])]  # antes do primeiro jogo
    for n in range(JOGOS_POR_RODADA, len(datas) + 1, JOGOS_POR_RODADA):
        seguinte = pd.to_datetime(datas[n - 1]) + pd.Timedelta(days=1)
        lista.append((n // JOGOS_POR_RODADA, seguinte.strftime("%Y-%m-%d")))
    return lista


def calcular_evolucao(jogos: pd.DataFrame, temporada: int,
                      serie_b: pd.DataFrame | None = None) -> pd.DataFrame:
    ano = jogos[jogos.temporada == temporada]
    # no começo do ano, alguns times ainda não jogaram: usamos a lista de participantes
    times = participantes(jogos, temporada) if temporada in PROMOVIDOS else None
    partes = []
    for rodada, corte in cortes(ano):
        pontos, faltam, prob, forcas = preparar(jogos, temporada, corte, times, serie_b)
        sorteio = np.random.default_rng(42)
        finais = simular_muitas(pontos, faltam, prob, sorteio, forcas=forcas)
        tabela = resumir(pontos, finais, sorteio)
        tabela = tabela.rename_axis("time").reset_index()
        partes.append(tabela.assign(temporada=temporada, rodada=rodada, data=corte))
    return pd.concat(partes, ignore_index=True)


def main(temporada: int) -> None:
    with sqlite3.connect("data/brasileirao.db") as con:
        jogos = pd.read_sql("SELECT * FROM jogos", con)
        evolucao = calcular_evolucao(jogos, temporada, ler_serie_b(con))
        evolucao.to_sql("evolucao", con, if_exists="replace", index=False)

    for coluna, titulo in [("titulo_%", "título"), ("rebaixado_%", "rebaixamento")]:
        grade = evolucao.pivot(index="rodada", columns="time", values=coluna)
        maiores = grade.max().nlargest(6).index  # os 6 que chegaram mais perto
        print(f"\nChance de {titulo} (%), {temporada}:")
        print(grade.loc[grade.index % 5 == 0, maiores].to_string())
    print("\nTabela evolucao gravada no banco, com todas as rodadas.")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2024)
