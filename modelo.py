"""Primeiro modelo: regressão logística com as pistas de variaveis.py.

Uso: python modelo.py   (rode variaveis.py antes)
"""
import sqlite3

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

CLASSES = ["H", "D", "A"]  # mandante, empate, visitante

# Validação. Só na avaliação final troque para [2025, 2026].
AVALIAR = [2023, 2024]

# Cada linha é um modelo diferente: um nome e as pistas que ele recebe.
EXPERIMENTOS = {
    "só forma": ["dif_forma"],
    "só saldo": ["dif_saldo"],
    "forma + saldo": ["dif_forma", "dif_saldo"], 
    "saldo + mando": ["dif_saldo", "saldo_casa_mandante", "saldo_fora_visitante"],
    "só elo": ["dif_elo"],
    "elo + saldo + mando": ["dif_elo", "dif_saldo", "saldo_casa_mandante", "saldo_fora_visitante"],
    "tudo + descanso": ["dif_elo", "dif_saldo", "saldo_casa_mandante", "saldo_fora_visitante",
                        "dif_descanso"],
}


def notas(prob: np.ndarray, resultado: pd.Series) -> tuple[float, float]:
    """Devolve (log loss, Brier). Nos dois, menor é melhor."""
    real = np.array([[r == c for c in CLASSES] for r in resultado], dtype=float)
    log_loss = -np.mean(np.log(np.sum(real * prob, axis=1)))
    brier = np.mean(np.sum((real - prob) ** 2, axis=1))
    return log_loss, brier


def prever(treino: pd.DataFrame, teste: pd.DataFrame, pistas: list[str]) -> np.ndarray:
    """Aprende com `treino` e devolve as probabilidades (H, D, A) de `teste`."""
    # StandardScaler põe as pistas na mesma escala; a regressão aprende os pesos
    modelo = make_pipeline(StandardScaler(), LogisticRegression())
    # estreia na temporada não tem forma: 0 significa "nenhum dos dois está melhor"
    modelo.fit(treino[pistas].fillna(0), treino.resultado)
    prob = modelo.predict_proba(teste[pistas].fillna(0))
    # o sklearn devolve as colunas em ordem alfabética; aqui voltamos para H, D, A
    return prob[:, [list(modelo.classes_).index(c) for c in CLASSES]]


def main() -> None:
    with sqlite3.connect("data/brasileirao.db") as con:
        tabela = pd.read_sql("SELECT * FROM variaveis", con)

    treino = tabela[tabela.temporada < min(AVALIAR)]
    teste = tabela[tabela.temporada.isin(AVALIAR)]
    print(f"Treino: {len(treino)} jogos | Avaliação: {len(teste)} jogos, temporadas {AVALIAR}\n")

    # referência: as mesmas probabilidades para todos os jogos
    freq = treino.resultado.value_counts(normalize=True)[CLASSES].to_numpy()
    linhas = [("referência", *notas(np.tile(freq, (len(teste), 1)), teste.resultado))]

    previsoes = {}
    for nome, pistas in EXPERIMENTOS.items():
        previsoes[nome] = prever(treino, teste, pistas)
        linhas.append((nome, *notas(previsoes[nome], teste.resultado)))

    print(pd.DataFrame(linhas, columns=["modelo", "log_loss", "brier"]).round(4).to_string(index=False))

    nome = "elo + saldo + mando"
    exemplo = teste[["data", "mandante", "visitante", "resultado"]].tail(5).copy()
    exemplo[CLASSES] = (100 * previsoes[nome][-5:]).round(1)
    print(f"\nÚltimos 5 jogos, em %, segundo o modelo '{nome}':")
    print(exemplo.to_string(index=False))


if __name__ == "__main__":
    main()
