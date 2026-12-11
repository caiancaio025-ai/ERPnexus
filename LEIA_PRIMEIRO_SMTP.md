# Envio de orçamentos por e-mail

## Contas de e-mail das empresas

1. Entre com acesso de administração ou gestão. Abra **Comercial → E-mails** e selecione a empresa emissora.
2. Em **Conta de envio**, escolha **Gmail / Google Workspace desta empresa**. Informe o endereço remetente e a senha de app dessa conta. Ao editar o texto depois, deixe a senha em branco para manter a credencial da mesma conta.
3. Edite os textos em **Envio do orçamento** e **Cobrança de retorno**. Use `{saudacao}` para a saudação pelo horário, `{orcamento}` para o número com a revisão e `{assinatura}` para o nome de quem envia. A opção **Restaurar modelo** recupera o modelo inicial. Clique em **Salvar configuração**.
4. Repita o cadastro para Eletrônica, Automação e Soluções. A empresa emissora do orçamento determina o remetente e o modelo usados no envio.

As senhas de app ficam criptografadas no banco. Inclua a chave `.issuer-mail/credentials.key` do volume de armazenamento da API no backup protegido da instalação. Para restaurar as credenciais, recupere a chave junto com o banco.

## Configuração da instalação

Atualize a API e a interface web e aplique a migração Alembic `20261211_03`. Os atualizadores incluídos já têm essa revisão como alvo.

Para usar a opção **SMTP padrão da instalação**, configure no Compose de produção o arquivo `.env.production` da instalação. Nos ambientes locais, use o arquivo de ambiente passado ao Docker Compose. Preencha com os dados da conta que enviará os orçamentos.

```dotenv
SMTP_HOST=smtp.exemplo.com.br
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_FROM=orcamentos@exemplo.com.br
SMTP_USERNAME=orcamentos@exemplo.com.br
SMTP_PASSWORD=
SMTP_TIMEZONE=America/Sao_Paulo
```

Use a senha SMTP fornecida pelo provedor. Para TLS desde a conexão, use `SMTP_SECURITY=ssl` e a porta correspondente do provedor (geralmente 465). Para um relay que autoriza pelo servidor de origem, deixe usuário e senha em branco. Recrie o contêiner da API para carregar alterações nas variáveis de ambiente.

A assinatura usa o nome da sessão e a logo do orçamento. Para personalizar a assinatura por empresa emissora, disponibilize os PNGs em um diretório legível pela API e indique o caminho interno em `SMTP_LOGO_DIRECTORY`. O nome do arquivo é o código da empresa seguido de `.png`. Por exemplo, `universo_eletronica.png`. O endereço de resposta é o e-mail cadastrado do usuário quando válido.

O Compose de teste isolado permite apenas conexões na rede interna de teste. Para verificar o envio nesse ambiente, use um servidor SMTP de teste nessa rede.

## Operação

1. Em **Clientes → Contatos**, cadastre um contato por e-mail. O endereço principal do cliente também aparece para seleção.
2. Na aba **Orçamento** da OS, salve como **Rascunho** para continuar editando. Use **Salvar e emitir PDF** para concluir a revisão como **Orçamento feito**.
3. Abra **Conferir mensagem e assinatura**, marque os destinatários desta revisão e clique em **Enviar orçamento**. A mensagem inclui a saudação do horário do envio, o número e a revisão, o texto padrão, a assinatura e o PDF.
4. Confira o resultado por endereço. **Orçamento enviado** indica que o servidor SMTP aceitou a mensagem para pelo menos um destinatário. Uma caixa postal pode devolver a mensagem depois. Os endereços recusados podem ser selecionados para nova tentativa, e os já aceitos ficam identificados no histórico da revisão.
5. Se a conexão cair durante a transmissão, confira a caixa de saída ou os registros do provedor antes de repetir. O sistema pede confirmação para uma nova tentativa de resultado incerto. Uma tentativa interrompida pelo encerramento da API aparece como incerta após dez minutos ao atualizar o painel.

A operação também está disponível para orçamentos conjuntos e comerciais. As revisões emitidas antes da atualização continuam disponíveis. Quando o ERP antigo gravou um sinalizador apenas por emitir o PDF, o histórico da OS identifica esse registro como anterior ao SMTP.

## Imprimir a etiqueta de entrega

Na OS liberada para entrega, confira a NF de entrada e a de saída. Quando a entrada for SNF, a saída é opcional. Em garantia, confira o ciclo indicado. Preencha o solicitante se necessário e clique em **Salvar OS e abrir para impressão**. Na nova aba, imprima o PDF em papel de **40 × 40 mm**, em tamanho real (100%).

## Formato do PDF da OS

Na revisão desejada, selecione **Modelo para visualizar ou baixar** e clique em **Baixar PDF**. Para enviar o orçamento ou cobrar retorno, escolha **Formato do PDF em anexo** no painel de e-mail. Os dois seletores são independentes e também funcionam nas revisões já emitidas.
