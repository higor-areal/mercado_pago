use mercadopago_orders::{Client, Options, online_order, pix};

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let token = std::env::var("MP_TEST_ACCESS_TOKEN")?;
    let email = std::env::var("MP_TEST_PAYER_EMAIL")?;
    let reference = std::env::var("MP_ORDER_REFERENCE")?;
    let key = std::env::var("MP_IDEMPOTENCY_KEY")?;
    let request = online_order(&reference, "10.00", &email, vec![pix("10.00")]);
    let response = Client::new(&token)?
        .create(
            &request,
            Options {
                idempotency_key: Some(&key),
                test_token: true,
            },
        )
        .await?;
    let method = &response.body["transactions"]["payments"][0]["payment_method"];
    println!(
        "Order {} · {}",
        response.body["id"], response.body["status"]
    );
    println!("Pix copia e cola: {}", method["qr_code"]);
    Ok(())
}
