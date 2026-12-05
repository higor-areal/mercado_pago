use mercadopago_orders::{CardKind, Client, Error, Options, card, online_order};

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let client = Client::new(&std::env::var("MP_TEST_ACCESS_TOKEN")?)?;
    let token = std::env::var("MP_TEST_CARD_TOKEN")?;
    let email = std::env::var("MP_TEST_PAYER_EMAIL")?;
    let reference = std::env::var("MP_ORDER_REFERENCE")?;
    let mut body = online_order(
        &reference,
        "10.00",
        &email,
        vec![card(
            "10.00",
            "master",
            &token,
            CardKind::Credit { installments: 1 },
        )],
    );
    body["payer"]["identification"] = serde_json::json!({"type": "CPF", "number": "12345678909"});
    match client
        .create(
            &body,
            Options {
                idempotency_key: Some(&reference),
                test_token: false,
            },
        )
        .await
    {
        Ok(response) => {
            let id = response.body["id"]
                .as_str()
                .ok_or("Resposta sem ID da order")?;
            let order = client.get(id).await?;
            println!(
                "{}",
                serde_json::json!({"id": id, "http": order.status.as_u16(),
                "status": order.body["status"], "detail": order.body["status_detail"]})
            );
        }
        Err(Error::Api(response)) => {
            eprintln!("HTTP {}: {}", response.status, response.body["errors"]);
            std::process::exit(1);
        }
        Err(error) => return Err(error.into()),
    }
    Ok(())
}
