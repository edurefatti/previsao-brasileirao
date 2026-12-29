"""Simula o resto do campeonato e estima as chances de título e rebaixamento.

Os jogos antes de CORTE usam o resultado real. Os outros são sorteados com as
probabilidades do modelo, milhares de vezes.

Uso: python simulacao.py
"""
import sqlite3

import numpy as np
import pandas as pd

from modelo import CLASSES, prever
from variaveis import ELO_INICIAL, calcular_elo, ler_serie_b

TEMPORADA = 2024
CORTE = "2024-08-01"  # fingimos que hoje é este dia: daqui para a frente, nada é conhecido
SIMULACOES = 2000

# O Elo não acerta a força exata de um time, e ela ainda muda durante o ano
# (reforços, lesões, técnico). Em cada simulação, a nota de cada time sobe ou
# desce ao acaso, em geral até este valor. Escolhido em 2015 a 2022.
INCERTEZA = 80


def somar_pontos(pontos: dict[str, int], mandante: str, visitante: str, resultado: str) -> None:
    """Atualiza `pontos` com o resultado de um jogo (H, D ou A)."""
    if resultado == "H":
        pontos[mandante] += 3
    elif resultado == "A":
        pontos[visitante] += 3
    else:
        pontos[mandante] += 1
        pontos[visitante] += 1


def simular_uma_vez(pontos_atuais: dict[str, int], jogos: list[tuple[str, str]],
                    prob: np.ndarray, sorteio: np.random.Generator) -> dict[str, int]:
    """Joga uma vez os jogos que faltam e devolve os pontos finais de cada time.

    jogos: lista de (mandante, visitante)
    prob:  uma linha por jogo, com as chances de H, D e A
    """
    pontos = pontos_atuais.copy()  # cópia: cada simulação começa da tabela real

    for (mandante, visitante), chances in zip(jogos, prob):
        resultado = sorteio.choice(CLASSES, p=chances)
        somar_pontos(pontos, mandante, visitante, resultado)

    return pontos


def simular_muitas(pontos: dict[str, int], jogos: list[tuple[str, str]], prob: np.ndarray,
                   sorteio: np.random.Generator, vezes: int = SIMULACOES,
                   forcas: tuple[dict[str, float], pd.DataFrame] | None = None) -> pd.DataFrame:
    """A mesma ideia de simular_uma_vez, repetida `vezes` vezes e bem mais rápida.

    Em vez de um sorteio por vez, sorteia todos os jogos de todas as simulações
    de uma só vez. Devolve uma linha por simulação e uma coluna por time.

    forcas: as notas Elo e a curva, vindas de preparar. Com elas, a força de cada
    time varia de uma simulação para outra (veja INCERTEZA).
    """
    times = list(pontos)
    finais = np.tile([pontos[t] for t in times], (vezes, 1))
    if jogos:
        p_h, p_d = prob[:, 0], prob[:, 1]
        if forcas:
            p_h, p_d = sortear_forcas(times, jogos, forcas, sorteio, vezes)
        # um número entre 0 e 1 por jogo: até P(H) é H, até P(H)+P(D) é D, o resto é A
        numero = sorteio.random((vezes, len(jogos)))
        deu_h = numero < p_h
        deu_a = numero >= p_h + p_d
        for i, (mandante, visitante) in enumerate(jogos):
            empate = ~deu_h[:, i] & ~deu_a[:, i]
            finais[:, times.index(mandante)] += 3 * deu_h[:, i] + empate
            finais[:, times.index(visitante)] += 3 * deu_a[:, i] + empate
    return pd.DataFrame(finais, columns=times)


def sortear_forcas(times, jogos, forcas, sorteio, vezes) -> tuple[np.ndarray, np.ndarray]:
    """Varia o Elo dos times em cada simulação e devolve as novas chances de H e D."""
    notas, curva = forcas
    total = len(times) * (len(times) - 1)
    desvio = INCERTEZA * len(jogos) / total  # menos jogos pela frente, menos incerteza
    base = np.array([notas.get(t, ELO_INICIAL) for t in times])
    elo = base + sorteio.normal(0, desvio, (vezes, len(times)))
    casa = [times.index(m) for m, _ in jogos]
    fora = [times.index(v) for _, v in jogos]
    diferenca = elo[:, casa] - elo[:, fora]
    return np.interp(diferenca, curva.index, curva.H), np.interp(diferenca, curva.index, curva.D)


