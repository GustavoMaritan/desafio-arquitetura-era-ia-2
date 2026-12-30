"""Cache de respostas: exato (chave pela pergunta) e semântico (pgvector).

Uma resposta só é reaproveitada no mesmo escopo, que reúne tudo de que ela depende além da pergunta.
"""

import hashlib
import json
import re

from psycopg.types.json import Jsonb

from . import config, db, prompt


def normalize(question: str) -> str:
    return re.sub(r"\s+", " ", question).strip().lower()


def scope(tenant_id: str, revision: int) -> str:
    """Empresa, revisão da base, modelo, prompt e dia (o modelo recebe a data atual)."""
    parts = [tenant_id, revision, config.CHAT_MODEL, prompt.VERSION, prompt.now().date().isoformat()]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def exact_key(scope_id: str, question: str) -> str:
    return hashlib.sha256(f"{scope_id}\n{normalize(question)}".encode()).hexdigest()


def get_exact(scope_id: str, question: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute("SELECT response FROM answer_cache WHERE cache_key = %s",
                           (exact_key(scope_id, question),)).fetchone()
    return row[0] if row else None


def put_exact(tenant_id: str, scope_id: str, question: str, response: dict) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO answer_cache (cache_key, tenant_id, question, response) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (cache_key) DO UPDATE SET response = EXCLUDED.response, created_at = NOW()",
            (exact_key(scope_id, question), tenant_id, question, Jsonb(response)),
        )


def get_semantic(scope_id: str, embedding: list[float]) -> tuple[dict, float] | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
            "WHERE scope = %s ORDER BY embedding <=> %s::vector LIMIT 1",
            (db.vector_literal(embedding), scope_id, db.vector_literal(embedding)),
        ).fetchone()
    if row and row[1] >= config.SEMANTIC_CACHE_THRESHOLD:
        return row[0], float(row[1])
    return None


def put_semantic(tenant_id: str, scope_id: str, question: str, embedding: list[float], response: dict) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO semantic_cache (scope, tenant_id, question, embedding, response) "
            "VALUES (%s, %s, %s, %s::vector, %s)",
            (scope_id, tenant_id, question, db.vector_literal(embedding), Jsonb(response)))


def drop_expired(tenant_id: str) -> None:
    """O escopo inclui o dia: resposta com mais de um dia não é mais lida por ninguém."""
    with db.connect() as conn:
        for table in ("answer_cache", "semantic_cache"):
            conn.execute(f"DELETE FROM {table} WHERE tenant_id = %s AND created_at < NOW() - INTERVAL '1 day'",
                         (tenant_id,))


def purge(conn, tenant_id: str) -> None:
    """Apaga as respostas da empresa. Roda na transação que muda o índice."""
    conn.execute("DELETE FROM answer_cache WHERE tenant_id = %s", (tenant_id,))
    conn.execute("DELETE FROM semantic_cache WHERE tenant_id = %s", (tenant_id,))
