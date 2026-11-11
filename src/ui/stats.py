"""Contas das telas: agrupa sessões e movimentos por dia, por sessão e por tipo.

Tudo aqui só lê dados já salvos e devolve tabelas (pandas) prontas para os
gráficos e cartões. Nenhuma conta de visão computacional acontece aqui.
"""
from datetime import datetime, timedelta

import pandas as pd

import database
from ui.charts import KIND_NAMES, KIND_ORDER


def number(value, digits=1):
    """Número no formato brasileiro: 1234.5 -> "1.234,5"."""
    return f"{value:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def clock(seconds):
    """Segundos -> "mm:ss" (ou "h:mm:ss" a partir de 1 hora)."""
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    if hours:
        return f"{hours}:{rest // 60:02d}:{rest % 60:02d}"
    return f"{rest // 60:02d}:{rest % 60:02d}"


def sessions_frame(sessions):
    """Linhas de database.list_sessions -> tabela com início (data e hora) e dia."""
    df = pd.DataFrame([dict(s) for s in sessions],
                      columns=["id_sessao", "inicio_sessao", "fim_sessao", "duracao_s",
                               "total_eventos"])
    df["inicio"] = pd.to_datetime(df["inicio_sessao"], format=database.DATE_FORMAT)
    df["dia"] = df["inicio"].dt.date
    return df


def events_frame(rows):
    """Linhas de database.user_events -> tabela com sessão, dia e tipo (em português)."""
    return pd.DataFrame(
        [{"sessao": r["id_sessao"],
          "dia": datetime.strptime(r["inicio_sessao"], database.DATE_FORMAT).date(),
          "tipo": KIND_NAMES[r["tipo_evento"]]} for r in rows],
        columns=["sessao", "dia", "tipo"])


def summary(sessions_df):
    """Os quatro números dos cartões de resumo."""
    count = len(sessions_df)
    total = int(sessions_df["total_eventos"].sum())
    return {
        "sessions": count,
        "events": total,
        "mean": total / count if count else 0.0,
        "seconds": float(sessions_df["duracao_s"].sum()),   # soma ignora as sem duração
        "without_duration": int(sessions_df["duracao_s"].isna().sum()),
    }


def per_day_total(events_df, start, end):
    """Total de movimentos em cada dia de start a end, com zero nos dias sem sessão."""
    days = pd.date_range(start, end, freq="D")
    counts = events_df.groupby("dia").size()
    counts.index = pd.to_datetime(counts.index)
    data = counts.reindex(days, fill_value=0).rename("movimentos").rename_axis("dia").reset_index()
    data["data"] = data["dia"].dt.strftime("%d/%m/%Y")
    return data


def per_period_by_type(events_df, start, end):
    """Movimentos por dia (ou por semana, em períodos longos) e por tipo, com zeros.

    Devolve a tabela e o nome do agrupamento ("dia" ou "semana"). Acima de 31
    dias, uma coluna por dia ficaria fina demais para ler.
    """
    weekly = (end - start).days >= 31
    if weekly:
        # Cada dia vira a segunda-feira da sua semana.
        to_period = lambda d: d - timedelta(days=d.weekday())
        periods = pd.date_range(to_period(start), end, freq="W-MON").date
    else:
        to_period = lambda d: d
        periods = pd.date_range(start, end, freq="D").date
    grid = pd.MultiIndex.from_product([periods, KIND_ORDER], names=["periodo", "tipo"])
    data = (events_df.assign(periodo=events_df["dia"].map(to_period))
            .groupby(["periodo", "tipo"]).size().reindex(grid, fill_value=0)
            .rename("movimentos").reset_index())
    data["ordem"] = data["tipo"].map(KIND_ORDER.index)
    data["rotulo"] = pd.to_datetime(data["periodo"]).dt.strftime("%d/%m")
    return data, "semana" if weekly else "dia"


def rate_per_session(sessions_df):
    """Movimentos por minuto em cada sessão com duração conhecida, da mais antiga à mais nova.

    Comparar o total cru seria injusto: uma sessão de 20 minutos teria
    naturalmente mais movimentos do que uma de 1 minuto.
    """
    data = sessions_df[sessions_df["duracao_s"] > 0].sort_values("inicio").copy()
    data["por_minuto"] = data["total_eventos"] / (data["duracao_s"] / 60)
    data["sessao"] = "nº " + data["id_sessao"].astype(str)
    data["data"] = data["inicio"].dt.strftime("%d/%m/%Y %H:%M")
    data["taxa"] = data["por_minuto"].map(number)
    return data


def distribution(events_df):
    """Quantos movimentos de cada tipo, com a parte do total (ex.: "54,3% (190)").

    Uma casa decimal: com percentuais inteiros a soma às vezes dá 101%.
    """
    counts = events_df.groupby("tipo").size().reindex(KIND_ORDER, fill_value=0)
    total = counts.sum()
    data = counts.rename("movimentos").rename_axis("tipo").reset_index()
    data["rotulo"] = [f"{number(n / total * 100)}% ({n})" if total else "0"
                      for n in data["movimentos"]]
    return data


def timeline(events):
    """Movimentos ao longo de uma sessão, em blocos de tempo, por tipo.

    Blocos de 10 s em sessões de até 3 minutos e de 1 minuto nas maiores, para
    o gráfico ficar com uma quantidade razoável de colunas.
    """
    end_s = max(e.timestamp_ms for e in events) / 1000
    step = 10 if end_s <= 180 else 60
    bins = range(int(end_s // step) + 1)
    data = pd.DataFrame([{"bloco": int(e.timestamp_ms / 1000 // step), "tipo": KIND_NAMES[e.kind]}
                         for e in events])
    grid = pd.MultiIndex.from_product([bins, KIND_ORDER], names=["bloco", "tipo"])
    data = (data.groupby(["bloco", "tipo"]).size().reindex(grid, fill_value=0)
            .rename("movimentos").reset_index())
    data["ordem"] = data["tipo"].map(KIND_ORDER.index)
    data["rotulo"] = [clock(b * step) for b in data["bloco"]]
    return data, step


def session_table(sessions_df):
    """Linhas da tabela de sessões (Histórico e Relatórios)."""
    rows = []
    for s in sessions_df.itertuples():
        has_duration = pd.notna(s.duracao_s) and s.duracao_s > 0
        rows.append({
            "Nº": s.id_sessao,
            "Data": s.inicio.strftime("%d/%m/%Y"),
            "Início": s.inicio.strftime("%H:%M"),
            "Duração": clock(s.duracao_s) if has_duration else "—",
            "Movimentos": s.total_eventos,
            "Por minuto": number(s.total_eventos / (s.duracao_s / 60)) if has_duration else "—",
        })
    return rows
