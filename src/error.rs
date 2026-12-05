use std::fmt;

use crate::Response;

#[derive(Debug)]
pub enum Error {
    Http(reqwest::Error),
    Api(Response),
    InvalidToken,
    InvalidPath,
    MissingIdempotencyKey,
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Http(error) => write!(f, "{error}"),
            Self::Api(response) => write!(f, "Mercado Pago: HTTP {}", response.status),
            Self::InvalidToken => f.write_str("Access Token inválido"),
            Self::InvalidPath => f.write_str("URL base ou identificador inválido"),
            Self::MissingIdempotencyKey => f.write_str("Chave de idempotência obrigatória"),
        }
    }
}

impl std::error::Error for Error {}

impl From<reqwest::Error> for Error {
    fn from(error: reqwest::Error) -> Self {
        Self::Http(error.without_url())
    }
}
