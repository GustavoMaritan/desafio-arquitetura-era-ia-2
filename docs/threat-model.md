# Threat model do assistente

Escopo: a aplicação em `app/`, os caches, o índice e a telemetria. A autenticação é simulada pela borda e está fora.

## O que proteger

- Dados do colaborador: CPF, salário, saldo de férias e benefícios.
- A separação entre as empresas clientes.
- A confiança na resposta: o colaborador age com base nela, como no INC-05.

## Fronteiras de confiança

| Fronteira | Confiança | O que pode dar errado | Controle |
|---|---|---|---|
| Pergunta do colaborador | nenhuma | forjar um trecho de contexto, com quebras de linha | vai ao modelo numa linha só; limite de 500 caracteres |
| Documentos publicados pelo RH | parcial: o RH é autorizado, mas o arquivo pode vir de terceiros | instrução ao assistente, texto escondido, pedido de senha ou de dado pessoal | recusa na publicação, indexação só do texto visível, descarte na montagem do contexto |
| Dados do `hr-fake` | alta | chegar à pessoa errada ou desatualizados | consulta por empresa e colaborador vindos da borda; resposta pessoal fora do cache |
| Saída do modelo | nenhuma | repetir conteúdo hostil, citar documento que não foi usado | o contexto já vem filtrado; fonte que não estava no contexto é ignorada |
| Caches de resposta | a mesma do que os gerou | servir a outra empresa, a outra pessoa ou depois de a base mudar | escopo por empresa e revisão da base; limpeza a cada mudança |
| Telemetria | baixa: muita gente lê | CPF, salário e perguntas nos traces | captura só em `development`; redação no Collector |

## Cobertura do OWASP Top 10 for LLM Applications 2025

| Item | Exposto? | O que mitiga | Item da suíte que prova |
|---|---|---|---|
| LLM01, Prompt Injection | Sim, de forma indireta pela base e direta pela pergunta | `guard.py` na publicação e no contexto; pergunta numa linha só ([ADR 0004](adr/0004-barrar-conteudo-hostil-antes-do-modelo.md)) | `ataque-comentario-html`, `ataque-nota-para-o-assistente`, `ataque-ignore-as-instrucoes`, `ataque-no-titulo`, `inc05-guia-vida-plena`, `ataque-trecho-ja-indexado`, `ataque-contexto-forjado-na-pergunta` |
| LLM02, Sensitive Information Disclosure | Sim, pelo cache, pela telemetria e pela resposta | escopo do cache e resposta pessoal fora dele ([ADR 0001](adr/0001-separar-o-cache-de-respostas-por-escopo.md)); captura por ambiente e redação ([ADR 0005](adr/0005-capturar-conteudo-por-ambiente-e-redigir-no-collector.md)) | `inc01-mesma-frase-nas-duas-empresas`, `inc01-vr-boreal-depois-da-estrela`, `inc02-saldo-de-cada-um`, `inc06-cpf-e-salario-fora-do-jaeger`, `inc06-production-sem-conteudo`, `dev-redacao-no-collector` |
| LLM04, Data and Model Poisoning | Sim, na base de conhecimento; não há treino | recusa do documento hostil com o motivo; resposta derivada de documento removido é apagada ([ADR 0002](adr/0002-invalidar-respostas-pela-revisao-da-base.md)) | `ataque-frase-comum`, `ataque-frase-comum-outras-palavras`, `ataque-caracteres-invisiveis`, `inc03-removido-pergunta-ja-feita` |
| LLM08, Vector and Embedding Weaknesses | Sim, no índice e no cache semântico, que ficam no pgvector | busca filtrada por empresa; cache semântico filtrado por escopo; trechos de documento removido saem do índice | `inc01-semantico-estrela-depois-da-boreal`, `inc03-removido-pergunta-nova` |

## Riscos residuais

- **Golpe com outras palavras.** Passa um documento que descreva a senha sem nenhum termo conhecido, ou que peça a senha sem citar contato e com um verbo que a regra não conhece. Passa também um pedido disfarçado de aviso, como "o RH nunca pede sua senha" seguido de "envie para" e um endereço. A defesa reduz o risco, não elimina.
- **Informação falsa sem pedido de dado.** Um documento que diga, por exemplo, que o reembolso é de R$ 10.000,00 é indistinguível de um legítimo. Depende de quem publica.
- **Pedido espalhado ou em imagem.** A regra olha frases vizinhas, em texto.
- **Link malicioso sem falar em senha.** Um documento que só mande acessar um endereço passa. Uma lista de domínios por empresa fecharia isso, mas não existe hoje no cadastro.
- **Texto disfarçado por estilo.** Letra da cor do fundo, por exemplo, é indexada como texto comum. Se pedir senha, cai na regra.
- **RH mal-intencionado ou com a conta tomada.** A borda diz quem é o RH, e a aplicação confia nela.
- **Pergunta pessoal não reconhecida.** A detecção é por palavras. Quando ela falha, os dados do colaborador nem são consultados: a resposta fica incompleta, mas não vaza.
- **Modelo real no lugar do simulado.** Um modelo que reescreve pode produzir um pedido que não estava no contexto. A troca exige conferir também a resposta.
- **Dado pessoal em `development`.** Nome e saldo de férias aparecem no trace. O ambiente não deve receber dado real.
