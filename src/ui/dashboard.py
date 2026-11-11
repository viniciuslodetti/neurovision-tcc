"""Página Dashboard: resumo geral das sessões do usuário."""
from datetime import date, timedelta

import altair as alt
import streamlit as st

import database
from ui import charts, stats

PERIODS = {"Últimos 7 dias": 7, "Últimos 30 dias": 30, "Tudo": None}


def summary_cards(numbers):
    """Os quatro cartões de resumo (também usados nos Relatórios)."""
    cards = st.columns(4)
    values = [
        ("Sessões realizadas", str(numbers["sessions"]), "no período"),
        ("Movimentos registrados", str(numbers["events"]), "no período"),
        ("Média por sessão", stats.number(numbers["mean"]), "movimentos por sessão"),
        ("Tempo total monitorado", stats.clock(numbers["seconds"]),
         f"{numbers['without_duration']} sessão(ões) sem duração registrada"
         if numbers["without_duration"] else "depois da calibração"),
    ]
    for column, (label, value, note), key in zip(cards, values, ("s", "e", "m", "t")):
        with column, st.container(border=True, key=f"card_summary_{key}"):
            st.metric(label, value)
            st.caption(note)


def rate_chart(sessions_df):
    """Cartão com as colunas de movimentos por minuto em cada sessão."""
    data = stats.rate_per_session(sessions_df)
    st.markdown("**Movimentos por minuto em cada sessão**")
    if data.empty:
        st.caption("Nenhuma sessão com duração registrada neste período.")
        return
    tooltip = [alt.Tooltip("sessao:O", title="Sessão"), alt.Tooltip("data:N", title="Data"),
               alt.Tooltip("taxa:N", title="Por minuto")]
    st.altair_chart(charts.single_columns(data, "sessao", "por_minuto", "Sessão",
                                          "Movimentos por minuto", tooltip),
                    theme=None, width="stretch")
    st.caption("Por minuto, e não o total, para dar para comparar sessões de durações diferentes.")


def show():
    st.title("Dashboard")
    st.caption("Resumo geral do seu acompanhamento")

    conn = database.connect()
    sessions_df = stats.sessions_frame(database.list_sessions(conn, st.session_state.user_id))
    if sessions_df.empty:
        st.info("Você ainda não tem sessões salvas. Comece em **Nova Sessão** "
                "enviando um vídeo.")
        return
    events_df = stats.events_frame(database.user_events(conn, st.session_state.user_id))

    # Um filtro só, em cima de tudo: vale para os cartões e para os gráficos.
    period = st.segmented_control("Período", list(PERIODS), default="Últimos 7 dias",
                                  key="dashboard_period") or "Tudo"
    today = date.today()
    days = PERIODS[period]
    start = today - timedelta(days=days - 1) if days else min(sessions_df["dia"])
    sessions_df = sessions_df[sessions_df["dia"] >= start]
    events_df = events_df[events_df["dia"] >= start]

    summary_cards(stats.summary(sessions_df))
    if sessions_df.empty:
        st.info("Nenhuma sessão neste período.")
        return

    left, right = st.columns(2)
    with left, st.container(border=True, key="card_daily"):
        st.markdown("**Movimentos por dia**")
        st.altair_chart(charts.daily_line(stats.per_day_total(events_df, start, today)),
                        theme=None, width="stretch")
        st.caption("Soma dos movimentos de todas as sessões de cada dia.")
    with right, st.container(border=True, key="card_rate"):
        rate_chart(sessions_df)
