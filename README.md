# Previsão do Brasileirão

**[Abrir o painel](https://previsao-do-brasileirao.streamlit.app)** (se ele estiver dormindo, clique no botão para acordar e espere um pouco)

Quem vai ser campeão? Quem vai cair? Este projeto estima as chances de cada resultado nos jogos da Série A e simula o campeonato inteiro milhares de vezes.

![Evolução das chances de título em 2024](imagens/painel.png)

## O que o painel mostra

- **Previsão:** chances de título e rebaixamento na temporada atual ou na próxima.
- **Evolução:** como as chances mudaram a cada rodada, de 2015 em diante.
- **Jogo a jogo:** chances de vitória, empate e derrota entre dois times.
- **Mando de campo:** quanto jogar em casa ajuda e quem mais depende disso.

## Resultado

Avaliação em 760 jogos de 2025 e 2026, que não foram usados para escolher o modelo:

| Modelo | Log loss | Brier | Acerto |
|---|---|---|---|
| Referência (mesmas chances para todo jogo) | 1,0432 | 0,6276 | 49,5% |
| **Modelo (Elo + saldo + mando)** | **1,0013** | **0,5995** | **51,6%** |
| Casas de apostas | 0,9791 | 0,5845 | 53,0% |

No log loss e no Brier, menor é melhor. As casas continuam na frente, o que é esperado: elas sabem de lesões, escalações e contratações, e o modelo só conhece placares.

## Comparação com outras fontes

**Título de 2027.** Previsão do modelo e odds do [OddsJet](https://www.oddsjet.com/en/brazil/serie-a/outright-winner/odds) em 28/12/2026, já sem a margem das casas:

| Time | Modelo | Casas de apostas |
|---|---|---|
| Flamengo | 38,0% | 26,8% |
| Palmeiras | 18,9% | 17,9% |
| Cruzeiro | 16,9% | 13,4% |
| Fluminense | 5,5% | 8,9% |
| Bahia | 3,8% | 6,2% |
| Santos | 3,3% | 4,2% |

A ordem é a mesma, mas o modelo confia mais no Flamengo.

**Rebaixamento de 2026.** Previsão refeita só com os jogos anteriores a cada publicação:

| Time | Modelo (14/09) | [UFMG](https://www.opinanews.com.br/noticia/quem-leva-e-quem-cai-veja-as-probabilidades-do-brasileirao-a-11-rodadas-do-fim) | Modelo (05/11) | [Opta](https://www.terra.com.br/esportes/futebol/opta-aponta-favoritos-ao-rebaixamento-no-brasileirao-veja-lista,a037ebb5648ceb544e0b4e5d7f8b627bim30myjx.html) |
|---|---|---|---|---|
| Remo | 93,0% | 84,6% | 99,9% | 99,8% |
| Internacional | 52,3% | 57,4% | 38,3% | 41,8% |
| Grêmio | 53,0% | 46,1% | 57,6% | 61,5% |
| Vasco | 38,5% | 39,3% | 2,6% | 1,4% |
| Corinthians | 16,8% | 14,6% | 53,4% | 45,0% |
| Botafogo | 1,6% | 7,0% | 7,6% | 2,5% |

Caíram Remo, Internacional, Botafogo e Chapecoense. Nenhum dos três modelos dava grande chance à queda do Botafogo.

## Como funciona

1. **Dados:** jogos da Série A desde 2012 e da Série B, guardados em SQLite.
2. **Variáveis:** nota de força (Elo), saldo de gols recente e desempenho em casa e fora. Todas usam só jogos anteriores à partida.
3. **Modelo:** uma regressão logística transforma as variáveis em chances de vitória, empate e derrota.
4. **Simulação:** os jogos que faltam são sorteados milhares de vezes (Monte Carlo). Aqui o modelo usa só o Elo, porque o saldo dos próximos meses ainda não existe. A força dos times varia em cada simulação, já que elencos mudam durante o ano.

## O que aprendi testando

- **Avaliar com cuidado muda a conclusão.** As ideias foram comparadas em anos anteriores, e 2025 e 2026 ficaram guardados para o final.
- **O Elo foi o maior avanço.** Na avaliação final, usá-lo sozinho foi tão bom quanto somar saldo e mando (0,9998 contra 1,0013).
- **Descanso entre jogos** não trouxe um ganho consistente e ficou de fora.
- **A Série B quase não ajuda** a prever quem acabou de subir: em 40 times, a pontuação nela teve pouca relação com a do ano seguinte.
- **Dar menos nota a clubes com pouca presença recente na Série A** melhorou a previsão de queda de 2015 a 2022 (erro de 0,432 para 0,422), mas não a de 2023 e 2024 (0,431 para 0,433). Ficou de fora.
- **A primeira simulação era confiante demais.** Entre 2015 e 2024, o favorito antes da estreia só foi campeão em 2 de 10 anos. Por isso incluí a incerteza na força dos times.

## Limites

- O modelo não conhece contratações, lesões, escalações nem outras competições.
- A nota de quem acabou de subir é a menos confiável.
- Faltam os dados da Série B de 2014 e 2015.
- Na simulação, empates em pontos são decididos por sorteio, e não por vitórias e saldo.

## Como rodar

```bash
pip install -r requirements.txt
python atualizar.py
python -m streamlit run painel.py
```

Outros comandos:

| Comando | O que faz |
|---|---|
| `python previsao.py` | Mostra a previsão no terminal |
| `python modelo.py` | Compara as variáveis testadas |
| `python avaliacao_final.py` | Refaz a tabela de resultados acima |
| `python consultas.py` | Analisa o mando de campo em SQL |
| `python -m pytest` | Roda os testes |

A cada ano, é preciso rodar `serie_b.py` e escrever os 4 promovidos em `previsao.py`.

## Ferramentas e fontes

Python, pandas, scikit-learn, SQLite, Streamlit, Altair e pytest.

- Série A: [football-data.co.uk](https://www.football-data.co.uk/brazil.php)
- Série B (`data/serie_b.csv`): páginas do Campeonato Brasileiro Série B na [Wikipédia em inglês](https://en.wikipedia.org/wiki/Campeonato_Brasileiro_S%C3%A9rie_B), sob a licença [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

Projeto de estudo, desenvolvido com apoio de IA (Claude) na programação e na revisão.
