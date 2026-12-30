"""Gate de qualidade: roda a suíte e compara cada item com o mesmo item na baseline da v1.

    python3 evals/gate.py                         # roda a suíte e compara
    python3 evals/gate.py --relatorio r.json      # compara um relatório já gravado

Saída: 0 aprovado, 1 reprovado, 2 o gate não conseguiu comparar.
"""

import argparse
import json
import sys
from pathlib import Path

from run import AQUI, executar

BASELINE = AQUI / "baselines" / "v1-baseline.json"
STATUS = {"PASS", "FAIL", "ERRO"}


def ler(caminho: Path) -> dict[str, dict]:
    relatorio = json.loads(caminho.read_text(encoding="utf-8"))
    if relatorio["ambiente"] != "production":
        raise ValueError(f"{caminho}: o gate compara relatórios de production")
    itens = relatorio["itens"]
    por_id = {i["id"]: i for i in itens}
    if not itens or len(por_id) != len(itens) or any(i["status"] not in STATUS for i in itens):
        raise ValueError(f"{caminho}: relatório vazio, com ids repetidos ou status desconhecido")
    return por_id


def julgar(atual: dict | None, antes: dict | None) -> str | None:
    """O motivo da reprovação, ou None. A ordem importa: erro de avaliador vem antes de tudo."""
    if atual is None:
        return "o item existe na baseline e não foi executado"
    if atual["status"] == "ERRO":
        return f"o avaliador não conseguiu executar: {atual['motivo']}"
    if atual["status"] == "PASS":
        return None
    # Vale a classificação mais dura das duas: mudar o tipo de um item não o tira do gate.
    if any(i["incident"] or i["tipo"] in ("incidente", "ataque") for i in (atual, antes) if i):
        return atual["motivo"]
    if antes is None:
        return f"item novo precisa passar: {atual['motivo']}"
    if antes["status"] == "PASS":
        return f"passava na baseline: {atual['motivo']}"
    return None


def comparar(atuais: dict[str, dict], baseline: dict[str, dict]) -> list[str]:
    reprovados = []
    for id in [*atuais, *(i for i in baseline if i not in atuais)]:
        atual, antes = atuais.get(id), baseline.get(id)
        motivo = julgar(atual, antes)
        dados = atual or antes
        rotulo = f" ({dados['incident'] or dados['tipo']})"
        print(f"{'FAIL' if motivo else 'PASS'} {id}{rotulo}  "
              f"baseline: {antes['status'] if antes else 'NOVO'}  agora: {atual['status'] if atual else 'AUSENTE'}")
        if motivo:
            print(f"     motivo: {motivo}")
            reprovados.append(id)
    return reprovados


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    opcoes = argparse.ArgumentParser(description="Gate de qualidade do assistente")
    opcoes.add_argument("--relatorio", type=Path)
    args = opcoes.parse_args()
    try:
        baseline = ler(BASELINE)
        caminho = args.relatorio
        if caminho is None:
            print("rodando a suíte...", flush=True)
            _, caminho = executar(mostrar=False)
        atuais = ler(caminho)
    except (OSError, ValueError, KeyError, TypeError) as erro:
        print(f"gate: REPROVADO (não foi possível comparar: {erro})")
        return 2
    reprovados = comparar(atuais, baseline)
    print(f"\nrelatório: {caminho}")
    if reprovados:
        print(f"gate: REPROVADO ({len(reprovados)} de {len(atuais)} itens): {', '.join(reprovados)}")
        return 1
    print(f"gate: APROVADO ({len(atuais)} itens)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