def preparar(jogos: pd.DataFrame, temporada: int = TEMPORADA, corte: str = CORTE,
             times: list[str] | None = None, serie_b: pd.DataFrame | None = None):
    """Separa o que já aconteceu do que falta e calcula as chances de cada jogo.

    times: os 20 participantes. Sem essa lista, usa os que aparecem nos dados.

    Devolve: pontos atuais, jogos que faltam, chances de cada jogo e as forças
    (notas Elo e curva, que diz as chances de H, D e A para cada diferença de Elo).
    """
    passado = jogos[jogos.data < corte]
    ano = jogos[jogos.temporada == temporada]
    jogados = ano[ano.data < corte]
    times = sorted(times or set(ano.mandante))

    # tabela real até o corte
    pontos = {time: 0 for time in times}
    for jogo in jogados.itertuples():
        somar_pontos(pontos, jogo.mandante, jogo.visitante, jogo.resultado)

    # Todos se enfrentam em casa e fora. O que ainda não foi jogado é o que falta,
    # então não precisamos do calendário.
    ja_foi = set(zip(jogados.mandante, jogados.visitante))
    faltam = pd.DataFrame(
        [(m, v) for m in times for v in times if m != v and (m, v) not in ja_foi],
        columns=["mandante", "visitante"],
    )

    # O Elo fica parado no dia do corte. Usamos só ele porque a forma e o saldo
    # dos próximos meses ainda não existiriam.
    antes, notas = calcular_elo(passado, serie_b, proxima=temporada)
    treino = passado.assign(dif_elo=antes.elo_mandante - antes.elo_visitante)
    treino = treino[treino.temporada < temporada]
    curva = pd.DataFrame({"dif_elo": np.arange(-1500.0, 1501, 10)})
    curva[CLASSES] = prever(treino, curva, ["dif_elo"])
    forcas = (notas, curva.set_index("dif_elo"))
    if faltam.empty:
        return pontos, [], np.empty((0, 3)), forcas
    faltam["dif_elo"] = [
        notas.get(m, ELO_INICIAL) - notas.get(v, ELO_INICIAL)
        for m, v in zip(faltam.mandante, faltam.visitante)
    ]
    prob = prever(treino, faltam, ["dif_elo"])
    return pontos, list(zip(faltam.mandante, faltam.visitante)), prob, forcas


def resumir(pontos: dict[str, int], finais: pd.DataFrame, sorteio: np.random.Generator) -> pd.DataFrame:
    """Conta em quantas simulações cada time foi campeão ou caiu."""
    # empate em pontos é decidido por sorteio
    # (simplificação: a regra real usa vitórias e depois saldo de gols)
    desempate = sorteio.random(finais.shape)
    posicao = (finais + desempate).rank(axis=1, ascending=False)
    tabela = pd.DataFrame({
        "pontos_hoje": pd.Series(pontos),
        "pontos_final": finais.mean().round(1),
        "titulo_%": (100 * (posicao == 1).mean()).round(1),
        "rebaixado_%": (100 * (posicao > 16).mean()).round(1),
    })
    return tabela.sort_values("pontos_final", ascending=False)


def main() -> None:
    with sqlite3.connect("data/brasileirao.db") as con:
        jogos = pd.read_sql("SELECT * FROM jogos", con)
        serie_b = ler_serie_b(con)

    pontos, faltam, prob, forcas = preparar(jogos, serie_b=serie_b)
    print(f"{TEMPORADA}, a partir de {CORTE}: faltam {len(faltam)} jogos, {SIMULACOES} simulações\n")

    sorteio = np.random.default_rng(42)  # semente fixa: rodar de novo dá o mesmo resultado
    finais = pd.DataFrame(simular_uma_vez(pontos, faltam, prob, sorteio) for _ in range(SIMULACOES))
    print("Com a força dos times fixa (simular_uma_vez):")
    print(resumir(pontos, finais, sorteio).head(6).to_string())

    finais = simular_muitas(pontos, faltam, prob, sorteio, forcas=forcas)
    print("\nCom incerteza na força dos times:")
    print(resumir(pontos, finais, sorteio).to_string())


if __name__ == "__main__":
    main()
