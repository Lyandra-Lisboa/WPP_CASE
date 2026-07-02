# DataOps Pipeline: API Integration & SQL Crossover

Pipeline em Python que autentica numa API REST de relatórios (OAuth 2.0), busca três tipos de relatório (`transactions`, `products`, `media_performance`), junta transações + produtos e faz um cruzamento SQL entre performance de mídia realizada e o planejamento de campanhas.

## Pré-requisitos

- Python 3.10+
- Arquivo `.env` com as credenciais (veja `.env.example`)
- Arquivo de planejamento em `docs/planejado_lyandra-amaral.csv`

## Instalação

```bash
pip install -r requirements.txt
cp .env.example .env  # e preencha com suas credenciais
```

## Como rodar

```bash
python -m src.main
```

O script imprime o progresso no terminal (autenticação, geração do relatório, polling, downloads, join e crossover) e ao final lista os arquivos gerados em `output/` com seus tamanhos.

Se a execução falhar no meio (ex.: erro de rede), basta rodar de novo — o token de acesso é cacheado e renovado automaticamente.

## Rodando os testes

```bash
pytest -v
```

São 17 testes unitários cobrindo `api_client`, `pipeline`, `transform` e `crossover` (com HTTP mockado, sem chamar a API real).

## Onde estão os resultados

Tudo fica em `output/` (gerado a cada execução, não versionado):

| Arquivo | O que é |
|---|---|
| `output/process_ids.json` | `process_id` retornado pela API para o relatório gerado, junto com o período consultado |
| `output/media_performance.json` | Dados brutos de mídia (uma linha por campanha/dia): plataforma, nome da campanha, clicks, impressions, custo |
| `output/transactions_products.csv` | Join de transações + produtos: uma linha por produto vendido, com dados da venda (cidade/estado do usuário) e do produto (SKU, cor, preço, quantidade) |
| `output/crossover.csv` | Cruzamento Planejado vs Realizado por dia + origem + formato + objetivo (ver abaixo) |

Para abrir os CSVs, qualquer editor com viewer de tabela funciona (no VS Code, clique no arquivo). Para o JSON, é só abrir como texto/JSON formatado.

### Lendo o `crossover.csv`

Colunas: `data, origem, formato, objetivo, audiencia, regiao, clicks_realizado, receita_realizado, clicks_planejado, receita_planejado`.

É um **FULL OUTER JOIN**, então é normal ver linhas com metade dos campos em branco:

- **`clicks_planejado`/`receita_planejado` em branco** → a campanha rodou (veio da API) mas não estava no planejamento.
- **`clicks_realizado`/`receita_realizado`/`audiencia`/`regiao` em branco** → a campanha estava planejada para aquele dia, mas não rodou nada de fato.

Os valores de `clicks_planejado`/`receita_planejado` são o total mensal do `planejado_lyandra-amaral.csv` dividido igualmente pelos dias do período (ex.: 3085 clicks/30 dias = 102,83/dia).

## Estrutura do código

```
src/
  api_client.py   # autenticação OAuth + cache de token + POST autenticado
  pipeline.py     # generate_report, wait_for_report (polling), fetch_report
  transform.py    # join transactions + products, salva CSV
  crossover.py    # cruzamento SQL via DuckDB (in-memory)
  main.py         # orquestra tudo, ponto de entrada (python -m src.main)
tests/            # testes unitários (HTTP mockado)
queries.sql       # as 3 queries SQL do crossover, extraídas para conferência
```

## Tratamento de erros

- **Retry com backoff exponencial**: toda chamada HTTP (`api_client.py`) tenta até 3 vezes em caso de erro de conexão ou erro 5xx do servidor, com espera de 0.5s, 1s, 2s entre tentativas. Erros 4xx (ex.: credenciais inválidas) não são re-tentados — falham imediatamente, já que tentar de novo não resolveria.
- **Validação antecipada**: antes de iniciar qualquer chamada à API, `main.py` confere se as variáveis de ambiente de credenciais (`CLIENT_ID`, `CLIENT_SECRET`, `JWT_KEY`) estão definidas e se `docs/planejado_lyandra-amaral.csv` existe, levantando `OSError`/`FileNotFoundError` com mensagem clara se faltar algo.
- **Timeout no polling**: `wait_for_report` levanta `TimeoutError` se o relatório não ficar pronto dentro de `max_wait` segundos.
- Erros não cobertos por esses três pontos (ex.: JSON malformado, schema inesperado da API) não são tratados — sobem como traceback padrão do Python, o que é intencional para esse porte de pipeline.

## Observações

- O cruzamento SQL roda em memória via [DuckDB](https://duckdb.org/), sem precisar de servidor.
- O token de acesso expira em 600s; o cliente renova automaticamente 30s antes de expirar.
