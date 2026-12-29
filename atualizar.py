"""Baixa os jogos mais recentes e refaz o banco e as variáveis.

Uso: python atualizar.py
"""
import io
import urllib.request
from pathlib import Path

import pandas as pd

import carregar
import serie_b
import variaveis

URL = "https://football-data.co.uk/new/BRA.csv"
ARQUIVO = Path("data/BRA.csv")


def conferir(novo: bytes, atual: bytes | None) -> int:
    """Confere o arquivo baixado antes de trocar o antigo. Devolve quantos jogos há a mais."""
    jogos_novos = len(carregar.limpar(pd.read_csv(io.BytesIO(novo), encoding="utf-8-sig")))
    if atual is None:
        return jogos_novos
    jogos_atuais = len(carregar.limpar(pd.read_csv(io.BytesIO(atual), encoding="utf-8-sig")))
    if jogos_novos < jogos_atuais:
        raise ValueError(f"O arquivo baixado tem {jogos_novos} jogos, menos que os {jogos_atuais} atuais.")
    return jogos_novos - jogos_atuais


def main() -> None:
    pedido = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(pedido, timeout=60) as resposta:
        novo = resposta.read()

    atual = ARQUIVO.read_bytes() if ARQUIVO.exists() else None
    a_mais = conferir(novo, atual)  # se algo estiver errado, para aqui e mantém o antigo
    ARQUIVO.parent.mkdir(exist_ok=True)
    ARQUIVO.write_bytes(novo)
    carregar.main(str(ARQUIVO))
    serie_b.gravar_do_csv()  # num computador novo, o banco ainda não tem a Série B
    variaveis.main()
    print(f"\nPronto: {a_mais} jogos novos desde a última atualização.")


if __name__ == "__main__":
    main()
