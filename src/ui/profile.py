"""Página Perfil: altera nome, e-mail e senha."""
import html
import sqlite3
from datetime import datetime

import streamlit as st

import database


def initials(name):
    """"Vinicius Lodetti Alves" -> "VA": primeira letra do primeiro e do último nome."""
    parts = name.split()
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def avatar(name, created):
    # Círculo com as iniciais, no lugar de uma foto (o banco não guarda fotos).
    since = datetime.strptime(created, database.DATE_FORMAT).strftime("%d/%m/%Y")
    st.html(f"""<div style="display:flex; flex-direction:column; align-items:center; gap:10px;
                        padding:12px 0;">
        <div style="width:112px; height:112px; border-radius:50%; background:#E6DEFA;
                    color:#5B21D6; display:flex; align-items:center; justify-content:center;
                    font-size:2.6rem; font-weight:700;">{html.escape(initials(name))}</div>
        <div style="font-weight:600; color:#1E1B2E; text-align:center;">{html.escape(name)}</div>
        <div style="font-size:0.85rem; color:#6B6880;">Conta criada em {since}</div>
    </div>""")


def personal_data(conn, user_id, user):
    st.markdown("**Informações pessoais**")
    with st.form("profile_data", border=False):
        name = st.text_input("Nome completo", value=user["nome_usuario"])
        email = st.text_input("E-mail", value=user["email_usuario"])
        submitted = st.form_submit_button("Atualizar dados", type="primary", width="stretch",
                                          key="save_profile")
    if submitted:
        if not name.strip() or "@" not in email:
            st.error("Preencha o nome e um e-mail válido.")
            return
        try:
            database.update_user(conn, user_id, name.strip(), email)
        except sqlite3.IntegrityError:
            st.error("Já existe outra conta com esse e-mail.")
            return
        st.session_state.profile_flash = "Dados atualizados."
        st.rerun()   # atualiza o "Olá, ..." da barra lateral


def password_form(conn, user_id):
    st.markdown("**Alterar senha**")
    # clear_on_submit: as senhas somem dos campos depois de enviar.
    with st.form("profile_password", border=False, clear_on_submit=True):
        current = st.text_input("Senha atual", type="password")
        new = st.text_input("Nova senha", type="password", placeholder="Mín. 6 caracteres")
        confirm = st.text_input("Confirmar nova senha", type="password")
        submitted = st.form_submit_button("Alterar senha", type="primary", width="stretch",
                                          key="save_password")
    if submitted:
        if len(new) < 6:
            st.error("A nova senha precisa ter pelo menos 6 caracteres.")
        elif new != confirm:
            st.error("A nova senha e a confirmação não são iguais.")
        elif not database.change_password(conn, user_id, current, new):
            st.error("A senha atual está incorreta.")
        else:
            st.success("Senha alterada.")


def show():
    st.title("Meu perfil")
    st.caption("Gerencie suas informações pessoais")
    if st.session_state.get("profile_flash"):
        st.success(st.session_state.pop("profile_flash"))

    conn = database.connect()
    user_id = st.session_state.user_id
    user = database.get_user(conn, user_id)

    data_col, password_col, avatar_col = st.columns([2, 2, 1])
    with data_col, st.container(border=True, key="card_profile_data"):
        personal_data(conn, user_id, user)
    with password_col, st.container(border=True, key="card_profile_password"):
        password_form(conn, user_id)
    with avatar_col:
        avatar(user["nome_usuario"], user["datacria_usuario"])
