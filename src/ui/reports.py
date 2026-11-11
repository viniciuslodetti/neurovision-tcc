"""Página Relatórios: escolhe um período, vê o resumo e exporta em PDF ou CSV."""
from datetime import date

import pandas as pd
import streamlit as st

import database
from ui import charts, report_pdf, stats
from ui.dashboard import rate_chart, summary_cards
from ui.session_view import DIRECTION_LABELS, KIND_LABELS, event_from_row, intensity


def events_csv(rows):
    """Um movimento por linha. Separador ";" e vírgula decimal, como o Excel em
    português espera; utf-8 com BOM para os acentos abrirem certo."""
    data = pd.DataFrame([{
        "Sessão": r["id_sessao"],
        "Início da sessão": r["inicio_sessao"],
        "Momento no vídeo (s)": round(r["inicio_ms"] / 1000, 2),
        "Tipo": KIND_LABELS[r["tipo_evento"]],
        "Direção": DIRECTION_LABELS[r["tipo_evento"]][r["direcao_evento"]],
        "Duração (ms)": round(r["duracao_ms"]),
        "Intensidade": intensity(event_from_row(r)),
    } for r in rows])
    return data.to_csv(sep=";", decimal=",", index=False).encode("utf-8-sig")


def show():
    st.title("Relatórios")
    st.caption("Escolha um período para ver o resumo e baixar o relatório.")

    conn = database.connect()
    user_id = st.session_state.user_id
    all_sessions = stats.sessions_frame(database.list_sessions(conn, user_id))
    if all_sessions.empty:
        st.info("Você ainda não tem sessões salvas. Processe um vídeo em Nova Sessão.")
        return

    today = date.today()
    period = st.date_input("Período", value=(min(all_sessions["dia"]), today),
                           max_value=today, format="DD/MM/YYYY", key="report_period")
    if len(period) != 2:   # o calendário devolve uma data só até escolher a segunda
        st.info("Escolha também a data final do período.")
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

    data, unit = stats.per_period_by_type(events_df, start, end)
    with st.container(border=True, key="card_report_period"):
        st.markdown(f"**Movimentos por {unit}**")
        st.altair_chart(charts.stacked_columns(
            data, "Dia" if unit == "dia" else "Semana (começando na segunda-feira)"),
            theme=None, width="stretch")

    distribution = stats.distribution(events_df)
    left, right = st.columns(2)
    with left, st.container(border=True, key="card_report_types"):
        st.markdown("**Distribuição dos movimentos**")
        st.altair_chart(charts.distribution_bars(distribution), theme=None, width="stretch")
    with right, st.container(border=True, key="card_report_rate"):
        rate_chart(sessions_df)

    st.markdown("#### Sessões do período")
    table_rows = stats.session_table(sessions_df)
    st.dataframe(table_rows, hide_index=True, width="stretch")

    user_name = database.user_name(conn, user_id)
    pdf = report_pdf.build(user_name, start, end,
                           {**numbers, "mean_text": stats.number(numbers["mean"]),
                            "seconds_text": stats.clock(numbers["seconds"])},
                           distribution, table_rows)
    name = f"neurovision_{start:%Y-%m-%d}_a_{end:%Y-%m-%d}"
    pdf_col, csv_col, _ = st.columns([1, 1, 2])
    pdf_col.download_button("Exportar PDF", pdf, file_name=f"{name}.pdf",
                            mime="application/pdf", type="primary",
                            icon=":material/picture_as_pdf:", width="stretch", key="export_pdf")
    csv_col.download_button("Exportar CSV", events_csv(rows), file_name=f"{name}.csv",
                            mime="text/csv", icon=":material/table:", width="stretch",
                            key="export_csv")
    st.caption("O PDF traz o resumo, os tipos e as sessões; o CSV traz cada movimento, "
               "para abrir no Excel. Para imprimir, abra o PDF e imprima por lá.")
