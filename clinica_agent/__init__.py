"""Pacote do sistema multiagente da Clínica Saúde Integrada."""

from . import agent
from .agent import (
    agente_gestao_agenda,
    agente_triagem_recepcao,
    root_agent,
)

__all__ = [
    "agent",
    "agente_gestao_agenda",
    "agente_triagem_recepcao",
    "root_agent",
]
