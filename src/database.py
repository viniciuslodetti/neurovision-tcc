import hashlib
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "neurovision.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuario (
    id_usuario       INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_usuario     TEXT NOT NULL,
    email_usuario    TEXT NOT NULL UNIQUE,
    senha_usuario    TEXT NOT NULL,          -- hash da senha, nunca a senha
    datacria_usuario TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessao (
    id_sessao     INTEGER PRIMARY KEY AUTOINCREMENT,
    id_usuario    INTEGER NOT NULL REFERENCES usuario (id_usuario),
    inicio_sessao TEXT NOT NULL,
    fim_sessao    TEXT NOT NULL,
    duracao_s     REAL          -- tempo monitorado depois da calibração;
                                -- NULL nas sessões salvas antes deste campo existir
);

CREATE TABLE IF NOT EXISTS evento (
    id_evento         INTEGER PRIMARY KEY AUTOINCREMENT,
    id_sessao         INTEGER NOT NULL REFERENCES sessao (id_sessao),
    tipo_evento       TEXT NOT NULL CHECK (tipo_evento IN ('blink', 'head', 'shoulder')),
    direcao_evento    TEXT NOT NULL,
    inicio_ms         REAL NOT NULL,         -- desde o começo do vídeo
    duracao_ms        REAL NOT NULL,
    amplitude_evento  REAL NOT NULL,         -- unidade depende do tipo (ver events.py)
    velocidade_evento REAL NOT NULL          -- pico; unidade depende do tipo
);
"""

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def connect(path=DB_PATH):
    Path(path).parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row      # linhas acessíveis pelo nome da coluna
    conn.execute("PRAGMA foreign_keys = ON")  # o SQLite só checa FK se pedir
    conn.executescript(SCHEMA)
    return conn


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}${digest.hex()}"


def create_user(conn, name, email, password):
    with conn:
        cursor = conn.execute(
            "INSERT INTO usuario (nome_usuario, email_usuario, senha_usuario, datacria_usuario)"
            " VALUES (?, ?, ?, ?)",
            (name, email.strip().lower(), hash_password(password),
             datetime.now().strftime(DATE_FORMAT)))
    return cursor.lastrowid


def check_login(conn, email, password):
    row = conn.execute("SELECT id_usuario, senha_usuario FROM usuario WHERE email_usuario = ?",
                       (email.strip().lower(),)).fetchone()
    if row is None:
        return None
    salt = row["senha_usuario"].split("$")[0]
    if secrets.compare_digest(hash_password(password, salt), row["senha_usuario"]):
        return row["id_usuario"]
    return None


def user_name(conn, user_id):
    row = conn.execute("SELECT nome_usuario FROM usuario WHERE id_usuario = ?",
                       (user_id,)).fetchone()
    return row["nome_usuario"] if row else None


def get_user(conn, user_id):
    """Nome, e-mail e data de criação (nunca a senha)."""
    return conn.execute("SELECT nome_usuario, email_usuario, datacria_usuario FROM usuario"
                        " WHERE id_usuario = ?", (user_id,)).fetchone()


def update_user(conn, user_id, name, email):
    """Troca nome e e-mail. E-mail já usado por outra conta levanta sqlite3.IntegrityError."""
    with conn:
        conn.execute("UPDATE usuario SET nome_usuario = ?, email_usuario = ? WHERE id_usuario = ?",
                     (name, email.strip().lower(), user_id))


def password_matches(conn, user_id, password):
    """True se password é a senha deste usuário."""
    row = conn.execute("SELECT senha_usuario FROM usuario WHERE id_usuario = ?",
                       (user_id,)).fetchone()
    if row is None:
        return False
    salt = row["senha_usuario"].split("$")[0]
    return secrets.compare_digest(hash_password(password, salt), row["senha_usuario"])


def change_password(conn, user_id, current, new):
    """Troca a senha só se a atual estiver certa. Devolve True se trocou."""
    if not password_matches(conn, user_id, current):
        return False
    with conn:
        conn.execute("UPDATE usuario SET senha_usuario = ? WHERE id_usuario = ?",
                     (hash_password(new), user_id))  # sal novo junto com a senha nova
    return True


def delete_user(conn, user_id, password):
    """Apaga a conta e TODOS os dados dela (sessões e eventos), se a senha estiver certa.

    É o direito de eliminação dos dados da LGPD (art. 18). Devolve True se apagou.
    """
    if not password_matches(conn, user_id, password):
        return False
    with conn:  # tudo ou nada
        # Na ordem das chaves estrangeiras: eventos, depois sessões, depois o usuário.
        conn.execute("DELETE FROM evento WHERE id_sessao IN"
                     " (SELECT id_sessao FROM sessao WHERE id_usuario = ?)", (user_id,))
        conn.execute("DELETE FROM sessao WHERE id_usuario = ?", (user_id,))
        conn.execute("DELETE FROM usuario WHERE id_usuario = ?", (user_id,))
    return True


def save_session(conn, user_id, start, end, duration_s, events):
    with conn:  # tudo ou nada: se um evento falhar, a sessão também some
        cursor = conn.execute(
            "INSERT INTO sessao (id_usuario, inicio_sessao, fim_sessao, duracao_s)"
            " VALUES (?, ?, ?, ?)",
            (user_id, start.strftime(DATE_FORMAT), end.strftime(DATE_FORMAT), duration_s))
        session_id = cursor.lastrowid
        conn.executemany(
            "INSERT INTO evento (id_sessao, tipo_evento, direcao_evento, inicio_ms,"
            " duracao_ms, amplitude_evento, velocidade_evento) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(session_id, e.kind, e.direction, e.timestamp_ms, e.duration_ms,
              e.amplitude, e.peak_velocity) for e in events])
    return session_id


def list_sessions(conn, user_id):
    return conn.execute(
        "SELECT s.id_sessao, s.inicio_sessao, s.fim_sessao, s.duracao_s,"
        " COUNT(e.id_evento) AS total_eventos"
        " FROM sessao s LEFT JOIN evento e ON e.id_sessao = s.id_sessao"
        " WHERE s.id_usuario = ?"
        " GROUP BY s.id_sessao ORDER BY s.inicio_sessao DESC, s.id_sessao DESC",
        (user_id,)).fetchall()


def list_events(conn, session_id):
    return conn.execute("SELECT * FROM evento WHERE id_sessao = ? ORDER BY inicio_ms",
                        (session_id,)).fetchall()


def user_events(conn, user_id):
    """Todos os eventos do usuário, cada um com a sessão e o início dela.

    Base do Dashboard, que agrupa por dia, sessão e tipo e exporta em CSV.
    """
    return conn.execute(
        "SELECT s.inicio_sessao, e.*"
        " FROM evento e JOIN sessao s ON s.id_sessao = e.id_sessao"
        " WHERE s.id_usuario = ? ORDER BY s.inicio_sessao, e.inicio_ms",
        (user_id,)).fetchall()


def delete_session(conn, user_id, session_id):
    """Apaga a sessão e os eventos dela. Só apaga se a sessão for deste usuário."""
    with conn:
        owner = conn.execute("SELECT id_usuario FROM sessao WHERE id_sessao = ?",
                             (session_id,)).fetchone()
        if owner is None or owner["id_usuario"] != user_id:
            return False
        # Eventos primeiro: a chave estrangeira não deixa apagar a sessão antes.
        conn.execute("DELETE FROM evento WHERE id_sessao = ?", (session_id,))
        conn.execute("DELETE FROM sessao WHERE id_sessao = ?", (session_id,))
    return True


if __name__ == "__main__":
    # Rodar este arquivo direto só cria o banco vazio, com as três tabelas.
    conn = connect()
    tables = [row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    print(f"Banco pronto em {DB_PATH}")
    print("Tabelas:", ", ".join(tables))
    conn.close()
