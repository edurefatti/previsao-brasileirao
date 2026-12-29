"""Testes das variáveis. Uso: python -m pytest"""
import pandas as pd

from variaveis import calcular_elo, criar_variaveis, nova_nota


def exemplo() -> pd.DataFrame:
    # X joga três vezes: vence (3 pontos), empata (1) e joga de novo
    return pd.DataFrame(
        [
            (2020, "2020-01-01", "X", "Y", 2, 0, "H"),
            (2020, "2020-01-08", "Z", "X", 1, 1, "D"),
            (2020, "2020-01-15", "X", "Z", 0, 1, "A"),
            (2021, "2021-01-01", "X", "Y", 1, 0, "H"),
        ],
        columns=["temporada", "data", "mandante", "visitante",
                 "gols_mandante", "gols_visitante", "resultado"],
    )


def test_forma_e_a_media_dos_jogos_anteriores():
    v = criar_variaveis(exemplo())
    assert v.forma_mandante[2] == 2.0  # X: (3 + 1) / 2
    assert v.forma_visitante[2] == 1.0  # Z: um empate


def test_estreia_na_temporada_nao_tem_forma():
    v = criar_variaveis(exemplo())
    assert pd.isna(v.forma_mandante[0])
    assert pd.isna(v.forma_mandante[3])  # nova temporada, a forma zera


def test_resultado_do_jogo_nao_entra_na_propria_forma():
    jogos = exemplo()
    antes = criar_variaveis(jogos)
    jogos.loc[2, "resultado"] = "H"
    depois = criar_variaveis(jogos)
    assert antes.dif_forma[2] == depois.dif_forma[2]


def test_saldo_e_do_ponto_de_vista_de_cada_time():
    v = criar_variaveis(exemplo())
    # X fez 2 x 0 (saldo +2) e 1 x 1 (saldo 0): média +1
    assert v.saldo_mandante[2] == 1.0

    # Y perdeu de 2 x 0 como visitante, então o saldo dele tem que ser -2
    jogos = exemplo()
    jogos.loc[2, "visitante"] = "Y"
    assert criar_variaveis(jogos).saldo_visitante[2] == -2.0


def test_elo_usa_so_jogos_anteriores():
    jogos = exemplo()
    antes = criar_variaveis(jogos)
    assert antes.dif_elo[0] == 0  # os dois começam com a mesma nota
    jogos.loc[2, ["gols_mandante", "resultado"]] = [2, "H"]
    depois = criar_variaveis(jogos)
    assert antes.dif_elo[2] == depois.dif_elo[2]  # o próprio jogo não conta
    assert antes.dif_elo[3] != depois.dif_elo[3]  # mas o jogo seguinte já enxerga


def test_elo_o_que_um_ganha_o_outro_perde():
    _, notas = calcular_elo(exemplo())
    assert notas["X"] > notas["Y"]  # X venceu Y duas vezes
    assert abs(sum(notas.values()) - 3 * 1500) < 1e-9


def test_goleada_rende_mais_mas_nao_na_mesma_proporcao():
    ganho = [nova_nota(1500, 1500, gols, 0)[0] - 1500 for gols in (1, 2, 3, 7)]
    assert ganho == sorted(ganho)
    assert abs(ganho[2] - 2 * ganho[0]) < 1e-9  # 3 x 0 vale o dobro de 1 x 0
    assert abs(ganho[3] - 3 * ganho[0]) < 1e-9  # 7 x 0 vale só o triplo


def test_descanso_conta_os_dias_desde_o_ultimo_jogo():
    jogos = exemplo()
    jogos.loc[2, "data"] = "2020-01-12"  # X e Z jogaram no dia 8
    jogos.loc[2, "visitante"] = "Y"  # Y não joga desde o dia 1: 11 dias, limitado a 10
    v = criar_variaveis(jogos)
    assert v.dif_descanso[2] == 4 - 10
    assert pd.isna(v.dif_descanso[3])  # estreia na temporada


def test_serie_b_muda_a_nota_de_quem_sobe():
    jogos = exemplo()  # em 2021, X e Y jogam a Série A
    serie_b = pd.DataFrame([(2020, "Y", "W", 3, 0), (2020, "W", "Y", 0, 1)],
                           columns=["temporada", "mandante", "visitante", "gols_mandante", "gols_visitante"])
    sem, com = criar_variaveis(jogos), criar_variaveis(jogos, serie_b)
    assert com.elo_visitante[3] > sem.elo_visitante[3]  # Y venceu os dois jogos na Série B
    assert (com.dif_elo[:3] == sem.dif_elo[:3]).all()  # só vale para a temporada seguinte

    # a Série B do último ano só entra quando vamos prever o ano seguinte
    serie_b_2021 = serie_b.assign(temporada=2021)
    assert calcular_elo(jogos, serie_b_2021)[1] == calcular_elo(jogos)[1]
    assert calcular_elo(jogos, serie_b_2021, proxima=2022)[1]["Y"] > calcular_elo(jogos)[1]["Y"]
