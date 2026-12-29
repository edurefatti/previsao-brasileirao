"""Lê o CSV do Brasileirão, confere os dados e grava a tabela `jogos` em SQLite.

Uso: python carregar.py data/BRA.csv
"""
import sqlite3
import sys

import pandas as pd

# nome no CSV -> nome no banco (se o seu arquivo usar outros nomes, ajuste aqui)
COLUNAS = {
    "Season": "temporada",
    "Date": "data",
    "Home": "mandante",
    "Away": "visitante",
    "HG": "gols_mandante",
    "AG": "gols_visitante",
}


def limpar(df: pd.DataFrame) -> pd.DataFrame:
    faltando = [c for c in COLUNAS if c not in df.columns]
    if faltando:
        raise ValueError(f"Colunas ausentes: {faltando}. Colunas do arquivo: {list(df.columns)}")

    jogos = df[list(COLUNAS)].rename(columns=COLUNAS)
    jogos["data"] = pd.to_datetime(jogos["data"], dayfirst=True)
    for col in ("mandante", "visitante"):
        jogos[col] = jogos[col].str.strip()

    jogos = jogos.dropna(subset=["gols_mandante", "gols_visitante"])
    jogos = jogos.astype({"gols_mandante": int, "gols_visitante": int})

    # H = vitória do mandante, D = empate, A = vitória do visitante
    jogos["resultado"] = "D"
    jogos.loc[jogos.gols_mandante > jogos.gols_visitante, "resultado"] = "H"
    jogos.loc[jogos.gols_mandante < jogos.gols_visitante, "resultado"] = "A"
    return jogos.sort_values("data").reset_index(drop=True)


def main(caminho: str) -> None:
    jogos = limpar(pd.read_csv(caminho, encoding="utf-8-sig"))

    print("Jogos por temporada:")
    print(jogos.groupby("temporada").size().to_string())
    print("\nTimes (procure o mesmo time com duas grafias):")
    print(sorted(set(jogos.mandante) | set(jogos.visitante)))

    with sqlite3.connect("data/brasileirao.db") as con:
        jogos.assign(data=jogos.data.dt.strftime("%Y-%m-%d")).to_sql(
            "jogos", con, if_exists="replace", index=False
        )
    print(f"\n{len(jogos)} jogos gravados em data/brasileirao.db")


if __name__ == "__main__":
    main(sys.argv[1])
