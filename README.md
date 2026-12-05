# Mercado Pago Orders em Rust

SDK assíncrono para Checkout Transparente na API Orders. O [SDK oficial Python](https://github.com/mercadopago/sdk-python/tree/60f79c7976179351c6ca09845ebf650adff733b9) é a referência das operações e da suíte de paridade. Em outro projeto Rust, adicione esta crate como dependência local.

```toml
[dependencies]
mercadopago-orders = { path = "../mercadopago-orders" }
```

## Criar uma order Pix

```rust
use mercadopago_orders::{Client, Options, online_order, pix};

let client = Client::new(&std::env::var("MP_TEST_ACCESS_TOKEN")?)?;
let body = online_order("pedido-123", "10.00", &email, vec![pix("10.00")]);
let result = client.create(&body, Options {
    idempotency_key: Some(&chave_persistida_do_pedido),
    test_token: true,
}).await?;

let method = &result.body["transactions"]["payments"][0]["payment_method"];
let copia_e_cola = method["qr_code"].as_str();
```

O exemplo executável usa `MP_TEST_ACCESS_TOKEN`, `MP_TEST_PAYER_EMAIL`, `MP_ORDER_REFERENCE` e `MP_IDEMPOTENCY_KEY` fornecidos pelo ambiente. Rode `cargo run --example sandbox_pix` para criar uma order de teste. Para Pix, a resposta também pode fornecer `qr_code_base64` e `ticket_url`. [Pix na API Orders](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/integration-test/pix)

## Cartões, 3DS e split

- Use `card(valor, bandeira, token, CardKind::Credit { installments: 2 })` ou `CardKind::Debit`. Gere o token no frontend com o SDK JavaScript do Mercado Pago. No Brasil, o guia de migração documenta débito Elo e cartão virtual Caixa. [Guia de migração](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/resources/migrate-payments-to-orders)
- Use `enable_3ds(&mut body)` antes de enviar a order. Se a API retornar `action_required/pending_challenge`, use a URL em `transactions.payments[].payment_method.transaction_security.url` no frontend conforme o guia e consulte a order após o desafio. [3DS](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/payment-management/integrate-3ds)
- Para split 1:N, use `split(&mut body, SplitAmount::Percentage, participantes)` ou `SplitAmount::Fixed`. Cada participante inclui `receiver_id`, `receiver_type` (`owner` ou `partner`) e `amount` como string. Use um consentimento ativo para cada parceiro. A soma deve fechar em 100% ou no total da order. O produto requer habilitação comercial. A comissão legada 1:1 via `application_fee` segue sem equivalente documentado no Checkout Transparente com Orders. [Split 1:N](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/resources/split-payments-1-n) [Guia de migração](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/resources/migrate-payments-to-orders)

## Operações e autenticação

`Client` usa Bearer Access Token. `oauth_token` envia o JSON de troca ou renovação de credenciais. Use o token retornado ao criar o cliente do vendedor. [OAuth](https://www.mercadopago.com.br/developers/pt/reference/authentication/oauth/overview)

O cliente cria, consulta, busca, processa, captura, cancela e reembolsa orders. Também cria, altera e exclui transações de uma order e envia ou consulta convites de split. Envie `None` em `refund` para um reembolso total ou o JSON documentado para um reembolso parcial por transação ou participante. Os métodos aceitam JSON da API para configurações adicionais, como `processing_mode: "manual"` e `capture_mode: "manual"`.

Os POSTs de Orders exigem uma chave de idempotência. Persista uma chave por operação, reutilize-a ao repetir a mesma requisição e gere uma nova para outra operação. Um HTTP 2xx retorna `Response { status, body }`. Confira o status da order dentro de `body` para saber se o pagamento foi aprovado. Um HTTP fora de 2xx retorna `Error::Api` com o status e o corpo enviados pela API.

## Teste de paridade

```sh
python3 -m venv .venv
.venv/bin/pip install -r tests/requirements.txt
.venv/bin/python tests/parity.py
```

A suíte compara as mesmas operações dos dois SDKs contra um servidor HTTP local. Verifica rota, query, autenticação, chave explícita de idempotência, cabeçalho de teste, payload (inclusive os bytes do corpo), status HTTP e JSON de resposta. Cabeçalhos de telemetria e chaves automáticas do Python ficam fora da comparação. Tudo usa dados fictícios. O teste de sandbox usa o exemplo Pix e exige as variáveis descritas acima.

Para testar crédito, use `cargo run --example sandbox_card` com as mesmas variáveis e `MP_TEST_CARD_TOKEN` gerado com o SDK JavaScript a partir de um cartão de teste oficial. As credenciais de teste de Orders também podem começar com `APP_USR`. Confirme que o Access Token e a Public Key vieram da aba **Teste** da aplicação. [Credenciais](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/resources/credentials) [Cartões de teste](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/integration-test/cards)

## Paridade direto no Mercado Pago

Copie o modelo e preencha o Access Token da aba **Teste** da aplicação.

```sh
cp .env.example .env
.venv/bin/python tests/live_parity.py
```

O comando consulta Orders pela mesma referência com os dois SDKs, usando HTTPS e sua chave. Para comparar a **criação de uma order Pix de teste de R$ 10,00**, preencha também o e-mail do comprador de teste e rode:

```sh
.venv/bin/python tests/live_parity.py --pix
```

O script lê o `.env` automaticamente. Em `--pix`, os dois SDKs enviam o mesmo payload e a mesma chave de idempotência. O script imprime a referência antes da chamada. Se precisar repetir a mesma operação, use essa referência em `MP_IDEMPOTENCY_KEY` e mantenha os dados da order. Uma resposta HTTP de erro idêntica confirma a paridade do erro e encerra com código 2. Divergência retorna 1.

O teste Pix exige ID da order, status da transação e QR Code. A saída registra a presença do QR Code sem imprimir seu conteúdo. O teste registra o método, a rota, o status HTTP, o código de erro e o ID de requisição quando o SDK o disponibiliza. Falhas de conexão encerram com código 2.

### Cartão e 3DS

Sem `MP_TEST_CARD_TOKEN_PYTHON` e `MP_TEST_CARD_TOKEN_RUST`, o script gera dois tokens novos com os cartões oficiais de teste (Mastercard `APRO` para crédito, Elo `APRO` para débito e Mastercard `APRO-CHOK` para 3DS). Por padrão, usa `POST /v1/card_tokens` com o Access Token, como fazia a suíte de integração do SDK Python. Com `MP_TEST_PUBLIC_KEY`, usa o endpoint público chamado pelo SDK JavaScript. Para usar tokens próprios, preencha as duas variáveis e a bandeira em `MP_TEST_CARD_METHOD_ID`. Para débito Elo, use `debelo`; a API recusa `elo` com 400 `property_value`. Os SDKs criam orders independentes com tokens e chaves de idempotência distintos e comparam valor, meio de pagamento e estados da order e da transação. [Cartões de teste](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/integration-test/cards) [Guia de migração](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/resources/migrate-payments-to-orders)

```sh
.venv/bin/python tests/live_parity.py --credit
.venv/bin/python tests/live_parity.py --debit
.venv/bin/python tests/live_parity.py --3ds
```

Para gerar tokens no navegador com o SDK JavaScript, rode `.venv/bin/python tests/card_token_page.py` e abra `http://127.0.0.1:8765`. A página usa a `MP_TEST_PUBLIC_KEY` e mostra as linhas para colar no `.env`.

Para testar o desafio 3DS, gere os dois tokens com o mesmo cenário oficial, como `APRO-CHOK`. O teste verifica `pending_challenge` e a presença da URL. Use os IDs impressos para recuperar as duas orders na integração de teste e exibir os desafios no checkout conforme a documentação. Após concluir ambos, informe `MP_TEST_ORDER_ID_PYTHON` e `MP_TEST_ORDER_ID_RUST` e execute `.venv/bin/python tests/live_parity.py --3ds-result`. Essa consulta compara separadamente o resultado da autenticação. [Guia de 3DS](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/payment-management/integrate-3ds)

### Resultados

O estado de cada cenário, as correções, os próximos passos e os cuidados estão em [docs/](docs/README.md).
# mercado_pago
