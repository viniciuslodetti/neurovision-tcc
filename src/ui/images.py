import base64
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def svg_image(name):
    """Lê um desenho de assets/ e devolve como data URI ("data:image/svg+xml;base64,...").

    É o formato que funciona tanto em <img src="..."> (o Streamlit remove <svg>
    escrito direto no HTML) quanto no st.logo (que não aceita o caminho de um .svg).
    """
    return "data:image/svg+xml;base64," + base64.b64encode((ASSETS / name).read_bytes()).decode()
