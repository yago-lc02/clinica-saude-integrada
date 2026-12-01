"""Persistência local em JSON para a agenda da Clínica Saúde Integrada."""

from __future__ import annotations

import copy
import json
import os
import threading
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "agenda_clinica.json"

_LOCK = threading.RLock()

_INITIAL_DATA: dict = {
    "ultimo_protocolo": 2,
    "medicos": [
        {
            "nome": "Dr. Carlos Eduardo Mendes",
            "crm": "CRM-GO 12450",
            "especialidade": "Cardiologia",
            "convenios_aceitos": ["Unimed", "Bradesco Saúde", "Particular"],
            "agenda": {
                "2026-12-03 09:00": "ocupado",
                "2026-12-03 10:00": "livre",
                "2026-12-03 14:00": "livre",
                "2026-12-04 09:00": "livre",
            },
        },
        {
            "nome": "Dra. Marina Albuquerque",
            "crm": "CRM-GO 15892",
            "especialidade": "Cardiologia",
            "convenios_aceitos": ["Amil", "SulAmérica", "Particular"],
            "agenda": {
                "2026-12-03 11:00": "livre",
                "2026-12-04 15:00": "livre",
            },
        },
        {
            "nome": "Dr. Roberto Vasconcelos",
            "crm": "CRM-GO 9821",
            "especialidade": "Clínica Geral",
            "convenios_aceitos": [
                "Unimed",
                "Amil",
                "Bradesco Saúde",
                "SulAmérica",
                "Particular",
            ],
            "agenda": {
                "2026-12-02 08:30": "livre",
                "2026-12-02 10:30": "ocupado",
                "2026-12-02 14:30": "livre",
                "2026-12-03 08:30": "livre",
            },
        },
        {
            "nome": "Dra. Fernanda Costa Lima",
            "crm": "CRM-GO 18310",
            "especialidade": "Dermatologia",
            "convenios_aceitos": ["Unimed", "SulAmérica", "Particular"],
            "agenda": {
                "2026-12-03 13:30": "livre",
                "2026-12-03 15:30": "livre",
                "2026-12-04 10:00": "livre",
            },
        },
        {
            "nome": "Dr. Henrique Borges",
            "crm": "CRM-GO 14105",
            "especialidade": "Ortopedia",
            "convenios_aceitos": ["Bradesco Saúde", "Amil", "Particular"],
            "agenda": {
                "2026-12-03 09:30": "livre",
                "2026-12-04 11:00": "livre",
                "2026-12-04 16:00": "livre",
            },
        },
        {
            "nome": "Dra. Camila Nogueira",
            "crm": "CRM-GO 19744",
            "especialidade": "Pediatria",
            "convenios_aceitos": ["Unimed", "Bradesco Saúde", "Amil", "Particular"],
            "agenda": {
                "2026-12-02 09:00": "livre",
                "2026-12-03 10:00": "livre",
                "2026-12-04 14:00": "livre",
            },
        },
        {
            "nome": "Dr. Lucas Andrade",
            "crm": "CRM-GO 16230",
            "especialidade": "Neurologia",
            "convenios_aceitos": ["Unimed", "SulAmérica", "Particular"],
            "agenda": {
                "2026-12-03 16:00": "livre",
                "2026-12-04 09:30": "livre",
            },
        },
    ],
    "consultas": {
        "CSI-2026-0001": {
            "protocolo": "CSI-2026-0001",
            "paciente": "João Pereira",
            "medico": "Dr. Carlos Eduardo Mendes",
            "especialidade": "Cardiologia",
            "data_hora": "2026-12-03 09:00",
            "convenio": "Unimed",
            "status": "confirmada",
        },
        "CSI-2026-0002": {
            "protocolo": "CSI-2026-0002",
            "paciente": "Maria Oliveira",
            "medico": "Dr. Roberto Vasconcelos",
            "especialidade": "Clínica Geral",
            "data_hora": "2026-12-02 10:30",
            "convenio": "Particular",
            "status": "confirmada",
        },
    },
}


def normalizar_texto(texto: str) -> str:
    """Remove acentos e normaliza texto para comparações insensíveis a maiúsculas."""
    sem_acentos = "".join(
        ch
        for ch in unicodedata.normalize("NFKD", texto or "")
        if not unicodedata.combining(ch)
    )
    return " ".join(sem_acentos.lower().strip().split())


def get_db_path() -> Path:
    """Retorna o caminho configurado para o arquivo JSON da agenda."""
    custom_path = os.getenv("CLINICA_DB_PATH")
    return Path(custom_path) if custom_path else DEFAULT_DB_PATH


def load_db(db_path: Path | None = None) -> dict:
    """Carrega o banco JSON local, inicializando com dados padrão se não existir."""
    path = db_path or get_db_path()
    with _LOCK:
        if not path.exists():
            data = copy.deepcopy(_INITIAL_DATA)
            save_db(data, path)
            return data
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)


def save_db(data: dict, db_path: Path | None = None) -> None:
    """Salva o estado atualizado da agenda no arquivo JSON local."""
    path = db_path or get_db_path()
    with _LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


def reset_db(db_path: Path | None = None) -> dict:
    """Restaura a base de dados simulada para o estado inicial."""
    data = copy.deepcopy(_INITIAL_DATA)
    save_db(data, db_path)
    return data
