# Continuação do SDK Rust para Mercado Pago Orders

Use o ZIP mais recente do projeto e trabalhe na pasta extraída `mercadopago-orders/`. A prioridade é validar a paridade com o SDK oficial Python no ambiente de teste do Mercado Pago e corrigir divergências demonstradas pelos testes.

## Escopo e estrutura

O SDK usa a API Orders para Checkout Transparente. Os fluxos em escopo são Pix, débito, crédito, autenticação Bearer/OAuth, 3DS e split 1:N. Mantenha a interface pública da crate e módulos simples com menos de 150 linhas.

- `src/lib.rs` exporta os tipos e funções públicos.
- `src/client.rs` configura o cliente HTTP, os certificados do sistema, autenticação, cabeçalhos e leitura de respostas.
- `src/orders.rs` implementa criação, consulta, busca, processamento, captura, cancelamento, estorno e operações de transações.
- `src/payload.rs` monta os payloads de Pix, cartão e 3DS.
- `src/split.rs` monta o payload de split e implementa operações de consentimento e custódia.
- `src/oauth.rs`, `src/types.rs` e `src/error.rs` contêm a troca de tokens, os tipos públicos e os erros.
- `tests/requirements.txt` fixa o SDK Python oficial no commit `60f79c7976179351c6ca09845ebf650adff733b9`.

## Rode a base antes de editar

Execute com Git, Rust/Cargo e Python 3.10 ou superior. Crie o `.env` a partir do modelo se ele ainda não existir.

```bash
python3 -m venv .venv
.venv/bin/pip install -r tests/requirements.txt
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
.venv/bin/python tests/parity.py
```

A suíte local já passou em 17 cenários. Ela compara método HTTP, rota, query, autenticação, idempotência explícita, payload, status e resposta JSON em um servidor de teste. Cobre Pix, débito Elo, crédito com 3DS, split 1:N, reembolso total e parcial, renovação OAuth e operações de Orders. A paridade medida vale para esses cenários.

## Valide diretamente no Mercado Pago

Preencha `MP_TEST_ACCESS_TOKEN` com a credencial da aba **Teste** no `.env`. Credenciais de teste de Orders podem começar com `APP_USR`. Para Pix, defina `MP_TEST_PAYER_EMAIL`. O `.env` é ignorado pelo Git. Mantenha chaves, tokens de cartão e dados do comprador fora de commits e logs.

```bash
.venv/bin/python tests/live_parity.py
.venv/bin/python tests/live_parity.py --pix
```

O primeiro comando consulta Orders. O segundo cria uma order Pix de teste de R$ 10,00 usando a mesma chave de idempotência nos dois SDKs. Para repetir a mesma criação, copie a referência impressa para `MP_IDEMPOTENCY_KEY` e preserve o payload. Use uma chave nova por operação. O script compara status HTTP e JSON. Uma divergência retorna código 1. Respostas de erro idênticas retornam código 2.

As chamadas a `api.mercadopago.com` feitas no ambiente anterior retornaram HTTP 403 sem corpo com e sem credencial. A saída HTTPS funcionava para outros destinos. A origem da recusa ficou indeterminada. Comece pela consulta autenticada da sua máquina e registre método, rota, status, código de erro e ID de requisição quando disponível. Mantenha a validação TLS ativa.

## Próximas entregas

1. Confirme a consulta autenticada e a criação Pix bem-sucedida pelos dois SDKs. Verifique ID da order, status da transação e presença do QR Code.
2. Amplie a suíte remota para crédito, débito e 3DS conforme a documentação. Gere tokens de cartão com o SDK JavaScript e dados oficiais de teste. Para criações independentes, use tokens novos e compare campos de negócio, como status e valor. IDs e datas podem variar. Para 3DS, registre separadamente o pedido de desafio e o resultado após a autenticação.
3. Valide split 1:N quando a conta de teste estiver habilitada e houver consentimento ativo dos participantes. Compare as parcelas retornadas e, se for testar estorno, o resultado por participante. A comissão 1:1 via `application_fee` da API Payments está fora desse fluxo de Orders.
4. Valide OAuth com credenciais de teste próprias para esse fluxo. Compare o resultado da troca ou renovação e o acesso com o token emitido. Preserve a rotação de refresh tokens e mantenha os valores fora da saída.
5. Documente cada cenário como aprovado, divergente ou bloqueado, com o motivo. Use a suíte local para verificar regressões. Se for publicar, confira o remoto Git. No ambiente anterior, o push ficou pendente por ausência de `origin` e autenticação inválida no GitHub.

## Referências

- [SDK oficial Python na revisão usada](https://github.com/mercadopago/sdk-python/tree/60f79c7976179351c6ca09845ebf650adff733b9)
- [Migração para a API Orders](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/resources/migrate-payments-to-orders)
- [Credenciais](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/resources/credentials)
- [Cartões de teste](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/integration-test/cards)
- [3DS](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/payment-management/integrate-3ds)
- [Split 1:N](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/resources/split-payments-1-n)
