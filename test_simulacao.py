"""Testes da simulação. Uso: python -m pytest"""
import numpy as np
import pandas as pd

from simulacao import preparar, simular_muitas, simular_uma_vez


def test_soma_os_pontos_dos_jogos_sorteados():
    atuais = {"X": 10, "Y": 5, "Z": 0}
    jogos = [("X", "Y"), ("Y", "Z"), ("Z", "X")]
    # chances de 100%: vitória do mandante, empate e vitória do visitante
    prob = np.array([[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]])
    finais = simular_uma_vez(atuais, jogos, prob, np.random.default_rng(0))
    assert finais == {"X": 16, "Y": 6, "Z": 1}
    assert atuais == {"X": 10, "Y": 5, "Z": 0}  # a tabela real não pode mudar


def test_sorteio_respeita_as_chances():
    jogos = [("X", "Y")] * 5000
    prob = np.tile([0.5, 0.3, 0.2], (5000, 1))
    finais = simular_uma_vez({"X": 0, "Y": 0}, jogos, prob, np.random.default_rng(0))
    # X espera 3 * 0,5 + 0,3 = 1,8 ponto por jogo
    assert abs(finais["X"] / 5000 - 1.8) < 0.1


def test_versao_rapida_faz_a_mesma_conta():
    atuais = {"X": 10, "Y": 5, "Z": 0}
    jogos = [("X", "Y"), ("Y", "Z"), ("Z", "X")]
    certeza = np.array([[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]])
    finais = simular_muitas(atuais, jogos, certeza, np.random.default_rng(0), vezes=3)
    assert finais.to_dict("records") == [{"X": 16, "Y": 6, "Z": 1}] * 3

    chances = np.tile([0.5, 0.3, 0.2], (3, 1))
    rapida = simular_muitas(atuais, jogos, chances, np.random.default_rng(0), vezes=20000).mean()
    # X joga uma em casa e uma fora: 10 + 1,8 + 0,9
    assert abs(rapida["X"] - 12.7) < 0.1


def test_so_faltam_os_jogos_depois_do_corte():
    jogos = pd.DataFrame(
        [
            (2019, "2019-05-01", "X", "Y", 1, 0, "H"), (2019, "2019-05-08", "Y", "X", 1, 1, "D"),
            (2019, "2019-05-15", "X", "Y", 0, 1, "A"),
            (2020, "2020-05-01", "X", "Y", 1, 0, "H"), (2020, "2020-05-08", "Y", "X", 1, 0, "H"),
        ],
        columns=["temporada", "data", "mandante", "visitante",
                 "gols_mandante", "gols_visitante", "resultado"],
    )
    pontos, faltam, prob, _ = preparar(jogos, 2020, "2020-05-05")
    assert pontos == {"X": 3, "Y": 0}  # o jogo do dia 8 ainda não aconteceu
    assert faltam == [("Y", "X")]
    assert abs(prob.sum() - 1) < 1e-9


def test_incerteza_espalha_os_resultados_sem_mudar_a_media():
    times = [f"T{i}" for i in range(6)]
    jogos = [(m, v) for m in times for v in times if m != v]
    # curva simples: quanto maior a diferença de Elo, maior a chance do mandante
    curva = pd.DataFrame({"H": [0.0, 0.375, 0.75], "D": [0.25] * 3, "A": [0.75, 0.375, 0.0]},
                         index=[-400.0, 0.0, 400.0])
    prob = np.tile([0.375, 0.25, 0.375], (len(jogos), 1))
    zero = {t: 0 for t in times}
    fixa = simular_muitas(zero, jogos, prob, np.random.default_rng(0), 5000)
    varia = simular_muitas(zero, jogos, prob, np.random.default_rng(0), 5000, ({}, curva))
    assert abs(fixa["T0"].mean() - varia["T0"].mean()) < 0.3
    assert varia["T0"].std() > fixa["T0"].std() + 0.3
