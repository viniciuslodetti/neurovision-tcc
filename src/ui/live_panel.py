"""Painel ao lado da imagem na Nova Sessão, igual na câmera ao vivo e no vídeo enviado.

Mostra o status, o tempo, a taxa, a contagem por tipo e os últimos movimentos.
Só mostra: não detecta nada (quem conta os movimentos é o núcleo, em monitor.py).
"""
import html

from ui.charts import KIND_COLORS, KIND_NAMES
from ui.session_view import DIRECTION_LABELS, KIND_LABELS
from ui.stats import clock, number

LAST_EVENTS = 4  # quantos movimentos aparecem em "Últimos movimentos"

COLORS = dict(zip(KIND_NAMES, KIND_COLORS))  # "blink" -> roxo, etc.

# Cores da etiqueta de status: (texto, fundo).
STATUS_COLORS = {"Monitorando": ("#0F6B4A", "#DDF5EA"), "Calibrando": ("#9A4A12", "#FDEBDD"),
                 "Erro": ("#B42318", "#FBE4E1")}
DEFAULT_COLORS = ("#5B21D6", "#E6DEFA")

CSS = """<style>
/* O painel ocupa a altura toda do cartão, e o que sobra fica entre as partes. */
.st-key-card_live [data-testid="stElementContainer"] { flex: 1 1 auto; }
.st-key-card_live [data-testid="stHtml"] { height: 100%; }
.live { display: flex; flex-direction: column; justify-content: space-between; gap: 14px;
        height: 100%; color: #1E1B2E; }
.live .status { display: inline-flex; align-items: center; gap: 8px; padding: 4px 12px;
                border-radius: 999px; font-weight: 600; font-size: 0.95rem; }
.live .status i { width: 8px; height: 8px; border-radius: 50%; background: currentColor; }
.live .hint { color: #6B6880; font-size: 0.875rem; margin-top: 8px; min-height: 2.6em; }
.live .total { font-size: 2.6rem; font-weight: 700; line-height: 1.1; }
.live .label { color: #6B6880; font-size: 0.875rem; }
.live .pair { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding-top: 14px;
              border-top: 1px solid #ECE9F3; }
.live .pair b { display: block; font-size: 1.25rem; }
.live .kind { display: grid; grid-template-columns: 76px 1fr 36px; align-items: center;
              gap: 10px; padding: 4px 0; font-size: 0.9rem; }
.live .kind b { text-align: right; }
.live .bar { height: 8px; border-radius: 4px; background: #ECE9F3; overflow: hidden; }
.live .bar i { display: block; height: 100%; border-radius: 4px; }
.live .last { padding-top: 14px; border-top: 1px solid #ECE9F3; }
.live .row { display: flex; align-items: center; gap: 8px; height: 26px; font-size: 0.875rem; }
.live .row i { width: 8px; height: 8px; border-radius: 50%; flex: none; }
.live .row .when { margin-left: auto; color: #6B6880; }
/* Telas menores: o vídeo fica mais baixo, então o painel fica compacto. */
@media (min-width: 641px) and (max-width: 1600px) {
    .live { gap: 8px; }
    .live .hint { margin-top: 6px; line-height: 1.35; }
    .live .sum { display: flex; align-items: baseline; gap: 10px; }
    .live .total { font-size: 1.9rem; }
    .live .pair, .live .last { padding-top: 8px; }
    .live .pair .label { font-size: 0.8rem; white-space: nowrap; }
    .live .kind { padding: 1px 0; }
    .live .row { height: 22px; }
    .live .row:nth-child(n+4) { display: none; }  /* só os 2 últimos movimentos */
}
@media (min-width: 641px) and (max-width: 1420px) {
    .live .last { display: none; }
}
</style>"""


def header(status, hint):
    color, background = STATUS_COLORS.get(status, DEFAULT_COLORS)
    return (f'<div><span class="status" style="color:{color}; background:{background}">'
            f'<i></i>{status}</span><div class="hint">{html.escape(hint)}</div></div>')


def show_message(slot, status, hint):
    """Só o status e o texto, sem números (antes de começar ou quando dá erro)."""
    slot.html(CSS + f'<div class="live">{header(status, hint)}</div>')


def show_numbers(slot, status, hint, events, seconds):
    """Painel completo. seconds é o tempo monitorado, depois da calibração."""
    total = len(events)
    rate = number(total / (seconds / 60)) if seconds > 0 else "—"

    kinds = ""
    for kind, name in KIND_NAMES.items():
        count = sum(event.kind == kind for event in events)
        share = 100 * count / total if total else 0
        kinds += (f'<div class="kind"><span>{name}</span><div class="bar">'
                  f'<i style="width:{share:.0f}%; background:{COLORS[kind]}"></i></div>'
                  f'<b>{count}</b></div>')

    last = [f'<div class="row"><i style="background:{COLORS[event.kind]}"></i>'
            f'<span>{KIND_LABELS[event.kind]}: {DIRECTION_LABELS[event.kind][event.direction]}</span>'
            f'<span class="when">{clock(event.timestamp_ms / 1000)}</span></div>'
            for event in reversed(events[-LAST_EVENTS:])]
    if not last:
        last = ['<div class="row label">Nenhum ainda</div>']
    # As linhas vazias guardam o lugar, para o painel não mudar de altura.
    last += ['<div class="row"></div>'] * (LAST_EVENTS - len(last))

    slot.html(CSS + f"""<div class="live">{header(status, hint)}
<div class="sum"><div class="total">{total}</div><div class="label">{"movimento detectado" if total == 1 else "movimentos detectados"}</div></div>
<div class="pair"><div><b>{clock(seconds)}</b><span class="label">tempo monitorado</span></div>
<div><b>{rate}</b><span class="label">por minuto</span></div></div>
<div>{kinds}</div>
<div class="last"><div class="label">Últimos movimentos</div>{"".join(last)}</div></div>""")
