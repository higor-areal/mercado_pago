# Documentação do projeto

SDK Rust para a API Orders do Mercado Pago (Checkout Transparente), validado contra o
SDK oficial Python na revisão `60f79c7976179351c6ca09845ebf650adff733b9`.

| Documento | Conteúdo |
| --- | --- |
| [estado.md](estado.md) | O que temos, o que não temos e a paridade medida por cenário |
| [correcoes.md](correcoes.md) | Divergências encontradas e como foram corrigidas |
| [proximos-passos.md](proximos-passos.md) | O que falta, em ordem, com o que cada passo exige |
| [dicas-e-cuidados.md](dicas-e-cuidados.md) | Comportamentos da API, armadilhas e cuidados com segredos |

## Resumo (2026-12-04)

- **Paridade local:** 17 cenários iguais byte a byte entre Python e Rust (servidor HTTP local).
- **Paridade no Mercado Pago:** consulta, Pix e crédito aprovados.
- **Corrigido:** o Rust serializava o corpo diferente do Python; a API recusava a repetição
  idempotente com 409. Detalhes em [correcoes.md](correcoes.md).
- **Bloqueado pela conta:** débito Elo e desafio 3DS.
- **Pendente:** OAuth (script pronto, faltam credenciais) e split 1:N.
