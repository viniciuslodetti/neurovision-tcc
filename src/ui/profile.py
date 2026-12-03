"""Página Perfil: altera nome, e-mail e senha, mostra o termo (LGPD) e exclui a conta.

Duas colunas: à esquerda, quem é a pessoa (avatar) e a privacidade; à direita,
os formulários de dados e de senha.
"""
import html
import sqlite3
from datetime import datetime

import streamlit as st

import database
from ui import terms

# O botão de excluir a conta fica vermelho, para não ser confundido com os outros.
CSS = """<style>
.st-key-delete_account button { color: #B42318; border-color: #F4C7C3; }
.st-key-delete_account button:hover { color: #FFFFFF; background: #B42318; border-color: #B42318; }
</style>"""


def initials(name):
    """"Vinicius Lodetti Alves" -> "VA": primeira letra do primeiro e do último nome."""
    parts = name.split()
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def avatar(user, sessions):
    # Círculo com as iniciais, no lugar de uma foto (o banco não guarda fotos).
    since = datetime.strptime(user["datacria_usuario"], database.DATE_FORMAT).strftime("%d/%m/%Y")
    events = sum(s["total_eventos"] for s in sessions)
    stat = ("display:flex; flex-direction:column; align-items:center; gap:2px; flex:1;")
    st.html(f"""<div style="display:flex; flex-direction:column; align-items:center; gap:6px;
                        padding:8px 0 4px; text-align:center;">
        <div style="width:96px; height:96px; border-radius:50%; background:#E6DEFA;
                    color:#5B21D6; display:flex; align-items:center; justify-content:center;
                    font-size:2.2rem; font-weight:700; margin-bottom:6px;">
            {html.escape(initials(user["nome_usuario"]))}</div>
        <div style="font-weight:600; font-size:1.1rem; color:#1E1B2E;">
            {html.escape(user["nome_usuario"])}</div>
        <div style="font-size:0.9rem; color:#6B6880; word-break:break-all;">
            {html.escape(user["email_usuario"])}</div>
        <div style="font-size:0.8rem; color:#6B6880;">Conta criada em {since}</div>
        <div style="display:flex; width:100%; margin-top:14px; padding-top:14px;
                    border-top:1px solid #E2DDF0;">
            <div style="{stat}"><b style="font-size:1.2rem; color:#1E1B2E;">{len(sessions)}</b>
                <span style="font-size:0.8rem; color:#6B6880;">sessões</span></div>
            <div style="{stat}"><b style="font-size:1.2rem; color:#1E1B2E;">{events}</b>
                <span style="font-size:0.8rem; color:#6B6880;">movimentos</span></div>
        </div>
    </div>""")


def personal_data(conn, user_id, user):
    st.markdown("**Informações pessoais**")
    with st.form("profile_data", border=False):
        name_col, email_col = st.columns(2)
        name = name_col.text_input("Nome completo", value=user["nome_usuario"])
        email = email_col.text_input("E-mail", value=user["email_usuario"])
        submitted = st.form_submit_button("Atualizar dados", type="primary", key="save_profile")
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
        st.rerun()   # mostra o aviso e o nome novo no avatar


def password_form(conn, user_id):
    st.markdown("**Alterar senha**")
    # clear_on_submit: as senhas somem dos campos depois de enviar.
    with st.form("profile_password", border=False, clear_on_submit=True):
        current = st.text_input("Senha atual", type="password")
        new_col, confirm_col = st.columns(2)
        new = new_col.text_input("Nova senha", type="password", placeholder="Mín. 6 caracteres")
        confirm = confirm_col.text_input("Confirmar nova senha", type="password")
        submitted = st.form_submit_button("Alterar senha", type="primary", key="save_password")
    if submitted:
        if len(new) < 6:
            st.error("A nova senha precisa ter pelo menos 6 caracteres.")
        elif new != confirm:
            st.error("A nova senha e a confirmação não são iguais.")
        elif not database.change_password(conn, user_id, current, new):
            st.error("A senha atual está incorreta.")
        else:
            st.success("Senha alterada.")


@st.dialog("Excluir conta")
def confirm_delete_account():
    # Conexão aberta aqui dentro: a janela roda de novo sozinha a cada clique, em
    # outra thread, e o SQLite não deixa usar a conexão de outra thread.
    conn = database.connect()
    user_id = st.session_state.user_id
    sessions = database.list_sessions(conn, user_id)
    events = sum(s["total_eventos"] for s in sessions)
    st.warning(f"Isto apaga **definitivamente** a sua conta, as suas **{len(sessions)} "
               f"sessões** e os **{events} movimentos** registrados. Não dá para desfazer.",
               icon=":material/warning:")
    st.caption("Se quiser guardar uma cópia, baixe o PDF ou o CSV no Dashboard antes.")
    password = st.text_input("Digite sua senha para confirmar", type="password",
                             key="delete_password")
    if st.button("Excluir minha conta definitivamente", type="primary", width="stretch",
                 icon=":material/delete_forever:", key="delete_account_confirm"):
        if database.delete_user(conn, user_id, password):
            st.session_state.clear()  # sai da conta, como no "Sair"
            st.session_state.flash = "Sua conta e todos os seus dados foram excluídos."
            st.rerun()
        else:
            st.error("Senha incorreta.")


def privacy():
    st.markdown("**Privacidade e conta**")
    st.caption("Seus dados ficam só neste computador e a imagem da câmera não é gravada. "
               "Baixe tudo no Dashboard (PDF e CSV) ou exclua a conta quando quiser, "
               "conforme a LGPD.")
    if st.button("Ler o termo", icon=":material/description:",
                 width="stretch", key="profile_terms"):
        terms.show_terms()
    if st.button("Excluir minha conta", icon=":material/delete_forever:",
                 width="stretch", key="delete_account"):
        confirm_delete_account()


def show():
    st.html(CSS)
    st.title("Meu perfil")
    st.caption("Gerencie suas informações pessoais")
    if st.session_state.get("profile_flash"):
        st.success(st.session_state.pop("profile_flash"))

    conn = database.connect()
    user_id = st.session_state.user_id
    user = database.get_user(conn, user_id)

    left, right = st.columns([5, 9])
    with left:
        with st.container(border=True, key="card_profile_avatar"):
            avatar(user, database.list_sessions(conn, user_id))
        with st.container(border=True, key="card_profile_privacy"):
            privacy()
    with right:
        with st.container(border=True, key="card_profile_data"):
            personal_data(conn, user_id, user)
        with st.container(border=True, key="card_profile_password"):
            password_form(conn, user_id)
