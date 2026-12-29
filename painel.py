"""Painel do Brasileirão: previsão, cenários, evolução das chances, jogo a jogo e mando.

Uso: python -m streamlit run painel.py
"""
import sqlite3
import sys
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


@st.cache_resource(max_entries=1)
def esquecer_codigo_antigo(alterado_em: float) -> None:
    """Quando chega código novo do GitHub, o site continua com os módulos antigos na memória.

    Aqui eles saem da memória, e os imports logo abaixo leem os arquivos novos. O cache faz
    isso acontecer só uma vez para cada mudança.
    """
    for arquivo in Path(__file__).parent.glob("*.py"):
        if not arquivo.stem.startswith("test_"):
            sys.modules.pop(arquivo.stem, None)


CODIGO = max(arquivo.stat().st_mtime for arquivo in Path(__file__).parent.glob("*.py"))
esquecer_codigo_antigo(CODIGO)  # precisa vir antes dos imports do projeto

import atualizar
from evolucao import calcular_evolucao
from modelo import CLASSES, prever
from previsao import PROMOVIDOS, SIMULACOES, participantes, prever_temporada, temporada_a_prever
from variaveis import ELO_INICIAL, calcular_elo, ler_serie_b

BANCO = Path("data/brasileirao.db")
UM_DIA = 24 * 60 * 60  # em segundos
AZUL, CINZA, LARANJA = "#257de0", "#b8b8b8", "#f47230"
CORES = [AZUL, LARANJA, "#00b894", "#f2a600", "#ee7fac"]  # ordem testada para daltonismo
MAXIMO_DE_TIMES = len(CORES)

# nome no banco -> nome na tela (os outros times ficam como estão)
NA_TELA = {
    "America MG": "América-MG", "Atletico GO": "Atlético-GO", "Atletico-MG": "Atlético-MG",
    "Avai": "Avaí", "Botafogo RJ": "Botafogo", "Ceara": "Ceará", "Chapecoense-SC": "Chapecoense",
    "Criciuma": "Criciúma", "Cuiaba": "Cuiabá", "Flamengo RJ": "Flamengo", "Goias": "Goiás",
    "Gremio": "Grêmio", "Nautico": "Náutico", "Parana": "Paraná", "Sao Paulo": "São Paulo",
    "Sport Recife": "Sport", "Vitoria": "Vitória",
}


def nome(time: str) -> str:
    return NA_TELA.get(time, time)


# ---------- dados ----------
# O Streamlit roda o arquivo inteiro a cada clique. O cache guarda as contas
# demoradas; `versao` muda quando o banco ou o código muda, e aí elas são refeitas.

@st.cache_resource(ttl=UM_DIA / 2, show_spinner="Buscando os jogos mais recentes...")
def garantir_dados() -> bool:
    """Baixa os jogos se o banco não existe ou tem mais de um dia. Devolve se deu certo."""
    if BANCO.exists() and time.time() - BANCO.stat().st_mtime < UM_DIA:
        return True
    try:
        atualizar.main()
        return True
    except Exception as erro:  # site fora do ar, sem internet, arquivo com problema...
        print(f"Não consegui atualizar: {erro}")
        return False


@st.cache_data
def carregar_jogos(versao: float) -> pd.DataFrame:
    with sqlite3.connect(BANCO) as con:
        return pd.read_sql("SELECT * FROM jogos", con)


@st.cache_data
def carregar_serie_b(versao: float) -> pd.DataFrame | None:
    with sqlite3.connect(BANCO) as con:
        return ler_serie_b(con)


@st.cache_data(show_spinner="Simulando o campeonato...")
def carregar_previsao(versao: float):
    return prever_temporada(carregar_jogos(versao), carregar_serie_b(versao))


@st.cache_data(show_spinner="Simulando o seu cenário...", max_entries=50)
def carregar_cenario(versao: float, time: str, ajuste: int) -> pd.DataFrame:
    return prever_temporada(carregar_jogos(versao), carregar_serie_b(versao), {time: ajuste})[3]


