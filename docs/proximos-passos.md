# Próximos passos

Em ordem. Depois de qualquer mudança no código, rode a verificação de regressão:

```bash
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --lib
.venv/bin/python tests/parity.py
```

## 1. OAuth

Script: `tests/live_oauth.py`. Nenhum token é impresso.

1. Preencha `MP_OAUTH_CLIENT_ID` e `MP_OAUTH_CLIENT_SECRET` no `.env`.
2. `client_credentials`: `.venv/bin/python tests/live_oauth.py`
   - Compara `token_type`, `scope`, `expires_in`, `user_id`, `live_mode` e a presença dos tokens.
   - Consulta Orders com o token emitido para cada SDK, nos dois SDKs.
3. Código de autorização:
   1. Preencha `MP_OAUTH_REDIRECT_URI` com uma URL cadastrada na aplicação.
   2. `.venv/bin/python tests/live_oauth.py --url` gera dois links.
   3. Autorize cada link logado com uma **conta de teste vendedora** (Integrações > Contas de
      teste) e copie o `code` da URL de retorno para `MP_OAUTH_CODE_PYTHON` e `MP_OAUTH_CODE_RUST`.
      Cada código vale 10 minutos e uma única troca.
   4. `.venv/bin/python tests/live_oauth.py --exchange`. A troca envia `test_token: "true"`,
      que, segundo a documentação, gera credenciais de sandbox.
4. Renovação com rotação: `.venv/bin/python tests/live_oauth.py --refresh`
   - O Python renova primeiro e o Rust renova com o refresh token novo.
   - O mais recente fica em `.oauth_state.json`.
5. Decidir se o Rust ganha `authorization_url` (paridade com `get_authorization_url`).

## 2. Débito Elo e 3DS

Dependem do Mercado Pago. Pergunte ao suporte, numa mensagem só:

1. O 3DS está habilitado para a API Orders nesta conta de teste?
2. Por que `debelo` é recusado com `payment_method_not_allowed_for_collector`?

Depois da liberação:

- Débito: `.venv/bin/python tests/live_parity.py --debit`
- 3DS: `.venv/bin/python tests/live_parity.py --3ds`. Se o desafio exigir token do navegador,
  use `tests/card_token_page.py`. Conclua os dois desafios, preencha `MP_TEST_ORDER_ID_PYTHON`
  e `MP_TEST_ORDER_ID_RUST` e rode `--3ds-result`.
- Se o ID do dispositivo fizer diferença, o Rust precisa aceitar cabeçalhos extras em `Options`.

## 3. Split 1:N

Pré-requisitos: conta habilitada para split e participantes com consentimento ativo.

1. Criar uma order com `split()` nos dois SDKs e comparar as parcelas devolvidas.
2. Se testar estorno, comparar o resultado por participante.
3. `invite_split_sellers`, `split_consents` e `update_escrows` não existem no Python:
   validar contra a documentação.
4. A comissão 1:1 via `application_fee` é da API Payments e fica fora deste fluxo.

Ainda falta o modo de split no `tests/live_parity.py`.

## 4. Publicação

1. `git init`, conferir o `.gitignore` (`.env`, `.oauth_state.json`, `target/`, `.venv/`).
2. Configurar o remoto (`origin`) e a autenticação no GitHub.
3. Conferir que nenhum segredo entrou no commit antes do push.
