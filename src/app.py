import streamlit as st

import database
from ui import auth, dashboard, history, new_session, profile, reports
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
    auth.show()
else:
    # Menu da barra lateral, na ordem do protótipo. Abre no Dashboard.
    pages = [
        st.Page(dashboard.show, title="Dashboard", icon=":material/home:",
                url_path="dashboard", default=True),
        st.Page(new_session.show, title="Nova Sessão", icon=":material/videocam:",
                url_path="nova-sessao"),
        st.Page(history.show, title="Histórico", icon=":material/history:",
                url_path="historico"),
        st.Page(reports.show, title="Relatórios", icon=":material/description:",
                url_path="relatorios"),
        st.Page(profile.show, title="Perfil", icon=":material/person:",
                url_path="perfil"),
    ]
    # icon_image: o que aparece com o menu fechado (fundo claro, por isso roxo).
    st.logo(svg_image("logo.svg"), size="large", icon_image=svg_image("icone.svg"))
    current = st.navigation(pages)
    with st.sidebar:
        first_name = database.user_name(database.connect(), st.session_state.user_id).split()[0]
        st.write(f"Olá, **{first_name}**")
        st.button("Sair", icon=":material/logout:", type="tertiary", on_click=logout,
                  key="logout")
    current.run()
