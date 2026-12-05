use reqwest::StatusCode;
use serde_json::Value;
use std::fmt;

#[derive(Default)]
pub struct Options<'a> {
    pub idempotency_key: Option<&'a str>,
    /// Envia X-Test-Token: true quando o fluxo exige esse cabeçalho.
    pub test_token: bool,
}

pub struct Response {
    pub status: StatusCode,
    pub body: Value,
}

impl fmt::Debug for Response {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("Response")
            .field("status", &self.status)
            .finish_non_exhaustive()
    }
}

pub enum CardKind {
    Credit { installments: u32 },
    Debit,
}

pub enum SplitAmount {
    Fixed,
    Percentage,
}
