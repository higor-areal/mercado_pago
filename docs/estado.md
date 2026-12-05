# Estado atual

Última atualização: 2026-12-04.

## O que a crate oferece

| Área | API pública | Equivalente no SDK Python |
| --- | --- | --- |
| Cliente | `Client::new`, `Client::with_base_url` | `mercadopago.SDK(token)` |
| Orders | `create`, `get`, `search`, `process`, `capture`, `cancel`, `refund` | `sdk.order()` |
| Transações | `create_transaction`, `update_transaction`, `delete_transaction` | `sdk.order()` |
| Payloads | `online_order`, `pix`, `card` (`CardKind`), `enable_3ds` | não tem: o Python recebe `dict` |
| Split 1:N | `split` (`SplitAmount`), estorno por participante via `refund` | não tem builder; usa `dict` |
| Split: consentimento e custódia | `invite_split_sellers`, `split_consents`, `update_escrows` | **não existe no Python** |
| OAuth | `oauth_token` (troca e renovação) | `sdk.oauth().create` / `refresh` |
| Opções | `Options { idempotency_key, test_token }` | `RequestOptions(custom_headers=...)` |

## O que não temos

| Falta | Impacto | Observação |
| --- | --- | --- |
| Cabeçalhos livres em `Options` | Não dá para enviar `X-meli-session-id` (ID do dispositivo) pelo Rust | O Python aceita qualquer cabeçalho em `custom_headers` |
| `authorization_url` | O Rust não monta o link de autorização OAuth | Python: `oauth().get_authorization_url` |
| Tokenização de cartão | O Rust não chama `/v1/card_tokens` | Python: `sdk.card_token()`; no front, quem tokeniza é o SDK JS |
| Paridade das operações de consentimento e custódia | Sem referência para comparar | Validar só contra a documentação da API |
| Repositório Git | Nada versionado nem publicado | A pasta não tem `.git` |

## Paridade local (`tests/parity.py`)

Servidor HTTP local; compara método, rota, query, autenticação, chave de idempotência,
cabeçalho de teste, JSON e **bytes do corpo**, status e JSON de resposta. Resultado: **17/17 iguais**.

1. Criar order Pix
2. Criar order crédito com 3DS
3. Criar order débito Elo
4. Criar order Pix com split 1:N percentual
5. Consultar order
6. Buscar orders (query com espaço e `+`)
7. Criar transação
8. Atualizar transação
9. Excluir transação
10. Processar order
11. Capturar order
12. Cancelar order
13. Estorno total
14. Estorno parcial por transação
15. Estorno por participante de split
16. Consulta com 404
17. Renovação OAuth

Fora da comparação: cabeçalhos de telemetria do Python e a chave de idempotência
automática que ele gera em GET e OAuth. O Rust também recusa criar order sem chave de
idempotência (`Error::MissingIdempotencyKey`).

## Paridade no Mercado Pago (`tests/live_parity.py`)

| Cenário | Resultado | Evidência |
| --- | --- | --- |
| Consulta autenticada | ✅ Aprovado | HTTP 200, JSON idêntico. Exige `begin_date`/`end_date` em RFC 3339 |
| Criação Pix | ✅ Aprovado | HTTP 201, mesma order, `action_required`, QR Code presente, JSON idêntico |
| Repetição idempotente | ✅ Aprovado após correção | Mesma chave nos dois SDKs devolve a mesma order |
| Crédito (Mastercard `APRO`) | ✅ Aprovado | HTTP 201, order e transação `processed` nos dois |
| Débito Elo | ⛔ Bloqueado (conta) | Mesma resposta: 400 `payment_method_not_allowed_for_collector` |
| Desafio 3DS (`APRO-CHOK`) | ⛔ Bloqueado (conta) | `processed` sem desafio; a resposta não traz `status` nem `url` de 3DS |
| Resultado do desafio 3DS | ⛔ Bloqueado | Depende do desafio acima |
| OAuth `client_credentials` | ✅ Aprovado | HTTP 200 nos dois; `token_type`, `scope` (26 itens), `expires_in` 21600, `user_id`, `live_mode` iguais; sem refresh token, como esperado. Consulta de Orders com cada token emitido: HTTP 200 nos dois SDKs |
| OAuth código de autorização | ⛔ Bloqueado | A página `auth.mercadopago.com/authorization` mostra o erro genérico do Mercado Livre ("Tenemos un problema...") antes de pedir autorização, com e sem PKCE (S256), para a redirect URI `http://localhost:3000/oauth/callback`. `auth.mercadopago.com.br` não existe (403 da CDN). Suspeita: configuração da aplicação (redirect URI, PKCE ou tipo de integração) |
| OAuth renovação com rotação | ⏸ Pendente | Depende do código de autorização |
| Split 1:N | ⏸ Pendente | Falta conta habilitada e participantes com consentimento |

### 3DS: o que já foi tentado

| Origem do token | Bandeira | ID de dispositivo | Resultado |
| --- | --- | --- | --- |
| Access Token (`/v1/card_tokens`) | Mastercard | não | sem 3DS, igual nos dois SDKs |
| Public Key | Mastercard, Visa | não | sem 3DS |
| SDK JS no navegador (Secure Fields) | Mastercard | não | sem 3DS, igual nos dois SDKs |
| SDK JS no navegador | Visa | sim, `X-meli-session-id` | sem 3DS (só Python) |

Conclusão provável: o 3DS não está habilitado nesta conta de teste. A documentação não
fala em habilitação; só o Mercado Pago pode confirmar.
