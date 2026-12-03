"""Gera o relatório em PDF (biblioteca fpdf2): resumo, tipos e sessões do período."""
from datetime import datetime

from fpdf import FPDF
from fpdf.fonts import FontFace

PURPLE = (91, 33, 214)
INK = (30, 27, 46)
MUTED = (107, 104, 128)
HEADER = FontFace(emphasis="BOLD", fill_color=(237, 231, 252))


def latin(text):
    """As fontes padrão do PDF só têm os caracteres do latin-1 (acentos do
    português estão lá, o travessão não). Troca o que não couber."""
    text = str(text).replace("—", "-").replace("–", "-")
    return text.encode("latin-1", "replace").decode("latin-1")


def title(pdf, text):
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*INK)
    pdf.cell(0, 8, latin(text), new_x="LMARGIN", new_y="NEXT")


def table(pdf, rows, widths=None):
    """rows[0] é o cabeçalho."""
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*INK)
    with pdf.table(col_widths=widths, headings_style=HEADER, line_height=6,
                   text_align="CENTER") as pdf_table:
        for values in rows:
            row = pdf_table.row()
            for value in values:
                row.cell(latin(value))


def build(user_name, start, end, numbers, distribution, sessions):
    """numbers: stats.summary; distribution: stats.distribution; sessions: stats.session_table."""
    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*PURPLE)
    pdf.cell(0, 11, "NeuroVision", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(*INK)
    pdf.cell(0, 7, latin("Relatório de movimentos repetitivos"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 6, latin(f"{user_name}  |  Período: {start:%d/%m/%Y} a {end:%d/%m/%Y}  |  "
                         f"Gerado em {datetime.now():%d/%m/%Y %H:%M}"),
             new_x="LMARGIN", new_y="NEXT")

    title(pdf, "Resumo")
    table(pdf, [["Sessões", "Movimentos", "Média por sessão", "Tempo monitorado"],
                [numbers["sessions"], numbers["events"], numbers["mean_text"],
                 numbers["seconds_text"]]])
    if numbers["without_duration"]:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 6, latin(f"{numbers['without_duration']} sessão(ões) sem duração registrada "
                             "ficam fora do tempo monitorado."), new_x="LMARGIN", new_y="NEXT")

    title(pdf, "Movimentos por tipo")
    table(pdf, [["Tipo", "Movimentos", "Parte do total"]]
          + [[r.tipo, r.movimentos, r.rotulo.split(" ")[0]] for r in distribution.itertuples()])

    title(pdf, "Sessões")
    header = list(sessions[0].keys()) if sessions else ["Nº"]
    table(pdf, [header] + [list(row.values()) for row in sessions],
          widths=(12, 26, 18, 22, 26, 22))

    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(0, 5, latin("O NeuroVision não tem finalidade médica e não faz diagnóstico: "
                               "ele apenas conta movimentos observáveis, para a pessoa comparar "
                               "as próprias sessões ao longo do tempo."))
    return bytes(pdf.output())
