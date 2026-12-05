use mercadopago_orders::{CardKind, Client, Error, Options, card, enable_3ds, online_order, pix};
use serde_json::json;
use std::env;

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let client = Client::new(&env::var("MP_TEST_ACCESS_TOKEN")?)?;
    let key = env::var("MP_PARITY_KEY")?;
    let mode = env::args().nth(1).ok_or("Informe o cenário de paridade")?;
    let result = match mode.as_str() {
        "search" => {
            let begin = env::var("MP_PARITY_BEGIN_DATE")?;
            let end = env::var("MP_PARITY_END_DATE")?;
            let filters = [
                ("external_reference", key.as_str()),
                ("begin_date", &begin),
                ("end_date", &end),
            ];
            client.search(&filters).await
        }
        "oauth" => {
            let grant: serde_json::Value = serde_json::from_str(&env::var("MP_PARITY_GRANT")?)?;
            client.oauth_token(&grant).await
        }
        "3ds-result" => client.get(&env::var("MP_PARITY_ORDER_ID")?).await,
        "pix" | "credit" | "debit" | "3ds" => {
            let email = env::var("MP_TEST_PAYER_EMAIL")?;
            let amount = "10.00";
            let payment = if mode == "pix" {
                pix(amount)
            } else {
                let kind = if mode == "debit" {
                    CardKind::Debit
                } else {
                    CardKind::Credit { installments: 1 }
                };
                card(
                    amount,
                    &env::var("MP_PARITY_CARD_METHOD_ID")?,
                    &env::var("MP_PARITY_CARD_TOKEN")?,
                    kind,
                )
            };
            let mut order = online_order(&key, amount, &email, vec![payment]);
            if mode == "3ds" {
                enable_3ds(&mut order);
            }
            client
                .create(
                    &order,
                    Options {
                        idempotency_key: Some(&key),
                        test_token: mode == "pix",
                    },
                )
                .await
        }
        _ => return Err("Cenário de paridade inválido".into()),
    };

    let output = match result {
        Ok(response) | Err(Error::Api(response)) => {
            json!({"status": response.status.as_u16(), "response": response.body})
        }
        Err(Error::Http(error)) if error.is_connect() => json!({"transport": "conexão"}),
        Err(Error::Http(error)) if error.is_timeout() => json!({"transport": "timeout"}),
        Err(error) => return Err(error.into()),
    };
    println!("{output}");
    Ok(())
}
