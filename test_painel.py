"""Abre o painel sem navegador e confere se nada quebra. Uso: python -m pytest"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import atualizar


@pytest.mark.skipif(not Path("data/brasileirao.db").exists(), reason="precisa do banco")
def test_painel_abre_sem_erro(monkeypatch):
    monkeypatch.setattr(atualizar, "main", lambda: None)  # o teste não usa a internet
    painel = AppTest.from_file("painel.py", default_timeout=120).run()
    assert not painel.exception
    assert [aba.label for aba in painel.tabs] == [
        "Previsão", "E se?", "Evolução", "Jogo a jogo", "Mando de campo"]
    painel.radio[0].set_value("Rebaixamento").run()
    assert not painel.exception

    # "E se?": um time mais fraco tem mais chance de cair
    def queda() -> float:
        medida = next(m for m in painel.metric if m.label == "Rebaixamento")
        return float(medida.value.rstrip("%").replace(",", "."))

    original = queda()
    painel.slider[0].set_value(-60).run()
    assert not painel.exception
    assert queda() > original
