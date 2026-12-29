"""Cria as variáveis do modelo e grava a tabela `variaveis` no banco.

Regra de ouro: cada variável só pode usar jogos ANTERIORES à partida.

Uso: python variaveis.py
"""
import math
import random
import sqlite3

import pandas as pd

JANELA = 10  # quantos jogos anteriores contam como "forma recente"

# Elo: a nota de força de cada time
ELO_INICIAL = 1500  # nota de quem aparece pela primeira vez
K = 15              # quanto a nota muda a cada jogo (maior = reage mais rápido)
ELO_SERIE_B = 1450  # nota de quem aparece pela primeira vez na Série B
VANTAGEM_CASA = 60  # pontos somados ao mandante na hora de calcular o esperado

DESCANSO_MAXIMO = 10  # acima disso, consideramos que o time já descansou tudo


def uma_linha_por_time(jogos: pd.DataFrame) -> pd.DataFrame:
    """Transforma cada jogo em duas linhas, como o UNION ALL da consulta SQL."""
    casa = pd.DataFrame({
        "jogo": jogos.index,
        "temporada": jogos.temporada,
        "data": jogos.data,
        "time": jogos.mandante,
        "local": "casa",
        "pontos": jogos.resultado.map({"H": 3, "D": 1, "A": 0}),
        "saldo": jogos.gols_mandante - jogos.gols_visitante,
    })
    fora = pd.DataFrame({
        "jogo": jogos.index,
        "temporada": jogos.temporada,
        "data": jogos.data,
        "time": jogos.visitante,
        "local": "fora",
        "pontos": jogos.resultado.map({"A": 3, "D": 1, "H": 0}),
        "saldo": jogos.gols_visitante - jogos.gols_mandante,
    })
    return pd.concat([casa, fora]).sort_values(["data", "jogo"]).reset_index(drop=True)


def media_recente(linhas: pd.DataFrame, coluna: str, grupo=("temporada", "time")) -> pd.Series:
    """Média de `coluna` nos últimos JANELA jogos do time, sem contar o atual.

    - groupby: separa cada time em cada temporada (a forma zera na virada do ano);
    - shift(1): empurra os valores uma linha para baixo, tirando o jogo atual;
    - rolling: média dos últimos JANELA jogos (ou dos que houver, no começo).

    Na estreia do time na temporada não há jogo anterior, então o valor é vazio.
    """
    return linhas.groupby(list(grupo))[coluna].transform(
        lambda s: s.shift(1).rolling(JANELA, min_periods=1).mean()
    )


