# NeuroVision

Trabalho de Conclusão de Curso de Ciência da Computação.

O NeuroVision usa a webcam, ou um vídeo gravado, para contar os movimentos
repetitivos da própria pessoa: **piscadas**, **movimentos rápidos da cabeça** e
**subidas dos ombros**. A ideia é a pessoa acompanhar esses números e comparar
as próprias sessões ao longo do tempo.

O sistema **não tem finalidade médica** e não faz nenhum diagnóstico. Ele só
conta movimentos que dá para ver.

## O que dá para fazer

- **Criar uma conta e entrar.** No cadastro, a pessoa lê e aceita o termo de
  uso e privacidade (LGPD).
- **Nova Sessão:** usar a webcam ao vivo ou enviar um vídeo. Nos primeiros
  5 segundos o sistema mede o "normal" da pessoa (por isso ela fica parada,
  olhando para a câmera) e depois conta os movimentos, mostrando os números na
  hora.
- **Dashboard:** resumo das sessões, com gráficos e filtro por período, e
  botões para baixar um relatório em **PDF** ou os dados em **CSV**.
- **Histórico:** todas as sessões salvas, com os detalhes de cada uma, e a
  opção de excluir uma sessão.
- **Perfil:** alterar nome, e-mail e senha, ler o termo e excluir a conta.

A imagem da câmera **não é gravada**. Ficam guardados só os movimentos
contados, num banco de dados dentro do próprio computador.

## Como instalar e rodar (num computador sem nada instalado)

Funciona no Windows 10 ou 11, com internet só durante a instalação. Depois de
instalado, o sistema roda sem internet.

### Passo 1: instalar os programas (uma vez só)

O sistema precisa de três programas: o **Python 3.11**, que roda o sistema; o
**Git**, que baixa o projeto; e o **VS Code**, onde você digita os comandos.

Abra o **PowerShell** (clique no menu Iniciar, digite *PowerShell* e abra) e
rode os três comandos, um de cada vez. Se aparecer uma pergunta, digite `Y` e
aperte Enter.

```
winget install -e --id Python.Python.3.11
winget install -e --id Git.Git
winget install -e --id Microsoft.VisualStudioCode
```

Se o `winget` não funcionar, baixe pelos sites: python.org (versão **3.11**;
no instalador, marque *Add python.exe to PATH*), git-scm.com e
code.visualstudio.com.

Quando terminar, **reinicie o computador**, para o Windows reconhecer os
programas novos.

### Passo 2: baixar o projeto e as bibliotecas (uma vez só)

1. Abra o **VS Code**.
2. No menu de cima, clique em *Terminal → New Terminal*. Um terminal abre na
   parte de baixo.
3. Rode os comandos abaixo, um de cada vez, esperando cada um terminar:

```
cd $HOME
git clone https://github.com/viniciuslodetti/neurovision-tcc.git
cd neurovision-tcc
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

O último comando instala tudo de que o sistema precisa (as bibliotecas estão
listadas no arquivo `requirements.txt`). Ele baixa uns 210 MB e leva alguns
minutos. No meio, pode aparecer um aviso `WARNING ... yanked version: 'av'`:
é esperado e não atrapalha.

4. No menu *File → Open Folder*, abra a pasta `neurovision-tcc`, que fica na
   pasta do seu usuário (`C:\Users\SEU_NOME\neurovision-tcc`).

### Passo 3: rodar o sistema (toda vez que for usar)

No terminal do VS Code, dentro da pasta do projeto:

```
.venv\Scripts\python.exe -m streamlit run src\app.py
```

O navegador abre sozinho em **http://localhost:8501**. Na primeira vez, crie
uma conta em *Cadastre-se*. Para fechar o sistema, clique no terminal e aperte
`Ctrl+C`.

Para usar de novo outro dia: abra o VS Code (ele lembra da pasta do projeto),
abra o terminal e rode só o comando do Passo 3.

## Se algo der errado

- **`winget`, `git` ou `py` não é reconhecido:** o programa não foi instalado
  ou o computador não foi reiniciado depois da instalação.
- **`No such file or directory` na instalação:** o projeto está numa pasta
  muito funda. Clone na pasta do usuário, como no Passo 2 (`cd $HOME`).
- **O Windows bloqueia um arquivo** (aviso do Smart App Control ou do
  antivírus): rode o mesmo comando de novo.
- **A câmera não abre:** clique em *Permitir* no aviso do navegador e feche
  outros programas que estejam usando a webcam (Teams, Zoom, câmera do
  Windows).
- **A página não abre:** confira se o terminal ainda está rodando o comando do
  Passo 3 e abra http://localhost:8501 no navegador.
