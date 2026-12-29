"""Modelo de referência: usa só a frequência histórica de cada resultado.

Qualquer modelo que você criar depois precisa ganhar destes números.
"""
import sqlite3

import numpy as np
import pandas as pd

CLASSES = ["H", "D", "A"]

# Validação: use estas temporadas enquanto compara ideias.
# Só na avaliação final, com o modelo já escolhido, troque para [2025, 2026].
AVALIAR = [2023, 2024]


def main() -> None:
    with sqlite3.connect("data/brasileirao.db") as con:
        jogos = pd.read_sql("SELECT * FROM jogos", con)

    # o treino só pode ter temporadas anteriores às avaliadas
    treino = jogos[jogos.temporada < min(AVALIAR)]
    teste = jogos[jogos.temporada.isin(AVALIAR)]

    prob = treino.resultado.value_counts(normalize=True).reindex(CLASSES, fill_value=0)
    real = pd.get_dummies(teste.resultado).reindex(columns=CLASSES, fill_value=False).to_numpy(float)
    p = prob.to_numpy()

    log_loss = -np.mean(np.log(np.clip(real @ p, 1e-15, 1)))
    brier = np.mean(np.sum((real - p) ** 2, axis=1))
    acerto = np.mean(teste.resultado == "H")

    print(f"Treino: {len(treino)} jogos | Avaliação: {len(teste)} jogos, temporadas {AVALIAR}")
    print("Probabilidades no treino:", prob.round(3).to_dict())
    print(f"Acerto apostando sempre no mandante: {acerto:.1%}")
    print(f"Log loss: {log_loss:.4f} (menor é melhor)")
    print(f"Brier:    {brier:.4f} (menor é melhor)")


if __name__ == "__main__":
    main()