def ler_serie_b(con: sqlite3.Connection) -> pd.DataFrame | None:
    """Lê a tabela de serie_b.py, só com os anos completos. Sem a tabela, devolve None."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'serie_b'").fetchone():
        return None
    tabela = pd.read_sql("SELECT * FROM serie_b", con)
    completa = tabela.groupby("temporada").mandante.transform("size") == 380
    return tabela[completa]


def peso_do_placar(saldo: int) -> float:
    """Goleada muda mais a nota: 1 gol de diferença vale 1, 2 gols valem 1,58 e 3 valem 2.

    O logaritmo faz cada gol a mais pesar menos: 7 x 0 não vale sete vezes 1 x 0.
    """
    return math.log2(max(abs(saldo), 1) + 1)


def nova_nota(mandante: float, visitante: float, gols_mandante: int,
              gols_visitante: int) -> tuple[float, float]:
    """Atualiza as duas notas depois de um jogo."""
    saldo = gols_mandante - gols_visitante
    resultado = 1 if saldo > 0 else 0.5 if saldo == 0 else 0
    esperado = 1 / (1 + 10 ** (-(mandante + VANTAGEM_CASA - visitante) / 400))
    mudanca = K * peso_do_placar(saldo) * (resultado - esperado)
    return mandante + mudanca, visitante - mudanca


def jogar_serie_b(notas: dict[str, float], jogos: pd.DataFrame, repeticoes: int = 10) -> None:
    """Atualiza `notas` com uma temporada da Série B.

    Quem caiu leva a nota da Série A, e é isso que liga as duas divisões. Como não
    temos as datas, embaralhamos a ordem dos jogos algumas vezes e tiramos a média.
    """
    inicio = {time: notas.get(time, ELO_SERIE_B) for time in sorted(set(jogos.mandante))}
    placares = list(zip(jogos.mandante, jogos.visitante, jogos.gols_mandante, jogos.gols_visitante))
    soma = dict.fromkeys(inicio, 0.0)
    sorteio = random.Random(42)
    for _ in range(repeticoes):
        atual = inicio.copy()
        sorteio.shuffle(placares)
        for m, v, gols_m, gols_v in placares:
            atual[m], atual[v] = nova_nota(atual[m], atual[v], gols_m, gols_v)
        for time in soma:
            soma[time] += atual[time]
    notas.update({time: total / repeticoes for time, total in soma.items()})


def calcular_elo(jogos: pd.DataFrame, serie_b: pd.DataFrame | None = None,
                 proxima: int | None = None) -> tuple[pd.DataFrame, dict[str, float]]:
    """Devolve as notas dos dois times ANTES de cada jogo e as notas finais.

    Depois de cada partida, o time ganha K * peso do placar * (resultado - esperado)
    pontos, e o adversário perde a mesma quantia. Vencer um time forte rende mais,
    porque o esperado era baixo, e golear também. A nota continua de uma temporada
    para a outra.

    Os jogos precisam estar em ordem de data (carregar.py já faz isso).

    serie_b: se vier, a Série B de cada ano entra na nota antes da temporada seguinte.
    proxima: temporada que vamos prever, para incluir a Série B do último ano.
    """
    por_ano = {} if serie_b is None else dict(list(serie_b.groupby("temporada")))
    notas: dict[str, float] = {}
    antes = []
    temporada = None
    for jogo in jogos.itertuples():
        if temporada is not None and jogo.temporada != temporada and temporada in por_ano:
            jogar_serie_b(notas, por_ano[temporada])
        temporada = jogo.temporada
        mandante = notas.get(jogo.mandante, ELO_INICIAL)
        visitante = notas.get(jogo.visitante, ELO_INICIAL)
        antes.append((mandante, visitante))  # guarda antes de ver o resultado

        notas[jogo.mandante], notas[jogo.visitante] = nova_nota(
            mandante, visitante, jogo.gols_mandante, jogo.gols_visitante)

    if proxima is not None and temporada is not None and proxima > temporada and temporada in por_ano:
        jogar_serie_b(notas, por_ano[temporada])

    tabela = pd.DataFrame(antes, columns=["elo_mandante", "elo_visitante"], index=jogos.index)
    return tabela, notas


def dias_de_descanso(linhas: pd.DataFrame) -> pd.Series:
    """Dias desde o jogo anterior do time na Série A, na mesma temporada."""
    datas = pd.to_datetime(linhas.data)
    dias = datas.groupby([linhas.temporada, linhas.time]).diff().dt.days
    return dias.clip(upper=DESCANSO_MAXIMO)


def criar_variaveis(jogos: pd.DataFrame, serie_b: pd.DataFrame | None = None) -> pd.DataFrame:
    linhas = uma_linha_por_time(jogos)
    linhas["forma"] = media_recente(linhas, "pontos")
    linhas["saldo_recente"] = media_recente(linhas, "saldo")
    linhas["saldo_no_local"] = media_recente(linhas, "saldo", ("temporada", "time", "local"))
    linhas["descanso"] = dias_de_descanso(linhas)

    # volta para uma linha por jogo, com a forma dos dois times lado a lado
    casa = linhas[linhas.local == "casa"].set_index("jogo")
    fora = linhas[linhas.local == "fora"].set_index("jogo")

    saida = jogos.copy()
    saida["forma_mandante"] = casa.forma
    saida["forma_visitante"] = fora.forma
    saida["dif_forma"] = saida.forma_mandante - saida.forma_visitante
    saida["saldo_mandante"] = casa.saldo_recente
    saida["saldo_visitante"] = fora.saldo_recente
    saida["dif_saldo"] = saida.saldo_mandante - saida.saldo_visitante
    saida["saldo_casa_mandante"] = casa.saldo_no_local
    saida["saldo_fora_visitante"] = fora.saldo_no_local
    saida["dif_descanso"] = casa.descanso - fora.descanso

    elo, _ = calcular_elo(jogos, serie_b)
    saida["elo_mandante"] = elo.elo_mandante
    saida["elo_visitante"] = elo.elo_visitante
    saida["dif_elo"] = saida.elo_mandante - saida.elo_visitante

    return saida


def main() -> None:
    with sqlite3.connect("data/brasileirao.db") as con:
        jogos = pd.read_sql("SELECT * FROM jogos", con)
        serie_b = ler_serie_b(con)
        tabela = criar_variaveis(jogos, serie_b)
        tabela.to_sql("variaveis", con, if_exists="replace", index=False)

    print(f"{len(tabela)} jogos gravados na tabela variaveis")
    print(f"Sem forma recente (estreias na temporada): {tabela.dif_forma.isna().sum()}")

    # A forma ajuda? Só olhamos até 2022, para não espiar os anos de avaliação.
    treino = tabela[tabela.temporada < 2023].dropna(subset=["dif_forma"])
    faixas = pd.cut(
        treino.dif_forma,
        [-3.01, -1, -0.3, 0.3, 1, 3],
        labels=["visitante muito melhor", "visitante melhor", "parecidos",
                "mandante melhor", "mandante muito melhor"],
    )
    resumo = pd.crosstab(faixas, treino.resultado, normalize="index")[["H", "D", "A"]]
    resumo = (100 * resumo).round(1)
    resumo["jogos"] = faixas.value_counts()
    print("\nResultado (%) conforme a diferença de forma, 2012 a 2022:")
    print(resumo.to_string())

    # ranking atual, só com os times da última temporada
    if serie_b is None:
        print("\nSem a Série B. Para incluir, rode: python serie_b.py")
    _, notas = calcular_elo(jogos, serie_b)
    atuais = jogos[jogos.temporada == jogos.temporada.max()].mandante.unique()
    ranking = pd.Series(notas)[atuais].sort_values(ascending=False).round().astype(int)
    print("\nOs 5 times com maior Elo hoje:")
    print(ranking.head(5).to_string())


if __name__ == "__main__":
    main()
