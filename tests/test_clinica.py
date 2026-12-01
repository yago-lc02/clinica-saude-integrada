"""Testes automatizados das ferramentas, regras de negócio e arquitetura ADK."""

from __future__ import annotations

from pathlib import Path

import pytest

from clinica_agent import agente_gestao_agenda, agente_triagem_recepcao, root_agent
from clinica_agent.database import reset_db
from clinica_agent.tools import (
    agendar_consulta,
    cancelar_consulta,
    consultar_especialistas,
)


@pytest.fixture(autouse=True)
def db_isolado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Usa um arquivo JSON temporário isolado para cada teste."""
    db_file = tmp_path / "agenda_teste.json"
    monkeypatch.setenv("CLINICA_DB_PATH", str(db_file))
    reset_db(db_file)
    return db_file


def test_consultar_especialistas_por_especialidade_e_convenio() -> None:
    medicos = consultar_especialistas("cardiologia", "unimed")
    assert isinstance(medicos, list)
    assert len(medicos) == 1
    assert medicos[0]["medico"] == "Dr. Carlos Eduardo Mendes"
    # 09:00 inicia ocupado no seed (CSI-2026-0001)
    assert "2026-12-03 09:00" not in medicos[0]["horarios_livres"]
    assert "2026-12-03 10:00" in medicos[0]["horarios_livres"]


def test_consultar_especialistas_sem_acento_e_todos_convenios() -> None:
    medicos_sul = consultar_especialistas("dermatologia", "sulamerica")
    assert len(medicos_sul) == 1
    assert medicos_sul[0]["medico"] == "Dra. Fernanda Costa Lima"

    todos_cardio = consultar_especialistas("Cardiologia", "todos")
    assert len(todos_cardio) == 2


def test_agendar_consulta_sucesso_e_conflito_sugere_proximo_horario() -> None:
    # 1. Tenta agendar em horário já ocupado (seed CSI-2026-0001)
    conflito = agendar_consulta(
        paciente="Yago Lemes da Cruz",
        medico="Dr. Carlos Eduardo Mendes",
        data_hora="2026-12-03 09:00",
        convenio="Unimed",
    )
    assert isinstance(conflito, dict)
    assert conflito["sucesso"] is False
    assert "ocupado" in conflito["erro"].lower()
    assert conflito["proximo_horario_disponivel"] == "2026-12-03 10:00"

    # 2. Agenda no horário sugerido
    confirmacao = agendar_consulta(
        paciente="Yago Lemes da Cruz",
        medico="Dr. Carlos Eduardo Mendes",
        data_hora="2026-12-03 10:00",
        convenio="Unimed",
    )
    assert confirmacao["sucesso"] is True
    assert confirmacao["protocolo"].startswith("CSI-2026-")
    assert confirmacao["consulta"]["paciente"] == "Yago Lemes da Cruz"

    # 3. Garante que o horário recém-agendado saiu da lista de livres
    medicos_pos = consultar_especialistas("Cardiologia", "Unimed")
    assert "2026-12-03 10:00" not in medicos_pos[0]["horarios_livres"]


def test_agendar_consulta_convenio_nao_aceito() -> None:
    resultado = agendar_consulta(
        paciente="Yago Lemes da Cruz",
        medico="Dr. Carlos Eduardo Mendes",
        data_hora="2026-12-03 10:00",
        convenio="Amil",
    )
    assert resultado["sucesso"] is False
    assert "convênio" in resultado["erro"].lower()
    assert "Unimed" in resultado["convenios_aceitos"]


def test_cancelar_consulta_libera_horario() -> None:
    # Cancela o agendamento inicial CSI-2026-0001 (2026-12-03 09:00)
    cancelado = cancelar_consulta("CSI-2026-0001")
    assert cancelado is True

    # Não deve cancelar novamente o mesmo protocolo
    cancelado_novamente = cancelar_consulta("CSI-2026-0001")
    assert cancelado_novamente is False

    # Protocolo inexistente retorna False
    assert cancelar_consulta("CSI-9999-9999") is False

    # O horário liberado deve voltar a aparecer como livre
    medicos = consultar_especialistas("Cardiologia", "Unimed")
    assert "2026-12-03 09:00" in medicos[0]["horarios_livres"]


def test_arquitetura_multiagente_adk_e_regras_prompt() -> None:
    assert root_agent is agente_triagem_recepcao
    assert agente_triagem_recepcao.name == "agente_triagem_recepcao"
    assert agente_gestao_agenda.name == "agente_gestao_agenda"
    assert agente_gestao_agenda in agente_triagem_recepcao.sub_agents

    # Separação de responsabilidades: triagem orquestra, agenda executa as 3 tools
    assert not agente_triagem_recepcao.tools
    nomes_tools = {fn.__name__ for fn in agente_gestao_agenda.tools}
    assert nomes_tools == {
        "consultar_especialistas",
        "agendar_consulta",
        "cancelar_consulta",
    }

    inst_triagem = agente_triagem_recepcao.instruction.lower()
    assert "pronto-socorro" in inst_triagem
    assert "dor" in inst_triagem and "falta de ar" in inst_triagem
    assert "nunca" in inst_triagem and "medicamentos" in inst_triagem
    assert "diagnósticos" in inst_triagem

    inst_agenda = agente_gestao_agenda.instruction.lower()
    assert "nunca pergunte novamente" in inst_agenda
    assert "proximo_horario_disponivel" in inst_agenda


def test_adk_runner_e_function_tools() -> None:
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.adk.tools import FunctionTool

    runner = Runner(
        app_name="clinica_saude_integrada",
        agent=root_agent,
        session_service=InMemorySessionService(),
    )
    assert runner.agent.name == "agente_triagem_recepcao"
    assert [a.name for a in runner.agent.sub_agents] == ["agente_gestao_agenda"]

    nomes_declarados = [
        FunctionTool(fn)._get_declaration().name for fn in agente_gestao_agenda.tools
    ]
    assert nomes_declarados == [
        "consultar_especialistas",
        "agendar_consulta",
        "cancelar_consulta",
    ]

