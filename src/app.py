import streamlit as st

from ui import auth, dashboard, history, new_session, profile
from ui.images import svg_image

st.set_page_config(page_title="NeuroVision", page_icon="🧠", layout="wide")

# CSS que vale para todas as telas.
st.html("""<style>
[data-testid="InputInstructions"] { display: none; }  /* "Press Enter to submit" */
/* Cartões brancos: todo bloco com key começando por "card_". */
[class*="st-key-card_"] { background: #FFFFFF; }
</style>""")

st.session_state.setdefault("user_id", None)


def logout():
    st.session_state.clear()  # esquece o usuário e tudo o que estava na tela


if st.session_state.user_id is None:
    # Login/cadastro como a única página, com o menu escondido. Sem isto, ao
    # clicar em Sair o Streamlit continuava mostrando o menu da última página.
    # O CSS esconde a barra lateral, que ficava vazia (só o fundo roxo) depois
    # do Sair; ao entrar, este CSS deixa de existir e a barra volta.
    st.html("""<style>
    [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
    [data-testid="stExpandSidebarButton"] { display: none; }
    </style>""")
    # A tela de login responde também nos endereços das páginas internas: quem
    # aperta F5 no Histórico (o que desfaz o login) vê o login sem o aviso
    # "Page not found" e, ao entrar, continua no Histórico.
    login_pages = [st.Page(auth.show, title="NeuroVision", default=True)]
    login_pages += [st.Page(auth.show, title="NeuroVision", url_path=path)
                    for path in ("nova-sessao", "historico", "perfil")]
    st.navigation(login_pages, position="hidden").run()
else:
    # Menu da barra lateral, na ordem do protótipo. Abre no Dashboard.
    pages = [
        st.Page(dashboard.show, title="Dashboard", icon=":material/home:",
                url_path="dashboard", default=True),
        st.Page(new_session.show, title="Nova Sessão", icon=":material/videocam:",
                url_path="nova-sessao"),
        st.Page(history.show, title="Histórico", icon=":material/history:",
                url_path="historico"),
        st.Page(profile.show, title="Perfil", icon=":material/person:",
                url_path="perfil"),
    ]
    # Itens do menu maiores que o padrão do Streamlit (28 px de altura, texto
    # 14 px, ícone 16 px), e o "Sair" do mesmo tamanho.
    st.html("""<style>
    [data-testid="stSidebarNavLink"] { min-height: 2.75rem; padding: 0.5rem 0.75rem; gap: 0.75rem; }
    [data-testid="stSidebarNavLink"] p, .st-key-logout button p { font-size: 1.05rem; }
    [data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"],
    .st-key-logout [data-testid="stIconMaterial"] { font-size: 1.4rem; }
    .st-key-logout button { padding: 0.5rem 0.75rem; gap: 0.75rem; }
    </style>""")
    # icon_image: o que aparece com o menu fechado (fundo claro, por isso roxo).
    st.logo(svg_image("logo.svg"), size="large", icon_image=svg_image("icone.svg"))
    current = st.navigation(pages)
    with st.sidebar:
        st.button("Sair", icon=":material/logout:", type="tertiary", on_click=logout,
                  key="logout")
    current.run()
