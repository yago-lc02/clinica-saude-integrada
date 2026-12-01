"""Ferramentas (tools) ADK da Clínica Saúde Integrada."""

from __future__ import annotations

from .database import _LOCK, load_db, normalizar_texto, save_db


def _encontrar_medico(medicos: list[dict], nome_medico: str) -> dict | None:
    """Localiza um médico por correspondência exata ou parcial normalizada."""
    alvo = normalizar_texto(nome_medico)
    if not alvo:
        return None
    for medico in medicos:
        nome_norm = normalizar_texto(medico["nome"])
        if nome_norm == alvo or alvo in nome_norm:
            return medico
    return None


def _corresponder_convenio(convenios_aceitos: list[str], convenio: str) -> str | None:
    """Verifica se o convênio é aceito e retorna o nome oficial cadastrado."""
    alvo = normalizar_texto(convenio)
    if not alvo:
        return None
    for item in convenios_aceitos:
        item_norm = normalizar_texto(item)
        if item_norm == alvo or alvo in item_norm or item_norm in alvo:
            return item
    return None


def _horarios_livres_ordenados(agenda: dict[str, str]) -> list[str]:
    """Retorna os horários livres ordenados cronologicamente."""
    return sorted(horario for horario, status in agenda.items() if status == "livre")


def _proximo_horario_disponivel(agenda: dict[str, str], referencia: str) -> str | None:
    """Retorna o próximo horário livre do médico após a data/hora informada, ou o primeiro livre."""
    livres = _horarios_livres_ordenados(agenda)
    if not livres:
        return None
    posteriores = [h for h in livres if h > referencia]
    return posteriores[0] if posteriores else livres[0]


def consultar_especialistas(especialidade: str, convenio: str) -> list:
    """Consulta médicos disponíveis por especialidade e convênio, com horários livres.

    Args:
        especialidade: Especialidade médica desejada (ex: "Cardiologia", "Dermatologia",
            "Clínica Geral", "Ortopedia", "Pediatria", "Neurologia").
        convenio: Nome do plano de saúde (ex: "Unimed", "Bradesco Saúde", "Amil",
            "SulAmérica") ou "Particular". Use "todos" para listar todos os médicos
            da especialidade e os convênios que cada um aceita.

    Returns:
        Lista de dicionários contendo médico, CRM, especialidade, convênios aceitos
        e horários livres disponíveis.
    """
    db = load_db()
    esp_alvo = normalizar_texto(especialidade)
    conv_alvo = normalizar_texto(convenio)
    listar_todos_convenios = conv_alvo in {"", "todos", "qualquer"}

    resultado = []
    for medico in db["medicos"]:
        esp_norm = normalizar_texto(medico["especialidade"])
        if esp_alvo and esp_alvo not in esp_norm and esp_norm not in esp_alvo:
            continue

        if not listar_todos_convenios:
            if not _corresponder_convenio(medico["convenios_aceitos"], convenio):
                continue

        horarios_livres = _horarios_livres_ordenados(medico["agenda"])
        resultado.append(
            {
                "medico": medico["nome"],
                "crm": medico["crm"],
                "especialidade": medico["especialidade"],
                "convenios_aceitos": medico["convenios_aceitos"],
                "horarios_livres": horarios_livres,
            }
        )
    return resultado


