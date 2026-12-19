# Radar Viral

Encontra **canais pequenos do YouTube que estão crescendo fora do Brasil**. Grátis, roda no seu computador e usa só a API oficial do YouTube.

Feito por **cszim**.

## Instalar com IA (mais fácil)

Abra o Claude Code, o Codex, o Cursor ou outra IA que mexa no seu computador e mande:

```
Baixe https://github.com/cearensebruto02-web/radar-viral e instale para mim seguindo o arquivo AGENTS.md. Me peça autorização uma vez e depois faça tudo, inclusive criar a chave grátis do YouTube pelo navegador.
```

A IA mostra [o que vai fazer](AUTORIZACAO.md) e espera o seu **sim**. Depois instala, cria a chave e configura. Você só entra na sua conta do Google e aceita os termos. Se a sua IA não controla o navegador, ela abre um assistente que mostra onde clicar. **Nunca cole a chave no chat.**

## Instalar na mão (Windows)

1. Clique em **Code → Download ZIP** e extraia a pasta.
2. Dois cliques em **`Instalar.bat`**. Ele abre as páginas do Google uma por uma, diz onde clicar e salva a chave sozinho quando você copia.
3. Pronto: dois cliques no atalho **Radar Viral** que aparece na Área de Trabalho. Ele liga o programa e abre no navegador. Para desligar: **Configurar → Desligar o Radar**.

Não mude a pasta de lugar depois de instalar. Se mudar, abra o `Instalar.bat` de novo.

Se a chave não for salva sozinha, abra **`Colocar chave.bat`**, cole e aperte Enter.

## O que ele faz

- **Modo A, canais em crescimento:** vídeos muito acima da média do próprio canal.
- **Modo B, vídeos virais recentes:** muitas views por dia e por inscrito.
- **Modo C, nichos em ascensão:** temas que vários canais pequenos estão acertando ao mesmo tempo.
- **Nota de 0 a 100 explicada:** mostra de onde veio cada ponto e por que os outros foram reprovados.
- **Meu Radar:** acompanha canais e avisa quando um vídeo acelera ou perde força.
- **Exporta** em CSV, Excel, PDF e JSON.
- **Estúdio Viral IA (em teste):** o botão **Modelar vídeo** manda o pedido para a IA que você já usa (Antigravity, Claude, Codex, Gemini CLI, Cursor ou outra que rode comandos no computador). Se ela estiver esperando (`python estudio.py esperar`), começa sozinha; se não, o Radar abre o chat com o pedido escrito ou mostra o botão **Copiar pedido**. Ela escreve a sua versão e, quando o visual permite, faz o vídeo inteiro só com código, sem custo. Quando precisa de imagens ou de uma voz melhor, ela mostra no chat o caminho grátis.

## Limites

- O YouTube dá 10.000 unidades grátis por dia, o que rende umas 30 varreduras normais.
- Testado só no Windows.
- Ele mostra o que está dando certo para outros canais. Não garante views nem ganhos.
- Use para estudar temas e formatos, não para copiar ou repostar vídeos.

## Sua chave e seus dados

A chave fica só no arquivo `.env` e suas pesquisas ficam só na pasta `data`, as duas no seu computador. O `.gitignore` impede que elas subam para o GitHub. Não mande essas duas para ninguém.

Este projeto não tem ligação com o YouTube nem com o Google.
