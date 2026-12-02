"""Página Dashboard: resumo das sessões num período, com gráficos e exportação.

Antes havia também uma página Relatórios, que repetia os cartões e os
gráficos daqui. Ela foi juntada a esta: o que só ela tinha (datas livres,
movimentos por tipo e exportação em PDF/CSV) agora fica aqui.
"""
from datetime import timedelta

import altair as alt
import pandas as pd
import streamlit as st

import database
import settings
from ui import charts, report_pdf, stats
from ui.session_view import DIRECTION_LABELS, KIND_LABELS, event_from_row, intensity

CUSTOM = "Personalizado"
PERIODS = {"Últimos 7 dias": 7, "Últimos 30 dias": 30, "Tudo": None, CUSTOM: None}

# O filtro divide a linha com os botões de baixar: opções mais estreitas, e, se
# mesmo assim não couber, os botões descem para a linha de baixo.
CSS = """<style>
.st-key-dashboard_period button { padding-left: 0.7rem; padding-right: 0.7rem; }
@media (min-width: 641px) {
    [data-testid="stColumn"]:has(.st-key-dashboard_period) { min-width: 390px; }
}
</style>"""


def choose_period(first_day):
    """Filtro de período. Devolve (início, fim), ou None enquanto falta a data final."""
    today = settings.now().date()  # "hoje" em Brasília, também no servidor
    period = st.segmented_control("Período", list(PERIODS), default="Últimos 7 dias",
                                  key="dashboard_period") or "Tudo"
    if period == CUSTOM:
        chosen = st.date_input("Datas", value=(first_day, today), max_value=today,
                               format="DD/MM/YYYY", key="dashboard_dates")
        if len(chosen) != 2:  # o calendário devolve uma data só até escolher a segunda
            st.info("Escolha também a data final do período.")
            return None
        return chosen
    days = PERIODS[period]
    return (today - timedelta(days=days - 1) if days else first_day), today


def summary_cards(numbers):
    """Os quatro cartões de resumo."""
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
    """Colunas de movimentos por minuto em cada sessão."""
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


def events_csv(rows):
    """Um movimento por linha. Separador ";" e vírgula decimal, como o Excel em
    português espera; utf-8 com BOM para os acentos abrirem certo."""
    data = pd.DataFrame([{
        "Sessão": r["id_sessao"],
        "Início da sessão": r["inicio_sessao"],
        "Momento na sessão (s)": round(r["inicio_ms"] / 1000, 2),
        "Tipo": KIND_LABELS[r["tipo_evento"]],
        "Direção": DIRECTION_LABELS[r["tipo_evento"]][r["direcao_evento"]],
        "Duração (ms)": round(r["duracao_ms"]),
        "Intensidade": intensity(event_from_row(r)),
    } for r in rows])
    return data.to_csv(sep=";", decimal=",", index=False).encode("utf-8-sig")


def export_buttons(conn, start, end, numbers, distribution, sessions_df, rows):
    """Botões para baixar o período escolhido em PDF (resumo) e CSV (cada movimento)."""
    pdf = report_pdf.build(database.user_name(conn, st.session_state.user_id), start, end,
                           {**numbers, "mean_text": stats.number(numbers["mean"]),
                            "seconds_text": stats.clock(numbers["seconds"])},
                           distribution, stats.session_table(sessions_df))
    name = f"neurovision_{start:%Y-%m-%d}_a_{end:%Y-%m-%d}"
    left, right = st.columns(2)
    left.download_button("Baixar PDF", pdf, file_name=f"{name}.pdf", mime="application/pdf",
                         type="primary", icon=":material/picture_as_pdf:", width="stretch",
                         key="export_pdf", help="Resumo, tipos de movimento e sessões do período.")
    right.download_button("Baixar CSV", events_csv(rows), file_name=f"{name}.csv",
                          mime="text/csv", icon=":material/table:", width="stretch",
                          key="export_csv", help="Um movimento por linha, para abrir no Excel.")


def show():
    st.title("Dashboard")
    st.caption("Resumo do seu acompanhamento no período escolhido")

    conn = database.connect()
    user_id = st.session_state.user_id
    all_sessions = stats.sessions_frame(database.list_sessions(conn, user_id))
    if all_sessions.empty:
        st.info("Você ainda não tem sessões salvas. Comece em **Nova Sessão**, pela câmera "
                "ao vivo ou enviando um vídeo.")
        return

    st.html(CSS)
    # Um filtro só, em cima de tudo: vale para os cartões, os gráficos e a exportação.
    filters, export = st.columns(2, vertical_alignment="bottom")
    with filters:
        period = choose_period(min(all_sessions["dia"]))
    if period is None:
        return
    start, end = period

    sessions_df = all_sessions[(all_sessions["dia"] >= start) & (all_sessions["dia"] <= end)]
    rows = [r for r in database.user_events(conn, user_id)
            if start <= pd.Timestamp(r["inicio_sessao"]).date() <= end]
    events_df = stats.events_frame(rows)
    numbers = stats.summary(sessions_df)

    summary_cards(numbers)
    if sessions_df.empty:
        st.info("Nenhuma sessão neste período.")
        return

    distribution = stats.distribution(events_df)
    with export:
        export_buttons(conn, start, end, numbers, distribution, sessions_df, rows)

    data, unit = stats.per_period_by_type(events_df, start, end)
    with st.container(border=True, key="card_period"):
        st.markdown(f"**Movimentos por {unit}**")
        st.altair_chart(charts.stacked_columns(
            data, "Dia" if unit == "dia" else "Semana (começando na segunda-feira)"),
            theme=None, width="stretch")
        st.caption("Soma dos movimentos de todas as sessões de cada "
                   f"{unit}, separada por tipo.")

    left, right = st.columns(2)
    with left, st.container(border=True, key="card_types"):
        st.markdown("**Distribuição dos movimentos**")
        st.altair_chart(charts.distribution_bars(distribution), theme=None, width="stretch")
    with right, st.container(border=True, key="card_rate"):
        rate_chart(sessions_df)
