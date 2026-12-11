# Notificações do Sêntico no Telegram

## Preparar o grupo

1. Em um grupo privado do Telegram, ative **Tópicos** nas configurações. Crie os tópicos que a equipe vai usar, por exemplo **Laboratório**, **Orçamentos** e **Compras**. Os membros do grupo podem ler os tópicos; escolha os setores de acordo com esse público.
2. Crie o bot pelo **@BotFather** com `/newbot`. Adicione-o ao grupo com permissão para enviar mensagens. A criação dos tópicos é feita pelo administrador do grupo.
3. Guarde o token fornecido pelo BotFather para cadastrá-lo na tela de configuração do ERP.
4. Em cada tópico, use **Copiar link do tópico**. Também é aceito o link de mensagem que inclua **grupo/tópico/mensagem**, por exemplo `https://t.me/c/1234567890/35/148`. Para um link com dois números após /c/, o segundo deve ser o ID do próprio tópico. Use tópicos nomeados do grupo.

## Configurar no ERP

Com perfil **Gestão** ou **Super Admin**, abra **Notificações → Telegram**. Cole o **Token do bot** e o link de cada tópico ao lado do setor correspondente. Os tópicos devem pertencer ao mesmo grupo. Clique em **Salvar configuração**. Deixe o token em branco para manter a credencial já configurada. O token salvo pela tela é criptografado com a chave do volume da API e tem preferência sobre `TELEGRAM_BOT_TOKEN` do servidor. Inclua `.issuer-mail/credentials.key` no backup protegido da instalação. O ERP confere se o bot tem acesso ao grupo e se os tópicos estão ativados.

Use **Testar tópico** para colocar uma mensagem de teste na fila. Confira se ela apareceu no setor correto. **Consultar fila** mostra a quantidade pendente, o último envio e a última falha registrada. Para interromper um setor, limpe seu campo e salve. Seus avisos pendentes são descartados quando o destino é alterado.

## Como funciona

Somente atividades novas registradas pela central para pelo menos um usuário elegível entram na fila dos setores selecionados. As ações de laboratório, orçamento, compras e outros setores seguem as regras do histórico interno. O grupo recebe um resumo da atividade com a OS ou referência do registro quando disponível. Detalhes, valores e dados pessoais continuam disponíveis no ERP conforme o perfil.

A fila fica no PostgreSQL e só é entregue após a confirmação da transação de origem. O bot retenta após falhas e respeita o intervalo informado pelo Telegram em caso de limite de envio. Se o Telegram receber a mensagem e a confirmação se perder, uma nova tentativa poderá repetir o aviso. Confira a permissão do bot, o link do tópico e a conexão do servidor a `api.telegram.org` em caso de falhas persistentes.

Esta versão inclui a migração `20261211_05`. Configure o token somente nas instalações que devem enviar mensagens. O procedimento de instalação não cria grupos nem envia mensagens de teste automaticamente.
