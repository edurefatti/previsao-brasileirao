"""Prova final: o modelo escolhido em 2025 e 2026, anos que não usamos nas escolhas.

Compara com a referência e com as casas de apostas, que são um adversário muito
forte: elas sabem de lesões, escalações e contratações.

Uso: python avaliacao_final.py   (rode variaveis.py antes)
"""
import sqlite3

import numpy as np
import pandas as pd

from modelo import CLASSES, EXPERIMENTOS, notas, prever

ANOS = [2025, 2026]
ESCOLHIDO = "elo + saldo + mando"
ODDS = ["AvgCH", "AvgCD", "AvgCA"]  # média das casas no fechamento, no BRA.csv


def main() -> None:
    with sqlite3.connect("data/brasileirao.db") as con:
        tabela = pd.read_sql("SELECT * FROM variaveis", con)
    csv = pd.read_csv("data/BRA.csv", encoding="utf-8-sig")
    csv["data"] = pd.to_datetime(csv.Date, dayfirst=True).dt.strftime("%Y-%m-%d")
    csv = csv.rename(columns={"Home": "mandante", "Away": "visitante"})
    csv[["mandante", "visitante"]] = csv[["mandante", "visitante"]].apply(lambda c: c.str.strip())
    tabela = tabela.merge(csv[["data", "mandante", "visitante", *ODDS]], how="left",
                          on=["data", "mandante", "visitante"])

    treino = tabela[tabela.temporada < min(ANOS)]
    teste = tabela[tabela.temporada.isin(ANOS)].dropna(subset=ODDS)

    freq = treino.resultado.value_counts(normalize=True)[CLASSES].to_numpy()
    # uma odd de 2,00 equivale a 50%; dividimos pela soma para tirar a margem da casa
    casas = 1 / teste[ODDS].to_numpy(float)
    previsoes = {
        "referência": np.tile(freq, (len(teste), 1)),
        ESCOLHIDO: prever(treino, teste, EXPERIMENTOS[ESCOLHIDO]),
        "casas de apostas": casas / casas.sum(axis=1, keepdims=True),
    }

    print(f"Avaliação final em {len(teste)} jogos de {ANOS}\n")
    linhas = []
    for nome, prob in previsoes.items():
        acerto = np.mean(np.array(CLASSES)[prob.argmax(axis=1)] == teste.resultado)
        linhas.append((nome, *np.round(notas(prob, teste.resultado), 4), f"{acerto:.1%}"))
    print(pd.DataFrame(linhas, columns=["modelo", "log_loss", "brier", "acerto"]).to_string(index=False))


if __name__ == "__main__":
    main()
