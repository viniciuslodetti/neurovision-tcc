"""Termo de uso e privacidade (LGPD), mostrado no cadastro e no Perfil.

O texto descreve o que o sistema faz de fato, online e instalado num
computador. Se o sistema mudar (ex.: passar a gravar vídeo, ou trocar de
hospedagem ou de banco), o termo precisa mudar junto, e a data de UPDATED também.

Para criar a conta é obrigatório aceitar o termo, então a data de criação da
conta (datacria_usuario) é também a data do aceite.
"""
import streamlit as st

UPDATED = "02/12/2026"

TERMS = f"""
*Versão de {UPDATED}*

#### O que é o NeuroVision
Um sistema acadêmico (Trabalho de Conclusão de Curso de Ciência da
Computação) que conta movimentos repetitivos (piscadas e movimentos da cabeça
e dos ombros) pela câmera ou por um vídeo, para você acompanhar as próprias
sessões ao longo do tempo. **Não tem finalidade médica e não faz diagnóstico.**

#### Quais dados são tratados
- **Cadastro:** nome, e-mail e senha. A senha é guardada só como *hash* (um
  código que não pode ser revertido), nunca a senha em si.
- **Sessões:** data e hora de início e fim, duração e os movimentos contados
  (tipo, direção, momento, duração e intensidade de cada um).
- **Imagem:** a câmera ou o vídeo enviado é analisado na hora, quadro a
  quadro. **A imagem não é gravada.** O vídeo enviado é apagado assim que a
  análise termina.

#### Dado sensível e consentimento
Como movimentos do corpo podem estar relacionados à saúde, os dados das
sessões são tratados como **dado pessoal sensível** (LGPD, art. 11). Por isso
o tratamento depende do seu **consentimento específico**, dado ao marcar a
caixa de aceite no cadastro.

#### Para que os dados são usados
Só para mostrar os seus resultados (Dashboard, Histórico e relatórios). Eles
não são usados para outro fim, não são compartilhados e não são vendidos.

#### Onde ficam e por quanto tempo
- **Versão online:** o sistema roda nos servidores do Streamlit Community
  Cloud, nos Estados Unidos, e os dados ficam num banco de dados PostgreSQL na
  nuvem. Por isso a imagem da câmera ou do vídeo é analisada fora do Brasil
  (transferência internacional, LGPD art. 33), só durante a análise e sem ser
  gravada.
- **Instalado num computador:** os dados ficam no banco de dados desse
  computador e não são enviados para servidores externos.
- Para conectar a câmera, servidores de conexão (STUN e TURN) podem repassar
  o vídeo, criptografado, até o sistema. Eles não guardam a imagem.
- Os dados não são compartilhados com essas empresas para nenhum outro fim e
  ficam guardados até você excluir a sessão ou a conta.

#### Seus direitos (LGPD, art. 18)
- **Acessar e levar seus dados:** Dashboard → *Baixar PDF* e *Baixar CSV*.
- **Corrigir seus dados:** Perfil → *Informações pessoais*.
- **Excluir uma sessão:** Histórico → selecione a sessão → *Excluir sessão*.
- **Excluir a conta e todos os dados / revogar o consentimento:**
  Perfil → *Excluir minha conta*. A exclusão é definitiva.

#### Segurança
A senha é protegida com *hash* e sal (PBKDF2), e cada usuário só tem acesso
aos próprios dados.

#### Idade
O NeuroVision é destinado a **maiores de 18 anos**. Ao aceitar este termo,
você confirma que tem 18 anos ou mais.

#### Responsável e contato
O responsável pelos dados (controlador) é **Vinicius Lodetti Alves**, autor
deste Trabalho de Conclusão de Curso. Para dúvidas ou pedidos sobre os seus
dados, escreva para **vini.lodetti@hotmail.com**.
"""


@st.dialog("Termo de uso e privacidade", width="large")
def show_terms():
    st.markdown(TERMS)
