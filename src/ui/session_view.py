"""Mostra uma sessão: cartões, gráfico ao longo do tempo e tabela de movimentos.

Usado pela Nova Sessão (logo depois de processar) e pelo Histórico (ao abrir
uma sessão salva), para as duas telas mostrarem tudo do mesmo jeito.
"""
import streamlit as st

from events import Event
from ui import charts, stats

KIND_LABELS = {"blink": "Piscada", "head": "Cabeça", "shoulder": "Ombro"}
DIRECTION_LABELS = {
    "blink": {"left": "olho esquerdo", "right": "olho direito", "both": "os dois olhos"},
    "head": {"left": "esquerda", "right": "direita", "up": "cima", "down": "baixo",
             "tilt_left": "inclinou à esquerda", "tilt_right": "inclinou à direita"},
    "shoulder": {"left": "esquerdo", "right": "direito", "both": "os dois"},
}


def intensity(event):
    """Amplitude com a unidade de cada tipo (ver events.py)."""
    if event.kind == "blink":
        return f"fechou {event.amplitude * 100:.0f}%"
    if event.kind == "head":
        return f"{event.amplitude:.0f}°"
    return f"subiu {event.amplitude * 100:.0f}% da largura"


def event_from_row(row):
    """Linha da tabela evento do banco -> Event, o mesmo formato do núcleo."""
    return Event(kind=row["tipo_evento"], direction=row["direcao_evento"],
                 timestamp_ms=row["inicio_ms"], duration_ms=row["duracao_ms"],
                 amplitude=row["amplitude_evento"], peak_velocity=row["velocidade_evento"])


def count_events(events):
    """Contagem por tipo e direção, com zero nas direções que não aconteceram."""
    counts = {kind: dict.fromkeys(directions, 0) for kind, directions in DIRECTION_LABELS.items()}
    for event in events:
        counts[event.kind][event.direction] += 1
    return counts


def show_session(events, duration_s):
    """Cartões (piscadas, cabeça, ombros, tempo), gráfico e tabela de movimentos.

    duration_s é o tempo monitorado depois da calibração, ou None quando não
    se sabe (sessões salvas antes de o banco guardar a duração).
    """
    counts = count_events(events)
    cards = st.columns(4)
    for column, kind, title in zip(cards, ("blink", "head", "shoulder"),
                                   ("Piscadas", "Cabeça", "Ombros")):
        with column, st.container(border=True, key=f"card_{kind}"):
            st.metric(title, sum(counts[kind].values()))
            st.caption(" · ".join(f"{DIRECTION_LABELS[kind][d]} {n}"
                                  for d, n in counts[kind].items()))
    with cards[3], st.container(border=True, key="card_time"):
        if duration_s:
            st.metric("Tempo monitorado", stats.clock(duration_s))
            st.caption(f"{stats.number(len(events) / (duration_s / 60))} movimentos por minuto")
        else:
            st.metric("Tempo monitorado", "—")
            st.caption("não registrado nesta sessão")

    if not events:
        st.info("Nenhum movimento foi detectado nesta sessão.")
        return

    data, step = stats.timeline(events)
    with st.container(border=True, key="card_timeline"):
        st.markdown("**Movimentos ao longo da sessão**")
        st.altair_chart(charts.stacked_columns(data, f"Momento da sessão (blocos de {step} s)"),
                        theme=None, width="stretch")

    st.markdown("#### Movimentos detectados")
    st.dataframe([{"Momento": stats.clock(e.timestamp_ms / 1000),
                   "Tipo": KIND_LABELS[e.kind],
                   "Direção": DIRECTION_LABELS[e.kind][e.direction],
                   "Duração (ms)": round(e.duration_ms),
                   "Intensidade": intensity(e)} for e in events],
                 hide_index=True, width="stretch")
