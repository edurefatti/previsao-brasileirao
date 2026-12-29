"""Teste da leitura da Série B. Uso: python -m pytest"""
from serie_b import extrair


def test_le_placares_e_troca_os_nomes():
    texto = """
|name_AVA=[[Avaí FC|Avaí]]
|name_OPE={{nowrap|[[Operário Ferroviário Esporte Clube|Operário Ferroviário]]}}
|match_AVA_OPE=2–1
|match_OPE_AVA=0-0
|match_AVA_AVA=—
"""
    assert extrair(texto) == [("Avai", "Operário Ferroviário", 2, 1),
                              ("Operário Ferroviário", "Avai", 0, 0)]
