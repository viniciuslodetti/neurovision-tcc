import base64
import sqlite3
from pathlib import Path

import streamlit as st

import database

st.set_page_config(page_title="NeuroVision", page_icon="🧠", layout="wide")

ASSETS = Path(__file__).resolve().parent / "assets"


def svg_image(name):
    """Lê um desenho de assets/ e devolve pronto para <img src="...">.

    Vai como imagem (data URI) porque o Streamlit remove <svg> escrito direto no HTML.
    """
    return "data:image/svg+xml;base64," + base64.b64encode((ASSETS / name).read_bytes()).decode()


BRAIN_IMG = svg_image("cerebro.svg")
SIGNUP_IMG = svg_image("cadastro.svg")

# O Streamlit não tem opção para tudo do visual. Este CSS só mexe nos blocos
# que receberam uma key (o Streamlit cria a classe .st-key-<key> para eles).
st.html("""<style>
[data-testid="InputInstructions"] { display: none; }  /* "Press Enter to submit" */

.st-key-auth_card {
    background: #FFFFFF;
    border-radius: 16px;
    box-shadow: 0 8px 32px rgba(46, 16, 120, 0.10);
    overflow: hidden;
    margin-top: 6vh;
    gap: 0;
}
.st-key-auth_form { padding: 40px 48px; }
.st-key-auth_form h2 { font-size: 1.6rem; }
/* links "Cadastre-se" / "Faça login" em roxo */
.st-key-go_signup strong, .st-key-go_login strong { color: #5B21D6; }

/* O fundo roxo fica na coluna inteira, para cobrir a altura toda do cartão
   mesmo quando o formulário (cadastro) é mais alto que o painel. */
.st-key-auth_card [data-testid="stColumn"]:has(.hero) {
    align-self: stretch;
    display: flex; flex-direction: column; justify-content: center;
    /* pontinhos claros por cima do degradê roxo */
    background:
        radial-gradient(rgba(183, 156, 255, 0.18) 1px, transparent 1px) 0 0 / 22px 22px,
        linear-gradient(160deg, #3A1A9E 0%, #1F0B63 55%, #12063D 100%);
}
.hero {
    min-height: 540px;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    text-align: center; padding: 40px 32px; color: #FFFFFF;
}
.hero img { width: 92px; height: 92px; margin-bottom: 20px; }
.hero h1 { color: #FFFFFF; font-size: 2.3rem; font-weight: 700; margin: 0 0 12px; padding: 0; }
.hero p { color: #D9CCFF; font-size: 1rem; line-height: 1.5; max-width: 300px; margin: 0; }

/* Cadastro: painel claro com a ilustração, no lugar do roxo. */
.st-key-auth_card [data-testid="stColumn"]:has(.signup-art) {
    align-self: stretch;
    display: flex; flex-direction: column; justify-content: center;
    background:
        radial-gradient(rgba(91, 33, 214, 0.07) 1px, transparent 1px) 0 0 / 22px 22px,
        #F6F3FD;
}
.signup-art { display: flex; justify-content: center; padding: 40px 32px; }
.signup-art img { width: 100%; max-width: 340px; }

@media (max-width: 640px) {
    .hero { min-height: 220px; }
    .signup-art { padding: 24px; }
    .signup-art img { max-width: 180px; }
    .st-key-auth_card { margin-top: 0; }
    .st-key-auth_form { padding: 28px 20px; }
}
</style>""")

if "user_id" not in st.session_state:
    st.session_state.user_id = None
    st.session_state.auth_page = "login"   # "login" ou "signup"
    st.session_state.flash = None          # aviso para mostrar na próxima tela

# Uma conexão por execução: o sqlite3 não aceita usar a mesma conexão em
# threads diferentes, e o Streamlit pode trocar de thread entre cliques.
conn = database.connect()


def go_to(page):
    st.session_state.auth_page = page


def hero():
    st.html(f"""<div class="hero"><img src="{BRAIN_IMG}" alt="">
        <h1>NeuroVision</h1>
        <p>Monitoramento de movimentos repetitivos com visão computacional</p>
    </div>""")


def signup_art():
    st.html(f'<div class="signup-art"><img src="{SIGNUP_IMG}" alt=""></div>')


def login_form():
    st.markdown("## Bem-vindo de volta!")
    st.caption("Faça login para acessar sua conta")
    if st.session_state.flash:
        st.success(st.session_state.flash)
        st.session_state.flash = None

    with st.form("login", border=False):
        email = st.text_input("E-mail", placeholder="seu@email.com")
        password = st.text_input("Senha", type="password", placeholder="Digite sua senha")
        submitted = st.form_submit_button("Entrar", type="primary", width="stretch",
                                          key="login_submit")
    if submitted:
        user_id = database.check_login(conn, email, password)
        if user_id is None:
            st.error("E-mail ou senha incorretos.")
        else:
            st.session_state.user_id = user_id
            st.rerun()  # roda de novo, agora já logado

    st.button("Não tem uma conta? **Cadastre-se**", type="tertiary", width="stretch",
              on_click=go_to, args=("signup",), key="go_signup")


def signup_form():
    st.markdown("## Criar uma nova conta")
    st.caption("Preencha os dados abaixo para se cadastrar")

    with st.form("signup", border=False):
        name = st.text_input("Nome completo", placeholder="Digite seu nome completo")
        email = st.text_input("E-mail", placeholder="seu@email.com")
        password = st.text_input("Senha", type="password", placeholder="Mín. 6 caracteres")
        confirm = st.text_input("Confirmar senha", type="password",
                                placeholder="Confirme sua senha")
        submitted = st.form_submit_button("Cadastrar", type="primary", width="stretch",
                                          key="signup_submit")
    if submitted:
        if not name.strip() or "@" not in email:
            st.error("Preencha o nome e um e-mail válido.")
        elif len(password) < 6:
            st.error("A senha precisa ter pelo menos 6 caracteres.")
        elif password != confirm:
            st.error("As senhas não são iguais.")
        else:
            try:
                database.create_user(conn, name.strip(), email, password)
                st.session_state.flash = "Conta criada. Agora é só entrar."
                go_to("login")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Já existe uma conta com esse e-mail.")

    st.button("Já tem uma conta? **Faça login**", type="tertiary", width="stretch",
              on_click=go_to, args=("login",), key="go_login")


def auth_page():
    # Cartão centralizado: painel à esquerda, formulário à direita.
    # Login usa o painel roxo; cadastro, o painel claro com a ilustração.
    is_login = st.session_state.auth_page == "login"
    _, middle, _ = st.columns([1, 3, 1])
    with middle, st.container(key="auth_card"):
        left, right = st.columns(2, gap=None, vertical_alignment="center")
        with left:
            if is_login:
                hero()
            else:
                signup_art()
        with right, st.container(key="auth_form"):
            if is_login:
                login_form()
            else:
                signup_form()


def main_page():
    with st.sidebar:
        st.write(f"Olá, **{database.user_name(conn, st.session_state.user_id)}**")
        if st.button("Sair"):
            st.session_state.user_id = None
            st.rerun()

    st.title("NeuroVision")
    st.info("Próximo passo: enviar um vídeo e contar os movimentos.")


if st.session_state.user_id is None:
    auth_page()
else:
    main_page()
