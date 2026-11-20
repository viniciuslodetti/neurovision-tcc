"""Página Histórico: lista as sessões salvas, mostra os detalhes e exclui."""
from datetime import datetime

import streamlit as st

import database
from ui.session_view import event_from_row, show_session
from ui.stats import session_table, sessions_frame


def start_of(session):
    return datetime.strptime(session["inicio_sessao"], database.DATE_FORMAT)


@st.dialog("Excluir sessão")
def confirm_delete(session_id, label):
    st.write(f"Excluir a sessão de **{label}** e todos os movimentos dela? "
             "Isso não pode ser desfeito.")
    cancel, delete = st.columns(2)
    if cancel.button("Cancelar", width="stretch", key="cancel_delete"):
        st.rerun()
    if delete.button("Excluir", type="primary", width="stretch", key="confirm_delete"):
        database.delete_session(database.connect(), st.session_state.user_id, session_id)
        st.session_state.history_flash = "Sessão excluída."
        # A tabela ganha uma key nova, então volta sem nenhuma linha marcada.
        st.session_state.history_version = st.session_state.get("history_version", 0) + 1
        st.rerun()


def show():
    st.title("Histórico de sessões")
    st.caption("Todas as suas sessões salvas. Clique em uma linha para ver os detalhes.")
    if st.session_state.get("history_flash"):
        st.success(st.session_state.pop("history_flash"))

    conn = database.connect()
    sessions = database.list_sessions(conn, st.session_state.user_id)
    if not sessions:
        st.info("Você ainda não tem sessões salvas. Comece em **Nova Sessão**, pela câmera "
                "ao vivo ou enviando um vídeo.")
        return

    # on_select="rerun": clicar numa linha roda a página de novo, já sabendo qual
    # linha foi escolhida (table.selection.rows). A tabela tem a mesma ordem de sessions.
    table = st.dataframe(session_table(sessions_frame(sessions)), hide_index=True, width="stretch", on_select="rerun",
                         selection_mode="single-row",
                         key=f"history_table_{st.session_state.get('history_version', 0)}")
    if not table.selection.rows:
        return

    session = sessions[table.selection.rows[0]]
    start = start_of(session)
    label = start.strftime("%d/%m/%Y às %H:%M")
    title, action = st.columns([4, 1], vertical_alignment="bottom")
    title.subheader(f"Sessão nº {session['id_sessao']}: {label}")
    if action.button("Excluir sessão", icon=":material/delete:", width="stretch",
                     key="delete_session"):
        confirm_delete(session["id_sessao"], label)

    events = [event_from_row(row) for row in database.list_events(conn, session["id_sessao"])]
    show_session(events, session["duracao_s"])
