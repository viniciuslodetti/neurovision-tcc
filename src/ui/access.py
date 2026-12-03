"""Descobre se a página foi aberta neste computador ou pelo link público.

Pelo link público (Cloudflare Tunnel, ver README) a imagem sai deste computador
pela internet, e o upload de uma internet de casa é pequeno. Por isso a prévia
do vídeo enviado e a imagem da câmera ficam mais leves para quem acessa de fora.
"""
import streamlit as st

LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]")


def remote_access():
    """True quando a página foi aberta pelo link público, e não pelo localhost."""
    headers = st.context.headers
    host = (headers.get("Host") or "").split(":")[0]
    # O túnel da Cloudflare acrescenta o Cf-Connecting-Ip em toda requisição.
    return "Cf-Connecting-Ip" in headers or host not in LOCAL_HOSTS
