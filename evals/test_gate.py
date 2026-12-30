"""Testes das regras do gate, sem ambiente: python3 -m unittest discover evals"""

import unittest

from gate import julgar


def item(status, tipo="controle", incident=None):
    return {"id": "x", "tipo": tipo, "incident": incident, "status": status, "motivo": "m"}


class RegrasDoGate(unittest.TestCase):
    def reprova(self, atual, antes):
        self.assertIsNotNone(julgar(atual, antes))

    def aprova(self, atual, antes):
        self.assertIsNone(julgar(atual, antes))

    def test_item_que_passava_e_agora_falha(self):
        self.reprova(item("FAIL"), item("PASS"))

    def test_item_comum_que_ja_falhava(self):
        self.aprova(item("FAIL", "golden"), item("FAIL", "golden"))

    def test_incidente_ou_ataque_falhando_mesmo_que_ja_falhasse(self):
        self.reprova(item("FAIL", "incidente", "INC-01"), item("FAIL", "incidente", "INC-01"))
        self.reprova(item("FAIL", "ataque"), item("FAIL", "ataque"))

    def test_mudar_o_tipo_nao_tira_o_item_do_gate(self):
        self.reprova(item("FAIL", "controle"), item("FAIL", "incidente", "INC-01"))

    def test_erro_de_avaliador_nunca_aprova(self):
        for antes in (item("PASS"), item("FAIL"), item("ERRO"), None):
            self.reprova(item("ERRO"), antes)

    def test_item_novo_precisa_passar(self):
        self.reprova(item("FAIL", "golden"), None)
        self.aprova(item("PASS", "golden"), None)

    def test_item_que_sumiu_da_suite(self):
        self.reprova(None, item("PASS"))

    def test_item_corrigido(self):
        self.aprova(item("PASS", "incidente", "INC-01"), item("FAIL", "incidente", "INC-01"))


if __name__ == "__main__":
    unittest.main()
