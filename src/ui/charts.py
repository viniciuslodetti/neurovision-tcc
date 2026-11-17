"""Gráficos (Altair), com o mesmo estilo e as mesmas cores em todas as telas.

Cores por tipo de movimento: roxo da marca, laranja e verde-água. Validadas
para daltonismo (pior par ΔE 9,2, acima do mínimo de 8). O verde-água tem
pouco contraste com o fundo branco, por isso todo gráfico tem legenda ou
rótulo escrito, e os números também aparecem em tabela ou cartão.
"""
import altair as alt

KIND_ORDER = ["Piscadas", "Cabeça", "Ombros"]
KIND_NAMES = {"blink": "Piscadas", "head": "Cabeça", "shoulder": "Ombros"}
KIND_COLORS = ["#5B21D6", "#EB6834", "#1BAF7A"]
BRAND = "#5B21D6"      # um gráfico com uma série só usa a cor da marca

INK = "#1E1B2E"        # texto principal
MUTED = "#6B6880"      # eixos e rótulos
GRID = "#ECE9F3"       # linhas de grade: finas e bem claras
AXIS = "#D6D1E6"
SURFACE = "#FFFFFF"    # fundo dos cartões; também a "fresta" entre barras empilhadas
BAR_SIZE = 20          # barras finas (no máximo 24 px)


def kind_color(legend=True):
    """Cor pelo tipo de movimento: sempre a mesma cor para o mesmo tipo."""
    return alt.Color("tipo:N", scale=alt.Scale(domain=KIND_ORDER, range=KIND_COLORS),
                     legend=alt.Legend(title=None, orient="top", symbolType="circle")
                     if legend else None)


def kind_order():
    """Empilha sempre na mesma ordem: piscadas embaixo, depois cabeça, depois ombros."""
    return alt.Order("ordem:Q", sort="ascending")


def style(chart, height=260):
    return (chart.properties(height=height)
            .configure(background="transparent", font="Source Sans Pro, sans-serif")
            .configure_view(stroke=None)
            .configure_axis(gridColor=GRID, domainColor=AXIS, tickColor=AXIS,
                            labelColor=MUTED, titleColor=MUTED, labelFontSize=12,
                            titleFontSize=12, titleFontWeight="normal")
            .configure_legend(labelColor=INK, labelFontSize=12))


def stacked_columns(data, x_title, x_field="rotulo", height=260):
    """Colunas empilhadas por tipo. data: rotulo, tipo, ordem, movimentos (+ dica)."""
    # Com poucas colunas, largura fixa (fina). Com muitas (ex.: 30 dias), 70% do
    # espaço de cada uma, para não se encostarem numa tela estreita como a do celular.
    labels = list(dict.fromkeys(data[x_field]))  # na ordem, sem repetir
    many = len(labels) > 14
    bar = {"width": alt.RelativeBandSize(0.7)} if many else {"size": BAR_SIZE}
    # Com muitas colunas, só umas 8 datas no eixo (uma a cada step colunas):
    # todas juntas ficariam amontoadas e ilegíveis numa tela estreita.
    step = -(-len(labels) // 8)  # divisão arredondando para cima
    axis = alt.Axis(labelAngle=0, values=labels[::step]) if many else alt.Axis(labelAngle=0)
    chart = alt.Chart(data).mark_bar(stroke=SURFACE, **bar).encode(
        x=alt.X(f"{x_field}:O", sort=None, title=x_title, axis=axis),
        y=alt.Y("movimentos:Q", title="Movimentos", axis=alt.Axis(tickMinStep=1)),
        color=kind_color(),
        order=kind_order(),
        # Fresta branca só entre partes que existem: num período sem movimentos a
        # coluna tem altura zero e a borda viraria um risco branco sobre o eixo.
        strokeWidth=alt.condition(alt.datum.movimentos > 0, alt.value(2), alt.value(0)),
        tooltip=[alt.Tooltip(f"{x_field}:O", title=x_title), alt.Tooltip("tipo:N", title="Tipo"),
                 alt.Tooltip("movimentos:Q", title="Movimentos")],
    )
    return style(chart, height)


def single_columns(data, x_field, y_field, x_title, y_title, tooltip, height=260):
    """Colunas de uma série só (cor da marca), cantos de cima arredondados."""
    chart = alt.Chart(data).mark_bar(size=BAR_SIZE, color=BRAND, cornerRadiusTopLeft=4,
                                     cornerRadiusTopRight=4).encode(
        x=alt.X(f"{x_field}:O", sort=None, title=x_title, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{y_field}:Q", title=y_title),
        tooltip=tooltip,
    )
    return style(chart, height)


def distribution_bars(data, height=150):
    """Barras deitadas, uma por tipo, com a parte do total escrita na ponta.

    data: tipo, movimentos, rotulo (ex.: "54% (190)").
    """
    base = alt.Chart(data).encode(
        y=alt.Y("tipo:N", sort=KIND_ORDER, title=None, axis=alt.Axis(labelColor=INK)),
        x=alt.X("movimentos:Q", title=None, axis=None,
                scale=alt.Scale(domainMax=max(int(data["movimentos"].max() * 1.35), 1))),
        tooltip=[alt.Tooltip("tipo:N", title="Tipo"), alt.Tooltip("rotulo:N", title="Parte do total")],
    )
    bars = base.mark_bar(size=BAR_SIZE, cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
        color=kind_color(legend=False))
    labels = base.mark_text(align="left", dx=6, color=INK, fontSize=12).encode(text="rotulo:N")
    return style(bars + labels, height)
