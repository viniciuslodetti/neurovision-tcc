@echo off
rem Liga o NeuroVision neste computador e cria um endereco publico (HTTPS)
rem pelo Cloudflare Tunnel. O endereco aparece abaixo, terminando em
rem .trycloudflare.com, e muda cada vez que este arquivo e aberto.
rem Para desligar: feche esta janela e a janela "NeuroVision - app".
cd /d "%~dp0"

if not exist tools\cloudflared.exe (
    echo Falta o tools\cloudflared.exe. Veja o README, secao "Usar o seu computador como servidor".
    pause
    exit /b 1
)

start "NeuroVision - app" .venv\Scripts\python.exe -m streamlit run src\app.py --server.headless true --server.port 8501
echo Aguarde: o endereco publico aparece abaixo, num quadro, terminando em .trycloudflare.com
tools\cloudflared.exe tunnel --no-autoupdate --url http://localhost:8501
pause