@st.cache_data(show_spinner="Calculando a evolução rodada a rodada...")
def carregar_evolucao(versao: float, temporada: int) -> pd.DataFrame:
    return calcular_evolucao(carregar_jogos(versao), temporada, carregar_serie_b(versao))


@st.cache_data
def carregar_mando(versao: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """As duas análises do mando, feitas em SQL."""
    with sqlite3.connect(BANCO) as con:
        por_ano = pd.read_sql("""
            SELECT temporada, 100.0 * AVG(resultado = 'H') AS vitorias_mandante
            FROM jogos GROUP BY temporada ORDER BY temporada
        """, con)
        por_time = pd.read_sql("""
            WITH por_time AS (
                SELECT mandante AS time, 'casa' AS local,
                       CASE resultado WHEN 'H' THEN 3 WHEN 'D' THEN 1 ELSE 0 END AS pontos
                FROM jogos
                UNION ALL
                SELECT visitante, 'fora',
                       CASE resultado WHEN 'A' THEN 3 WHEN 'D' THEN 1 ELSE 0 END
                FROM jogos
            )
            SELECT time, COUNT(*) AS jogos,
                   AVG(CASE WHEN local = 'casa' THEN pontos END) AS casa,
                   AVG(CASE WHEN local = 'fora' THEN pontos END) AS fora
            FROM por_time GROUP BY time HAVING COUNT(*) >= 190
        """, con)
    por_time["diferenca"] = por_time.casa - por_time.fora
    por_time["time"] = por_time.time.map(nome)
    return por_ano, por_time.sort_values("diferenca", ascending=False)


@st.cache_data
def carregar_forcas(versao: float) -> tuple[dict[str, float], pd.DataFrame]:
    jogos = carregar_jogos(versao)
    antes, notas = calcular_elo(jogos, carregar_serie_b(versao), temporada_a_prever(jogos))
    return notas, jogos.assign(dif_elo=antes.elo_mandante - antes.elo_visitante)


# ---------- abas ----------

def aba_previsao(versao: float) -> None:
    temporada, ultimo, faltam, tabela = carregar_previsao(versao)
    st.subheader(f"Quem deve ganhar o Brasileirão {temporada}?")
    st.caption(f"Dados até {ultimo:%d/%m/%Y}. Faltam {faltam} jogos, simulados "
               f"{SIMULACOES:,} vezes.".replace(",", "."))

    for coluna, (time, linha) in zip(st.columns(3), tabela.nlargest(3, "titulo_%").iterrows()):
        coluna.metric(nome(time), f"{linha['titulo_%']:.0f}%", help="Chance de título")

    mostrar = tabela.rename_axis("time").reset_index()
    mostrar["time"] = mostrar.time.map(nome)
    barra = {"format": "%.1f%%", "min_value": 0, "max_value": 100}
    st.dataframe(
        mostrar, hide_index=True, width="stretch", height=740,
        column_config={
            "time": "Time",
            "pontos_hoje": "Pontos hoje",
            "pontos_final": st.column_config.NumberColumn("Pontos no fim (média)", format="%.1f"),
            "titulo_%": st.column_config.ProgressColumn("Título", **barra),
            "rebaixado_%": st.column_config.ProgressColumn("Rebaixamento", **barra),
        },
    )


def aba_cenario(versao: float) -> None:
    temporada, _, _, original = carregar_previsao(versao)
    notas, _ = carregar_forcas(versao)
    st.subheader("E se um time for mais forte ou mais fraco do que o modelo pensa?")
    st.caption("O modelo só conhece placares. Aqui você testa a sua opinião, como um elenco que "
               "perdeu jogadores, sem mudar a previsão original.")

    times = sorted(original.index, key=nome)
    padrao = times.index("Mirassol") if "Mirassol" in times else 0
    c1, c2 = st.columns(2)
    time = c1.selectbox("Time", times, index=padrao, format_func=nome)
    ajuste = c2.slider("Mudança na força (pontos de Elo)", -100, 100, 0, step=10, format="%+d")
    tabela = carregar_cenario(versao, time, ajuste) if ajuste else original

    antes, depois = original.loc[time], tabela.loc[time]
    medidas = [("Título", "titulo_%", "%", "normal"), ("Rebaixamento", "rebaixado_%", "%", "inverse"),
               ("Pontos no fim (média)", "pontos_final", "", "normal")]
    for coluna, (rotulo, campo, unidade, cor) in zip(st.columns(3), medidas):
        diferenca = f"{depois[campo] - antes[campo]:+.1f}".replace(".", ",") if ajuste else None
        coluna.metric(rotulo, f"{depois[campo]:.1f}{unidade}".replace(".", ","), diferenca, delta_color=cor)

    nota = notas.get(time, ELO_INICIAL)
    parecido = min((t for t in times if t != time), key=lambda t: abs(notas.get(t, ELO_INICIAL) - nota - ajuste))
    st.caption(f"Nota no modelo: {nota:.0f}. No seu cenário: {nota + ajuste:.0f}. "
               f"Time com a nota mais próxima: {nome(parecido)} ({notas.get(parecido, ELO_INICIAL):.0f}).")

    with st.expander(f"Ver o efeito nos 20 times em {temporada}"):
        campos = ["titulo_%", "rebaixado_%"]
        juntas = original[campos].join(tabela[campos], rsuffix="_cenario").rename_axis("time").reset_index()
        juntas["time"] = juntas.time.map(nome)
        numero = {"format": "%.1f%%"}
        st.dataframe(
            juntas[["time", "titulo_%", "titulo_%_cenario", "rebaixado_%", "rebaixado_%_cenario"]],
            hide_index=True, width="stretch", height=740,
            column_config={
                "time": "Time",
                "titulo_%": st.column_config.NumberColumn("Título (modelo)", **numero),
                "titulo_%_cenario": st.column_config.NumberColumn("Título (cenário)", **numero),
                "rebaixado_%": st.column_config.NumberColumn("Queda (modelo)", **numero),
                "rebaixado_%_cenario": st.column_config.NumberColumn("Queda (cenário)", **numero),
            },
        )


def cores_dos_times(times: list[str]) -> list[str]:
    """Cada time mantém a sua cor enquanto estiver na tela, mesmo se outro sair."""
    usadas = st.session_state.setdefault("cores", {})
    for time in list(usadas):
        if time not in times:
            del usadas[time]
    for time in times:
        if time not in usadas:
            usadas[time] = next(c for c in CORES if c not in usadas.values())
    return [usadas[t] for t in times]


def aba_evolucao(jogos: pd.DataFrame, versao: float) -> None:
    st.subheader("Como as chances mudaram ao longo do campeonato")
    contagem = jogos.temporada.value_counts()
    # precisa de alguns anos anteriores para o modelo aprender
    anos = [t for t in sorted(contagem.index, reverse=True)
            if t >= 2015 and (contagem[t] >= 379 or (t in PROMOVIDOS and contagem[t] >= 10))]
    c1, c2 = st.columns(2)
    temporada = c1.selectbox("Temporada", anos, index=anos.index(2024))
    tipo = c2.radio("Chance de", ["Título", "Rebaixamento"], horizontal=True)
    coluna = "titulo_%" if tipo == "Título" else "rebaixado_%"

    dados = carregar_evolucao(versao, int(temporada))
    dados = dados.assign(time=dados.time.map(nome), chance=dados[coluna])
    maiores = dados.groupby("time").chance.max().nlargest(MAXIMO_DE_TIMES).index.tolist()
    times = st.multiselect(f"Times (até {MAXIMO_DE_TIMES})", sorted(dados.time.unique()), maiores,
                           max_selections=MAXIMO_DE_TIMES, key=f"times_{temporada}_{tipo}")
    if not times:
        st.info("Escolha pelo menos um time.")
        return
    dados = dados[dados.time.isin(times)]

    cor = alt.Color("time:N", title=None, legend=alt.Legend(orient="top", symbolStrokeWidth=3),
                    scale=alt.Scale(domain=times, range=cores_dos_times(times)))
    base = alt.Chart(dados).encode(x=alt.X("rodada:Q", title="Rodada (aproximada)",
                                           scale=alt.Scale(nice=False),
                                           axis=alt.Axis(grid=False, tickMinStep=1)))
    perto = alt.selection_point(nearest=True, on="pointerover", fields=["rodada"], empty=False)
    linhas = base.mark_line(strokeWidth=2).encode(
        y=alt.Y("chance:Q", title=f"Chance de {tipo.lower()} (%)", scale=alt.Scale(domain=[0, 100])),
        color=cor)
    pontos = base.mark_circle(size=70).encode(
        y="chance:Q", color=cor, opacity=alt.condition(perto, alt.value(1), alt.value(0)))
    regua = (base.transform_pivot("time", value="chance", groupby=["rodada"])
             .mark_rule(color=CINZA)
             .encode(opacity=alt.condition(perto, alt.value(1), alt.value(0)),
                     tooltip=[alt.Tooltip("rodada:Q", title="Rodada")]
                     + [alt.Tooltip(f"{t}:Q", format=".1f", title=f"{t} (%)") for t in times])
             .add_params(perto))
    st.altair_chart((linhas + regua + pontos).properties(height=400), width="stretch")
    st.caption("Cada ponto usa só os jogos que já tinham acontecido até ali.")
    with st.expander("Ver os números"):
        st.dataframe(dados.pivot(index="rodada", columns="time", values="chance")[times],
                     width="stretch")


def aba_jogo(jogos: pd.DataFrame, versao: float) -> None:
    st.subheader("Qual é a chance de cada time em um jogo?")
    notas, treino = carregar_forcas(versao)
    times = sorted(participantes(jogos, temporada_a_prever(jogos)), key=nome)
    c1, c2 = st.columns(2)
    casa = c1.selectbox("Mandante", times, index=times.index("Flamengo RJ"), format_func=nome)
    fora = c2.selectbox("Visitante", times, index=times.index("Palmeiras"), format_func=nome)
    if casa == fora:
        st.info("Escolha dois times diferentes.")
        return

    elo_casa, elo_fora = notas.get(casa, ELO_INICIAL), notas.get(fora, ELO_INICIAL)
    jogo = pd.DataFrame({"dif_elo": [elo_casa - elo_fora]})
    chances = dict(zip(CLASSES, 100 * prever(treino, jogo, ["dif_elo"])[0]))
    rotulos = {"H": f"{nome(casa)} vence", "D": "Empate", "A": f"{nome(fora)} vence"}
    for coluna, classe in zip(st.columns(3), CLASSES):
        coluna.metric(rotulos[classe], f"{chances[classe]:.0f}%")

    barra = pd.DataFrame({"resultado": rotulos.values(), "chance": chances.values(), "ordem": range(3)})
    st.altair_chart(
        alt.Chart(barra).mark_bar(size=28, stroke="white", strokeWidth=2).encode(
            x=alt.X("chance:Q", title=None, axis=None, scale=alt.Scale(domain=[0, 100])),
            color=alt.Color("resultado:N", title=None, legend=alt.Legend(orient="bottom"),
                            scale=alt.Scale(domain=list(rotulos.values()), range=[AZUL, CINZA, LARANJA])),
            order="ordem:Q",
            tooltip=[alt.Tooltip("resultado:N", title="Resultado"),
                     alt.Tooltip("chance:Q", title="Chance (%)", format=".1f")],
        ).properties(height=90), width="stretch")
    st.caption(f"Nota de força (Elo): {nome(casa)} {elo_casa:.0f}, {nome(fora)} {elo_fora:.0f}. "
               "A vantagem de jogar em casa já está na conta. Troque os times de lado para comparar.")


def aba_mando(versao: float) -> None:
    por_ano, por_time = carregar_mando(versao)
    st.subheader("Jogar em casa ajuda quanto?")
    linha = alt.Chart(por_ano).encode(
        x=alt.X("temporada:O", title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("vitorias_mandante:Q", title="Vitórias do mandante (%)",
                scale=alt.Scale(domain=[0, 60])),
        tooltip=[alt.Tooltip("temporada:O", title="Temporada"),
                 alt.Tooltip("vitorias_mandante:Q", title="Vitórias do mandante (%)", format=".1f")])
    st.altair_chart((linha.mark_line(color=AZUL, strokeWidth=2) + linha.mark_circle(color=AZUL, size=70))
                    .properties(height=280), width="stretch")
    st.caption("O mandante venceu menos entre 2020 e 2022. Os jogos sem torcida são uma hipótese, "
               "mas não explicam 2022 sozinhos.")

    st.subheader("Quem depende mais de jogar em casa?")
    st.altair_chart(
        alt.Chart(por_time).mark_bar(color=AZUL, size=14, cornerRadiusEnd=4).encode(
            x=alt.X("diferenca:Q", title="Pontos por jogo a mais em casa do que fora"),
            y=alt.Y("time:N", title=None, sort=None),
            tooltip=[alt.Tooltip("time:N", title="Time"),
                     alt.Tooltip("casa:Q", title="Pontos por jogo em casa", format=".2f"),
                     alt.Tooltip("fora:Q", title="Pontos por jogo fora", format=".2f"),
                     alt.Tooltip("diferenca:Q", title="Diferença", format=".2f"),
                     alt.Tooltip("jogos:Q", title="Jogos")],
        ).properties(height=22 * len(por_time) + 50), width="stretch")
    st.caption("Só times com pelo menos 190 jogos na Série A desde 2012. Uma barra maior não quer "
               "dizer time melhor, e sim mais diferença entre casa e fora.")


def main() -> None:
    st.set_page_config(page_title="Previsão do Brasileirão", page_icon="⚽", layout="centered")
    st.title("Previsão do Brasileirão")
    atualizado = garantir_dados()
    if not BANCO.exists():
        st.error("Não consegui baixar os jogos. Tente de novo mais tarde.")
        return
    if not atualizado:
        st.warning("Não consegui buscar jogos novos agora. Mostrando os últimos que tenho.")

    versao = max(BANCO.stat().st_mtime, CODIGO)
    jogos = carregar_jogos(versao)
    previsao, cenario, evolucao, jogo, mando = st.tabs(
        ["Previsão", "E se?", "Evolução", "Jogo a jogo", "Mando de campo"])
    with previsao:
        aba_previsao(versao)
    with cenario:
        aba_cenario(versao)
    with evolucao:
        aba_evolucao(jogos, versao)
    with jogo:
        aba_jogo(jogos, versao)
    with mando:
        aba_mando(versao)

    with st.expander("Como funciona e quais são os limites"):
        st.markdown(
            "Cada time tem uma nota de força (Elo), que muda a cada jogo conforme o placar e o "
            "adversário. Um modelo transforma a diferença entre as notas em chances de vitória, "
            "empate e derrota, e o campeonato é simulado milhares de vezes.\n\n"
            "O modelo só conhece os placares das Séries A e B. Ele não sabe de reforços, lesões ou "
            "outras competições, e a nota de quem acabou de subir é a menos confiável.\n\n"
            "Dados: football-data.co.uk (Série A) e Wikipédia, CC BY-SA (Série B).")


main()
