# Radar Viral: instruções para a IA

Este arquivo é para assistentes de IA (Claude Code, Codex, Cursor e outros). Se a pessoa pediu para instalar, siga os passos abaixo. Ela pode ser leiga: fale simples, em português, e faça você mesmo tudo o que puder.

## O que é

Programa local (Python + SQLite, sem bibliotecas externas) que encontra canais pequenos do YouTube crescendo fora do Brasil. Abre no navegador em `http://localhost:8777`. Só a chave gratuita da YouTube Data API é obrigatória.

## Regras

- **Nunca peça a chave no chat.** Não mostre, não leia em voz alta e não imprima o conteúdo do `.env`.
- Nunca envie o `.env` nem a pasta `data/` para o GitHub ou para qualquer lugar.
- O login no Google, a senha, a verificação e o aceite dos termos são **da pessoa**. Espere ela dizer que terminou.
- Só instale programas que a pessoa autorizou.
- Use um único projeto no Google Cloud. Não crie vários para aumentar a cota.
- Só diga que está pronto depois que o teste da chave passar.

## Instalação

### 0. Pedir autorização uma vez

Mostre à pessoa o texto de [AUTORIZACAO.md](AUTORIZACAO.md) e espere o **sim** dela no chat. Depois do sim, faça os passos 1 a 7 em sequência, sem devolver uma lista de tarefas para ela e sem perguntar de novo o que ela já autorizou. Se algo sair da lista autorizada, pergunte antes. As permissões que o seu próprio aplicativo pedir continuam valendo.

### 1. Python

Precisa do Python 3.10 ou mais novo. Teste com `python --version` (ou `py -3 --version`). No Windows, se não houver:

```
winget install -e --id Python.Python.3.12 --source winget
```

Depois abra um terminal novo. No Mac e no Linux, use o instalador do sistema. O programa foi testado só no Windows.

### 2. Preparar

Na pasta do projeto:

```
python instalar.py
```

Ele cria o `.env` e o banco. A saída `2` significa que só falta a chave, o que é normal na primeira vez.

### 3. Chave do YouTube

**Não entregue estes passos para a pessoa fazer sozinha.** Escolha o primeiro caminho que funcionar.

**Caminho A: você controla um navegador.** Veja se tem ferramenta de navegador (no Claude Code, o navegador do aplicativo ou a extensão Claude in Chrome). Se tiver, conduza você mesmo:

1. Abra https://console.cloud.google.com/projectcreate. Se pedir login ou aceite de termos, diga "entre na sua conta nesta janela e me avise" e espere. Depois crie o projeto `radar-viral`. Se ele já existir, use o que existe.
2. Com esse projeto selecionado, abra https://console.cloud.google.com/apis/library/youtube.googleapis.com e clique em **Ativar**.
3. Abra https://console.cloud.google.com/apis/credentials → **Criar credenciais** → **Chave de API**. Em **Restrições de API**, marque só **YouTube Data API v3** e crie.
4. Deixe rodando em segundo plano:

```
python instalar.py --esperar-chave
```

5. Clique no botão de **copiar** ao lado da chave. O comando acima pega a chave copiada, salva, testa e limpa a área de transferência. Não digite a chave, não extraia o texto dela da página e não a repita no chat. Se a cópia não chegar ao computador, peça só este clique à pessoa.

As telas do Google mudam. Se um botão não estiver onde o guia diz, olhe a página e ache o equivalente. Se o Google pedir cobrança ou cartão, pare: não é necessário.

**Caminho B: você não controla um navegador.** Abra o assistente, que abre cada página na hora certa, diz onde clicar e salva a chave sozinho quando ela é copiada:

```
cmd /c start "" "Instalar.bat"
```

No Mac e no Linux, a pessoa roda `python3 instalar.py --guiado` no terminal.

**Reserva:** `Colocar chave.bat` (ou `python3 instalar.py --chave`), para colar a chave à mão.

### 4. Testar

```
python instalar.py --testar
```

Saída `0` = funcionando.

### 5. Estúdio

```
python instalar.py --ia SEU_NOME
```

Troque `SEU_NOME` por **quem você é**: `claude` se você é o Claude, `codex` se é o Codex, `antigravity` se está no Antigravity, `gemini` se é o Gemini CLI. O botão **Modelar vídeo** abre sempre a IA que instalou o Radar, mesmo que existam outras no computador. Se você é outra IA (Cursor, Windsurf, Copilot...), use `outra`: com o passo 7 rodando, o clique chega a você do mesmo jeito.

