"""Configurações que mudam entre o seu computador e a versão online.

Cada uma vem de uma variável de ambiente ou, se não houver, do
.streamlit/secrets.toml (no Streamlit Cloud, a tela "Secrets" do app).
Senhas e chaves ficam só nesses lugares, nunca no código nem no git.

- DATABASE_URL: endereço do PostgreSQL. Sem ele, o sistema usa o SQLite local.

A câmera ao vivo online também precisa de um servidor TURN (ver README):
- Cloudflare: o streamlit-webrtc lê sozinho CLOUDFLARE_TURN_KEY_ID e
  CLOUDFLARE_TURN_KEY_API_TOKEN (não passa por aqui);
- ou qualquer TURN com usuário e senha fixos: TURN_URLS (separados por
  vírgula), TURN_USERNAME e TURN_CREDENTIAL (ver ui/camera.py).
"""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

# O servidor do Streamlit Cloud usa o horário UTC (3 h à frente de Brasília).
# Todas as datas do sistema saem daqui, no horário de Brasília.
TIMEZONE = ZoneInfo("America/Sao_Paulo")


def now():
    """Data e hora de agora em Brasília, em qualquer servidor."""
    return datetime.now(TIMEZONE).replace(tzinfo=None)


def online():
    """True na versão publicada (que usa o PostgreSQL); False no seu computador."""
    return bool(get("DATABASE_URL"))


def get(name):
    """O valor da configuração, ou None se ela não existir."""
    value = os.environ.get(name)
    if value:
        return value
    try:
        import streamlit as st
        return st.secrets.get(name) or None
    except Exception:  # sem secrets.toml, ou fora do Streamlit (ex.: main.py)
        return None
