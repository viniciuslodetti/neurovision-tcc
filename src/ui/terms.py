"""Termo de uso e privacidade (LGPD), mostrado no cadastro e no Perfil.

O texto descreve o que o sistema faz de fato. Se o sistema mudar (ex.: passar
a gravar vídeo ou enviar dados para fora deste computador), o termo precisa
mudar junto, e a data de UPDATED também.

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
- No banco de dados do computador onde o sistema roda. Não são enviados para
  servidores externos.
- Se você acessa pelo link público (endereço terminado em
  .trycloudflare.com), a página e o vídeo enviado passam, criptografados,
  pelo serviço de túnel da Cloudflare até esse computador. A Cloudflare só
  repassa o tráfego e não guarda o vídeo nem os seus dados.
- Para conectar a câmera, o navegador consulta um servidor público de conexão
  (STUN), que recebe apenas endereços de rede, nunca imagens nem dados.
- Ficam guardados até você excluir a sessão ou a conta.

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
