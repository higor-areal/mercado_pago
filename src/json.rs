//! Serialização igual à de `json.JSONEncoder().encode` no Python.
//!
//! A API compara os bytes do corpo para reconhecer a repetição de uma chave
//! de idempotência. Corpos com a mesma semântica e outra formatação recebem 409.

use serde::Serialize;
use serde_json::Value;
use serde_json::ser::{Formatter, Serializer};
use std::io::{self, Write};

struct PythonFormatter;

impl Formatter for PythonFormatter {
    fn begin_array_value<W: ?Sized + Write>(&mut self, out: &mut W, first: bool) -> io::Result<()> {
        if first { Ok(()) } else { out.write_all(b", ") }
    }

    fn begin_object_key<W: ?Sized + Write>(&mut self, out: &mut W, first: bool) -> io::Result<()> {
        if first { Ok(()) } else { out.write_all(b", ") }
    }

    fn begin_object_value<W: ?Sized + Write>(&mut self, out: &mut W) -> io::Result<()> {
        out.write_all(b": ")
    }

    /// Escapa como `ensure_ascii=True`: tudo fora de ' '..='~' vira `\uXXXX`.
    fn write_string_fragment<W: ?Sized + Write>(
        &mut self,
        out: &mut W,
        text: &str,
    ) -> io::Result<()> {
        for ch in text.chars() {
            if (' '..='~').contains(&ch) {
                out.write_all(&[ch as u8])?;
            } else {
                for unit in ch.encode_utf16(&mut [0; 2]) {
                    write!(out, "\\u{unit:04x}")?;
                }
            }
        }
        Ok(())
    }
}

pub(crate) fn to_python_bytes(value: &Value) -> Vec<u8> {
    let mut bytes = Vec::new();
    let mut serializer = Serializer::with_formatter(&mut bytes, PythonFormatter);
    value
        .serialize(&mut serializer)
        .expect("serializar Value em memória não falha");
    bytes
}

#[cfg(test)]
mod tests {
    use super::to_python_bytes;
    use serde_json::json;

    #[test]
    fn matches_python_encoder() {
        let value = json!({"b": [1, "ação 😀\u{7f}"], "a": {"x\n": null, "e": {}, "l": []}});
        let expected = r#"{"b": [1, "a\u00e7\u00e3o \ud83d\ude00\u007f"], "a": {"x\n": null, "e": {}, "l": []}}"#;
        assert_eq!(
            String::from_utf8(to_python_bytes(&value)).unwrap(),
            expected
        );
    }
}
