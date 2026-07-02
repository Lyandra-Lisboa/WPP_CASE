import json
from pathlib import Path
import duckdb


def run_crossover(media_perf_path: str, planejado_path: str, output_path: str) -> None:
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()

    with open(media_perf_path) as f:
        media_data = json.load(f)

    if media_data:
        con.execute(
            "CREATE TABLE media_performance AS SELECT * FROM read_json_auto(?)",
            [media_perf_path],
        )
    else:
        con.execute("""
            CREATE TABLE media_performance (
                date VARCHAR, platform VARCHAR, campaign_name VARCHAR,
                clicks BIGINT, impressions BIGINT, cost DOUBLE
            )
        """)

    con.execute(
        "CREATE TABLE planejado AS SELECT * FROM read_csv_auto(?)",
        [planejado_path],
    )

    con.execute("""
        CREATE VIEW realizado_split AS
        SELECT
            TRY_CAST(date AS DATE)            AS data,
            SPLIT_PART(campaign_name,'_',1)   AS origem,
            SPLIT_PART(campaign_name,'_',2)   AS formato,
            SPLIT_PART(campaign_name,'_',3)   AS objetivo,
            SPLIT_PART(campaign_name,'_',4)   AS audiencia,
            SPLIT_PART(campaign_name,'_',5)   AS regiao,
            CAST(clicks AS DOUBLE)            AS clicks_realizado,
            CAST(cost AS DOUBLE)              AS receita_realizado
        FROM media_performance
    """)

    con.execute("""
        CREATE VIEW planejado_diario AS
        WITH base AS (
            SELECT
                origem, formato, objetivo,
                TRY_CAST(periodo_inicio AS DATE)  AS inicio,
                TRY_CAST(periodo_fim    AS DATE)  AS fim,
                CAST(clicks_planejado   AS DOUBLE) AS clicks_total,
                CAST(receita_planejado  AS DOUBLE) AS receita_total,
                DATEDIFF('day',
                    TRY_CAST(periodo_inicio AS DATE),
                    TRY_CAST(periodo_fim    AS DATE)
                ) + 1 AS num_days
            FROM planejado
        )
        SELECT
            b.origem,
            b.formato,
            b.objetivo,
            (b.inicio + CAST(n.val AS INTEGER))::DATE AS data,
            b.clicks_total  / b.num_days      AS clicks_planejado,
            b.receita_total / b.num_days      AS receita_planejado
        FROM base b,
             LATERAL (SELECT unnest(generate_series(0, b.num_days - 1)) AS val) n
    """)

    final_sql = """
        SELECT
            COALESCE(r.data,     p.data)     AS data,
            COALESCE(r.origem,   p.origem)   AS origem,
            COALESCE(r.formato,  p.formato)  AS formato,
            COALESCE(r.objetivo, p.objetivo) AS objetivo,
            r.audiencia,
            r.regiao,
            r.clicks_realizado,
            r.receita_realizado,
            p.clicks_planejado,
            p.receita_planejado
        FROM realizado_split r
        FULL OUTER JOIN planejado_diario p
            ON  r.data     = p.data
            AND r.origem   = p.origem
            AND r.formato  = p.formato
            AND r.objetivo = p.objetivo
        ORDER BY data, origem, formato, objetivo
    """

    con.execute(f"COPY ({final_sql}) TO ? (FORMAT CSV, HEADER TRUE)", [output_path])
    con.close()
