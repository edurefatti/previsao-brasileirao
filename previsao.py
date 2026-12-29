"""Prevê a temporada atual, ou a próxima, se a última já terminou.

Uso: python previsao.py   (rode atualizar.py antes, para ter os jogos novos)
"""
import sqlite3

import numpy as np
import pandas as pd

from simulacao import preparar, resumir, simular_muitas, somar_pontos
from variaveis import ELO_INICIAL, ler_serie_b

SIMULACOES = 10000

# Quem subiu da Série B. Todo fim de ano, acrescente uma linha com os 4 times,
# escritos como aparecem no BRA.csv. O resto o programa descobre sozinho.
PROMOVIDOS = {
    2027: ["Novorizontino", "Juventude", "Fortaleza", "Vila Nova"],
}


def rebaixados(jogos: pd.DataFrame, temporada: int) -> list[str]:
    """Os 4 últimos da temporada, por pontos, vitórias e saldo de gols."""
    ano = jogos[jogos.temporada == temporada]
    tabela = {time: 0 for time in set(ano.mandante)}
    vitorias, saldo = tabela.copy(), tabela.copy()
    for j in ano.itertuples():
        somar_pontos(tabela, j.mandante, j.visitante, j.resultado)
        vitorias[j.mandante] += j.resultado == "H"
        vitorias[j.visitante] += j.resultado == "A"
        saldo[j.mandante] += j.gols_mandante - j.gols_visitante
        saldo[j.visitante] += j.gols_visitante - j.gols_mandante
    return sorted(tabela, key=lambda t: (tabela[t], vitorias[t], saldo[t]))[:4]


def participantes(jogos: pd.DataFrame, temporada: int) -> list[str]:
    """Os 20 times: os do ano anterior, sem os rebaixados e com os promovidos."""
    if temporada not in PROMOVIDOS:
        raise SystemExit(f"Acrescente em PROMOVIDOS os 4 times que subiram para {temporada}.")
    anteriores = set(jogos[jogos.temporada == temporada - 1].mandante)
    times = (anteriores - set(rebaixados(jogos, temporada - 1))) | set(PROMOVIDOS[temporada])

    ano = jogos[jogos.temporada == temporada]
    estranhos = (set(ano.mandante) | set(ano.visitante)) - times
    if estranhos:
        raise SystemExit(f"Times do CSV que não estão na lista: {sorted(estranhos)}. "
                         "Confira a grafia em PROMOVIDOS.")
    if len(times) != 20:
        raise SystemExit(f"Esperava 20 times, mas encontrei {len(times)}: {sorted(times)}")
    return sorted(times)


def temporada_a_prever(jogos: pd.DataFrame) -> int:
    """A última temporada dos dados ou, se ela já terminou (380 jogos), a seguinte."""
    ultima = int(jogos.temporada.max())
    return ultima + 1 if (jogos.temporada == ultima).sum() >= 380 else ultima


def prever_temporada(jogos: pd.DataFrame, serie_b: pd.DataFrame | None = None,
                     ajustes: dict[str, float] | None = None) -> tuple[int, pd.Timestamp, int, pd.DataFrame]:
    """Devolve a temporada prevista, a data do último jogo, quantos faltam e a tabela.

    ajustes: pontos de Elo a somar em cada time, para simular um cenário ("E se?").
    """
    temporada = temporada_a_prever(jogos)
    times = participantes(jogos, temporada)
    # corte logo depois do último jogo que temos: usa tudo o que já aconteceu
    ultimo = pd.to_datetime(jogos.data).max()
    corte = (ultimo + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    pontos, faltam, prob, (notas, curva) = preparar(jogos, temporada, corte, times, serie_b)
    notas = notas.copy()
    for time, ajuste in (ajustes or {}).items():
        notas[time] = notas.get(time, ELO_INICIAL) + ajuste
    sorteio = np.random.default_rng(42)
    finais = simular_muitas(pontos, faltam, prob, sorteio, SIMULACOES, (notas, curva))
    return temporada, ultimo, len(faltam), resumir(pontos, finais, sorteio)


def main() -> None:
    with sqlite3.connect("data/brasileirao.db") as con:
        jogos = pd.read_sql("SELECT * FROM jogos", con)
        serie_b = ler_serie_b(con)

    temporada, ultimo, faltam, tabela = prever_temporada(jogos, serie_b)
    print(f"Brasileirão {temporada}, com jogos até {ultimo:%d/%m/%Y}: "
          f"faltam {faltam} jogos, {SIMULACOES} simulações\n")
    print(tabela.to_string())


if __name__ == "__main__":
    main()
