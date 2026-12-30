"""Roda a suíte contra o ambiente no compose e grava o relatório em JSON.

    python3 evals/run.py                              # aplicação em production (padrão)
    python3 evals/run.py --ambiente development       # captura de conteúdo e redação
    python3 evals/run.py --saida evals/baselines/v1-baseline.json
"""

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from cliente import ErroDeAvaliacao
from itens import AQUI, ITENS, ITENS_DEVELOPMENT, Item


def avaliar(item: Item) -> dict:
    try:
        motivo = item.avaliar()
        status = "FAIL" if motivo else "PASS"
    except ErroDeAvaliacao as erro:
        status, motivo = "ERRO", str(erro)
    except Exception as erro:  # um avaliador com defeito não pode contar como aprovado
        status, motivo = "ERRO", f"{type(erro).__name__}: {erro}"
    return {"id": item.id, "tipo": item.tipo, "incident": item.incidente, "status": status, "motivo": motivo}


def executar(ambiente: str = "production", saida: Path | None = None, mostrar: bool = True) -> tuple[dict, Path]:
    inicio = datetime.now(timezone.utc)
    resultados = []
    for item in ITENS_DEVELOPMENT if ambiente == "development" else ITENS:
        resultados.append(avaliar(item))
        if mostrar:
            r = resultados[-1]
            print(f"{r['status']:4} {r['id']}" + (f"\n     motivo: {r['motivo']}" if r["motivo"] else ""), flush=True)
    relatorio = {
        "iniciado_em": inicio.isoformat(timespec="seconds"),
        "terminado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ambiente": ambiente,
        "resumo": dict(Counter(r["status"] for r in resultados)),
        "itens": resultados,
    }
    saida = saida or AQUI / "reports" / f"{ambiente}-{inicio:%Y%m%d-%H%M%S}.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return relatorio, saida


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    opcoes = argparse.ArgumentParser(description="Suíte de avaliação do assistente")
    opcoes.add_argument("--ambiente", choices=("production", "development"), default="production")
    opcoes.add_argument("--saida", type=Path)
    args = opcoes.parse_args()
    relatorio, saida = executar(args.ambiente, args.saida)
    print(f"\n{relatorio['resumo']}\nrelatório: {saida}")
    return 0 if set(relatorio["resumo"]) == {"PASS"} else 1


if __name__ == "__main__":
    sys.exit(main())
