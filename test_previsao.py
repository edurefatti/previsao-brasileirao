"""Testes da previsão e da atualização. Uso: python -m pytest"""
import pandas as pd
import pytest

import previsao
from atualizar import conferir

CABECALHO = "Season,Date,Home,Away,HG,AG\n"
JOGO = "2026,28/01/2026,X,Y,1,0\n"


def campeonato(temporada: int, times: list[str]) -> pd.DataFrame:
    # quem vem antes na lista sempre vence por 1 a 0
    linhas = [
        (temporada, f"{temporada}-05-01", m, v, int(times.index(m) < times.index(v)),
         int(times.index(m) > times.index(v)), "H" if times.index(m) < times.index(v) else "A")
        for m in times for v in times if m != v
    ]
    return pd.DataFrame(linhas, columns=["temporada", "data", "mandante", "visitante",
                                         "gols_mandante", "gols_visitante", "resultado"])


def test_troca_os_rebaixados_pelos_promovidos(monkeypatch):
    jogos = campeonato(2026, [f"T{i:02}" for i in range(20)])
    monkeypatch.setattr(previsao, "PROMOVIDOS", {2027: ["A", "B", "C", "D"]})
    assert previsao.temporada_a_prever(jogos) == 2027
    assert previsao.rebaixados(jogos, 2026) == ["T19", "T18", "T17", "T16"]
    assert previsao.participantes(jogos, 2027) == ["A", "B", "C", "D"] + [f"T{i:02}" for i in range(16)]


def test_avisa_quando_a_grafia_do_time_esta_diferente(monkeypatch):
    jogos = campeonato(2026, [f"T{i:02}" for i in range(20)])
    estreia = pd.DataFrame([(2027, "2027-01-27", "A-SP", "T00", 1, 0, "H")], columns=jogos.columns)
    monkeypatch.setattr(previsao, "PROMOVIDOS", {2027: ["A", "B", "C", "D"]})
    with pytest.raises(SystemExit, match="A-SP"):
        previsao.participantes(pd.concat([jogos, estreia]), 2027)


def test_recusa_arquivo_com_menos_jogos():
    completo = (CABECALHO + JOGO * 2).encode()
    assert conferir(completo, (CABECALHO + JOGO).encode()) == 1
    with pytest.raises(ValueError):
        conferir((CABECALHO + JOGO).encode(), completo)
    with pytest.raises(ValueError):
        conferir(b"<html>erro</html>", completo)