Depois instale o FFmpeg, que monta os vídeos (se já existir, o comando só confirma):

```
python instalar.py --ffmpeg
```

No Mac e no Linux, use o instalador do sistema.

### 6. Abrir

```
python server.py --fundo
```

O Radar liga **sem janela**, responde o endereço (normalmente `http://localhost:8777`) e abre no navegador. Ele continua ligado depois que você terminar. Se a sua ferramenta roda comandos em uma área isolada (sandbox), rode este fora dela, senão o Radar desliga junto. **Confira de novo depois de uns 10 segundos** se o endereço ainda responde. Se não responder, peça para a pessoa dar dois cliques no atalho.

O atalho **Radar Viral** é criado na Área de Trabalho quando a chave passa no teste. Se não estiver lá: `python instalar.py --atalho`. Diga à pessoa que, daqui para a frente, basta esse atalho, e ensine a primeira busca: **Nova varredura** → Modo A → **INICIAR VARREDURA**. Depois, no resultado: **Enviar ao Estúdio** → **MODELAR VÍDEO**.

### 7. Ficar esperando o clique

Como último passo, rode **em segundo plano** e deixe rodando:

```
python estudio.py esperar
```

Quando a pessoa clicar em **MODELAR VÍDEO**, o comando termina e mostra `[PEDIDO]`. O clique já é a autorização dela para começar: siga o pedido na hora, nesta mesma conversa, sem pedir confirmação para começar. Ações pagas continuam precisando do sim dela. Quando terminar, rode `esperar` de novo.

Se a sua ferramenta não avisa quando um comando em segundo plano termina, rode em primeiro plano. Sem esse comando rodando, o botão ainda funciona: abre o chat com o texto escrito e a pessoa aperta Enter.

## Atualizar uma versão já instalada

1. Copie os arquivos novos por cima dos antigos, na mesma pasta. O ZIP não traz `.env` nem `data/`: **não apague nem troque esses dois**, porque guardam a chave e as pesquisas.
2. Rode os passos 5, 6 e 7. O `--fundo` desliga a versão antiga sozinho. Se ela for de antes deste recurso e continuar aberta, peça para a pessoa fechar a janela preta dela.

## Opcionais

Nada disto é necessário. Só instale se a pessoa pedir.

| Item | Para quê | Como |
|---|---|---|
| Claude Code | análise por IA na página do canal e botão "Fazer aqui" | precisa de conta própria |
| Fish Audio | narração (pode ter custo) | `FISH_AUDIO_API_KEY` no `.env` |
| Gemini | imagens (pago por imagem) | `GEMINI_API_KEY` no `.env` |
| Whisper | legenda palavra por palavra | `python -m venv .venv-whisper` e `.venv-whisper\Scripts\python -m pip install openai-whisper` |

## Quando você for aberta pelo botão Modelar vídeo

O pedido manda ler `data/estudio/projeto_XXXX/PEDIDO.md`. Siga esse arquivo do começo ao fim: escrever as etapas, fazer o vídeo por código quando der e, quando não der, guiar a pessoa pelos caminhos grátis. Não reinstale nada. Os comandos estão no começo do `estudio.py`.

## Problemas comuns

| Mensagem | Solução |
|---|---|
| Chave inválida | copiar de novo, inteira, e usar `Colocar chave.bat` |
| API não ativada | ativar a API no projeto certo e esperar alguns minutos |
| Cota esgotada | esperar até a meia-noite do horário do Pacífico |
| "Não é possível acessar esse site" ou "Failed to fetch" | o Radar está desligado: atalho **Radar Viral** ou `python server.py --fundo` |
| O Radar não liga | ver o fim de `data/radar-servidor.log` |
| Porta 8777 ocupada | o Radar usa sozinho a próxima livre e mostra o endereço. Cada pasta instalada tem dados e endereço próprios: confira o endereço antes de abrir |

## Para mexer no código

- `server.py`: servidor local e rotas. `radar/`: lógica. `web/`: telas.
- Só biblioteca padrão do Python. O servidor deve continuar em `127.0.0.1`.
- Chaves ficam só no `.env` e nunca vão para o navegador.
