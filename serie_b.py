"""Baixa os placares da Série B na Wikipédia e grava a tabela `serie_b` no banco.

A Wikipédia mostra os 380 placares de cada ano, mas não as datas.
Fonte: páginas "<ano> Campeonato Brasileiro Série B" da Wikipédia em inglês (CC BY-SA).

Uso: python serie_b.py
"""
import json
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

API = "https://en.wikipedia.org/w/api.php"
ARQUIVO = Path("data/serie_b.csv")
PRIMEIRO_ANO = 2012
COLUNAS = ["temporada", "mandante", "visitante", "gols_mandante", "gols_visitante"]

# nome na Wikipédia -> nome no BRA.csv (os outros times ficam como estão)
NOMES = {
    "América Mineiro": "America MG", "Athletico Paranaense": "Athletico-PR",
    "Atlético Paranaense": "Athletico-PR", "Atlético Goianiense": "Atletico GO",
    "Atlético Mineiro": "Atletico-MG", "Avaí": "Avai", "Botafogo": "Botafogo RJ",
    "Red Bull Bragantino": "Bragantino", "Ceará": "Ceara", "Chapecoense": "Chapecoense-SC",
    "Criciúma": "Criciuma", "Cuiabá": "Cuiaba", "Goiás": "Goias", "Grêmio": "Gremio",
    "Náutico": "Nautico", "Paraná": "Parana", "Sport": "Sport Recife",
    "Vasco da Gama": "Vasco", "Vitória": "Vitoria",
}


def baixar(titulos: list[str]) -> dict[str, str]:
    """Devolve {título: texto da página}. Pede todas de uma vez, para não sobrecarregar o site."""
    parametros = {
        "action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
        "redirects": 1, "format": "json", "formatversion": 2, "titles": "|".join(titulos),
    }
    paginas: dict[str, str] = {}
    while True:
        pedido = urllib.request.Request(f"{API}?{urllib.parse.urlencode(parametros)}",
                                        headers={"User-Agent": "brasileirao-estudo/1.0"})
        for tentativa in range(4):
            try:
                with urllib.request.urlopen(pedido, timeout=60) as resposta:
                    dados = json.load(resposta)
                break
            except urllib.error.HTTPError as erro:
                if erro.code != 429 or tentativa == 3:
                    raise
                espera = 15 * (tentativa + 1)
                print(f"A Wikipédia pediu para esperar. Tento de novo em {espera} segundos...")
                time.sleep(espera)
        for pagina in dados["query"]["pages"]:
            if "revisions" in pagina:
                paginas[pagina["title"]] = pagina["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in dados:
            return paginas
        parametros.update(dados["continue"])


def extrair(texto: str) -> list[tuple[str, str, int, int]]:
    """Lê a tabela de resultados: (mandante, visitante, gols do mandante, gols do visitante)."""
    nomes = {}
    for sigla, valor in re.findall(r"\|\s*name_(\w+)\s*=\s*(.*)", texto):
        link = re.search(r"\[\[(?:[^\]|]*\|)?([^\]]+)\]\]", valor)
        nome = (link.group(1) if link else valor).strip()
        nomes[sigla] = NOMES.get(nome, nome)
    jogos = []
    for casa, fora, valor in re.findall(r"\|\s*match_([^_\s=]+)_([^_\s=]+)\s*=\s*([^|\n]*)", texto):
        placar = re.search(r"(\d+)\s*[–−-]\s*(\d+)", valor)
        if placar and casa in nomes and fora in nomes:
            jogos.append((nomes[casa], nomes[fora], int(placar[1]), int(placar[2])))
    return jogos


def gravar_do_csv() -> None:
    """Copia data/serie_b.csv para o banco, sem baixar nada."""
    if ARQUIVO.exists():
        with sqlite3.connect("data/brasileirao.db") as con:
            pd.read_csv(ARQUIVO).to_sql("serie_b", con, if_exists="replace", index=False)


def main() -> None:
    anos = range(PRIMEIRO_ANO, pd.Timestamp.now().year + 1)
    paginas = baixar([f"{ano} Campeonato Brasileiro Série B" for ano in anos])
    linhas = []
    for ano in anos:
        texto = next((t for titulo, t in paginas.items() if titulo.startswith(str(ano))), "")
        jogos = extrair(texto)
        aviso = "" if len(jogos) == 380 else "   <- incompleto (o normal é 380)"
        print(f"{ano}: {len(jogos)} jogos{aviso}")
        linhas += [(ano, *jogo) for jogo in jogos]

    tabela = pd.DataFrame(linhas, columns=COLUNAS)
    if tabela.empty:
        raise SystemExit("Nenhum jogo encontrado. O banco não foi alterado.")
    tabela.to_csv(ARQUIVO, index=False)
    gravar_do_csv()
    print(f"\n{len(tabela)} jogos da Série B gravados no banco e em data/serie_b.csv")


if __name__ == "__main__":
    main()
