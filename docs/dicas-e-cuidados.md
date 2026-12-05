# Dicas e cuidados

## Segredos

- O `.env` e o `.oauth_state.json` ficam fora do Git. Confira antes de qualquer commit.
- Os scripts não imprimem Access Token, refresh token, token de cartão nem QR Code. Mantenha assim
  ao mexer neles; para depurar, imprima só tamanho, prefixo de tipo ou presença do campo.
- `client_secret` e tokens vão no corpo do OAuth: não registre o corpo dessa requisição.
- A página de tokens (`tests/card_token_page.py`) escuta só em `127.0.0.1` e não registra requisições.

## Idempotência

- A API compara os **bytes** do corpo. Mesma chave com corpo diferente, mesmo que só na
  formatação, dá `409 idempotency_key_already_used`.
- Ao repetir um pedido, reenvie exatamente o mesmo corpo. Ao montar o `dict` no Python,
  use a mesma ordem de campos do Rust.
- Use uma chave nova para cada operação. `MP_IDEMPOTENCY_KEY` vazio no `.env` faz o script
  gerar uma chave nova a cada execução, e cada execução **cria orders reais de teste**.

## Tokens de cartão

- Valem **uma vez** e expiram em minutos. Depois de usado, o status vira `used` e a order falha
  com `invalid_card_token` (HTTP 402).
- Com `MP_TEST_CARD_TOKEN_*` no `.env`, o script usa esses tokens em vez de gerar novos.
  Apague as linhas depois de usar.
- `MP_TEST_CARD_METHOD_ID` precisa bater com o cartão: Visa (4235…) é `visa`, Mastercard
  (5480…) é `master`, Elo débito é `debelo`. Divergência dá
  `payment_method_not_allowed_for_collector`.
- O cartão antigo da suíte do SDK Python (5031 4332 1540 6351) dá `422 unprocessable_content`.

## Dados oficiais de teste

| Cartão | Número | CVV | Validade |
| --- | --- | --- | --- |
| Mastercard crédito | 5480 8328 0103 3311 | 123 | 11/30 |
| Visa crédito | 4235 6477 2802 5682 | 123 | 11/30 |
| Amex crédito | 3753 651535 56885 | 1234 | 11/30 |
| Elo débito | 5067 7667 8388 8311 | 123 | 11/30 |

O nome do titular define o cenário: `APRO` aprova, `OTHE` recusa, `APRO-CHOK` pede desafio 3DS
aprovado, `OTHE-CHNO` pede desafio recusado. CPF de teste: `12345678909`.

## Comportamentos da API

- A busca exige `begin_date` e `end_date` em RFC 3339.
- Pix de teste precisa de `X-Test-Token: true` e devolve `action_required` / `waiting_transfer`.
- Credenciais de teste de Orders podem começar com `APP_USR`, e o token de cartão pode
  mostrar `live_mode: true`; isso não indica produção.
- Em erro, o Python lança `MercadoPagoError` em alguns casos; o Rust devolve `Error::Api` com
  status e corpo. Compare pelo status e pelo JSON.

## OAuth

- O `client_credentials` devolve um token da **conta dona da aplicação**, não do usuário de
  teste do `MP_TEST_ACCESS_TOKEN` (o `user_id` é outro). Se a aplicação é da conta real, o
  token é de produção: o teste só faz consultas com ele; não crie orders com esse token.
- Esse fluxo não devolve refresh token; a rotação só se testa com código de autorização.
- A documentação não tem teste automático do código de autorização. O caminho oficial é:
  conta de teste vendedora autoriza a aplicação, e a troca envia `test_token: "true"`.
- A `redirect_uri` precisa ser idêntica à cadastrada na aplicação e estática; dados extras vão em `state`.
- O código de autorização vale 10 minutos. Tokens do código valem 180 dias; do `client_credentials`, 6 horas.
- Se o PKCE estiver ativo na aplicação, o link exige `code_challenge` e a troca exige
  `code_verifier`. O script ainda não faz PKCE.
- Cada renovação devolve um refresh token novo; salve-o na hora. A renovação exige o escopo
  `offline_access` (o `client_credentials` devolveu esse escopo).

## Custos de cada execução

Na conta de teste não há cobrança real, mas cada execução cria orders. Em 2026-12-04 foram
criadas cerca de 16 orders de teste aprovadas de R$ 10,00 e uma com falha.
Para repetir sem criar order nova, reutilize a mesma chave e o mesmo corpo.