def agendar_consulta(paciente: str, medico: str, data_hora: str, convenio: str) -> dict:
    """Valida disponibilidade, registra uma consulta na agenda e retorna o protocolo.

    Args:
        paciente: Nome completo do paciente.
        medico: Nome do médico escolhido (ex: "Dr. Carlos Eduardo Mendes").
        data_hora: Data e hora desejada no formato "YYYY-MM-DD HH:MM"
            (ex: "2026-12-03 10:00").
        convenio: Nome do convênio ou "Particular".

    Returns:
        Dicionário com o resultado do agendamento. Em caso de sucesso, contém
        "sucesso": True, "protocolo" e os dados da consulta. Em caso de horário
        ocupado ou erro de validação, retorna "sucesso": False, "erro" e, quando
        aplicável, "proximo_horario_disponivel" e "horarios_disponiveis" do médico.
    """
    if not (paciente and paciente.strip()):
        return {"sucesso": False, "erro": "O nome do paciente é obrigatório."}

    data_hora_limpa = " ".join((data_hora or "").strip().split())

    with _LOCK:
        db = load_db()
        doc = _encontrar_medico(db["medicos"], medico)
        if doc is None:
            medicos_disponiveis = [m["nome"] for m in db["medicos"]]
            return {
                "sucesso": False,
                "erro": f"Médico '{medico}' não encontrado no corpo clínico.",
                "medicos_disponiveis": medicos_disponiveis,
            }

        convenio_oficial = _corresponder_convenio(doc["convenios_aceitos"], convenio)
        if convenio_oficial is None:
            return {
                "sucesso": False,
                "erro": (
                    f"{doc['nome']} não atende pelo convênio '{convenio}'. "
                    f"Convênios aceitos: {', '.join(doc['convenios_aceitos'])}."
                ),
                "convenios_aceitos": doc["convenios_aceitos"],
            }

        agenda = doc["agenda"]
        if data_hora_limpa not in agenda:
            livres = _horarios_livres_ordenados(agenda)
            return {
                "sucesso": False,
                "erro": (
                    f"O horário '{data_hora_limpa}' não faz parte da agenda de "
                    f"{doc['nome']}."
                ),
                "proximo_horario_disponivel": _proximo_horario_disponivel(
                    agenda, data_hora_limpa
                ),
                "horarios_disponiveis": livres,
            }

        if agenda[data_hora_limpa] != "livre":
            livres = _horarios_livres_ordenados(agenda)
            proximo = _proximo_horario_disponivel(agenda, data_hora_limpa)
            return {
                "sucesso": False,
                "erro": (
                    f"O horário {data_hora_limpa} com {doc['nome']} já está ocupado."
                ),
                "proximo_horario_disponivel": proximo,
                "horarios_disponiveis": livres,
            }

        # Marca horário como ocupado e gera protocolo único
        agenda[data_hora_limpa] = "ocupado"
        db["ultimo_protocolo"] = db.get("ultimo_protocolo", 0) + 1
        protocolo = f"CSI-2026-{db['ultimo_protocolo']:04d}"

        registro = {
            "protocolo": protocolo,
            "paciente": paciente.strip(),
            "medico": doc["nome"],
            "especialidade": doc["especialidade"],
            "data_hora": data_hora_limpa,
            "convenio": convenio_oficial,
            "status": "confirmada",
        }
        db["consultas"][protocolo] = registro
        save_db(db)

        return {
            "sucesso": True,
            "protocolo": protocolo,
            "mensagem": (
                f"Consulta confirmada para {registro['paciente']} com "
                f"{registro['medico']} ({registro['especialidade']}) em "
                f"{registro['data_hora']} ({registro['convenio']})."
            ),
            "consulta": registro,
        }


def cancelar_consulta(protocolo: str) -> bool:
    """Cancela uma consulta pelo protocolo e libera o horário novamente na agenda.

    Args:
        protocolo: Código do protocolo de confirmação (ex: "CSI-2026-0001").

    Returns:
        True se a consulta foi localizada e cancelada (liberando o horário);
        False caso o protocolo não exista ou já esteja cancelado.
    """
    codigo = (protocolo or "").strip().upper()
    if not codigo:
        return False

    with _LOCK:
        db = load_db()
        consulta = db["consultas"].get(codigo)
        if not consulta or consulta.get("status") == "cancelada":
            return False

        consulta["status"] = "cancelada"
        doc = _encontrar_medico(db["medicos"], consulta["medico"])
        if doc and consulta["data_hora"] in doc["agenda"]:
            doc["agenda"][consulta["data_hora"]] = "livre"

        save_db(db)
        return True
