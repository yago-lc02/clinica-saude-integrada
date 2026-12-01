# Clínica Saúde Integrada — Núcleo Inteligente de Atendimento Multiagente (Google ADK)

Atividade prática desenvolvida para a disciplina **ESW488 — Tópicos de Engenharia de Software I**, ministrada pelo professor **Me. Sandro Silva Moreira** (Universidade de Rio Verde — UniRV).

- **Aluno:** Yago Lemes da Cruz
- **Disciplina:** ESW488 — Tópicos de Engenharia de Software I
- **Professor:** Me. Sandro Silva Moreira
- **Referência:** Atividade de Reposição (23/11)

---

## Visão Geral

Sistema multiagente de atendimento virtual para a **Clínica Saúde Integrada**, implementado em **Python** utilizando o **Google Agent Development Kit (ADK)**. A solução evita uma arquitetura monolítica ao coordenar dois agentes especializados que compartilham a memória de sessão (`InMemorySessionService`), realizam roteamento de intenções, aplicam *guardrails* clínicos de segurança e operam sobre ferramentas externas (`tools`) conectadas a uma base de agenda persistida localmente em JSON.

### Requisitos e Regras de Negócio Atendidos

- **Arquitetura Multiagente (2 agentes coordenados):**
  1. `agente_triagem_recepcao` *(Orquestrador / `root_agent`)*: acolhe o paciente, coleta nome, sintomas/especialidade e convênio, aplica o *guardrail* de emergência, sugere a especialidade adequada **sem prescrever medicamentos ou fechar diagnósticos** e transfere o atendimento ao subagente de agenda quando o paciente deseja marcar, remarcar ou cancelar.
  2. `agente_gestao_agenda` *(Especialista de Agenda)*: responsável exclusivamente por consultar especialistas, verificar convênios aceitos, agendar, remarcar e cancelar consultas via ferramentas ADK.
- **Memória de Sessão e Continuidade de Contexto:** ao ocorrer o redirecionamento (`transfer_to_agent`), todo o histórico de conversa e dados já informados (nome, convênio, sintomas/especialidade, horário ou protocolo) permanecem acessíveis na sessão, evitando perguntas repetidas.
- **Guardrail de Segurança (Pronto-Socorro):** relatos de sinais de alerta (ex.: dor no peito, falta de ar severa, desmaio, sinais de AVC, hemorragia intensa) interrompem o fluxo de agendamento e orientam procura imediata ao Pronto-Socorro ou acionamento do SAMU (192).
- **Tratamento Proativo de Horário Ocupado:** ao tentar agendar um horário já ocupado, `agendar_consulta` retorna um erro tratado com `"sucesso": False` e informa `"proximo_horario_disponivel"` e `"horarios_disponiveis"` do mesmo médico para que o agente sugira proativamente a alternativa.
- **Execução Dual:** compatível com terminal interativo (`python main.py` em loop `while`) e com a interface web nativa do ADK (`adk web`).

---

## Arquitetura do Sistema

```mermaid
flowchart TD
    U[Paciente - CLI ou adk web] --> R[Runner + InMemorySessionService]
    R --> A1[agente_triagem_recepcao - Orquestrador]
    A1 -->|Sinais criticos: dor no peito / falta de ar| G[Guardrail de Emergencia: Pronto-Socorro / SAMU 192]
    A1 -->|Marcar, remarcar ou cancelar| A2[agente_gestao_agenda - Subagente]
    A2 --> T1[consultar_especialistas]
    A2 --> T2[agendar_consulta]
    A2 --> T3[cancelar_consulta]
    T1 & T2 & T3 --> DB[(data/agenda_clinica.json)]
```

---

## Ferramentas Implementadas (`clinica_agent/tools.py`)

| Ferramenta | Assinatura | Descrição |
| :--- | :--- | :--- |
| **Consultar Especialistas** | `consultar_especialistas(especialidade: str, convenio: str) -> list` | Retorna os médicos da especialidade que atendem o convênio informado (ou `Particular`), com CRM, convênios aceitos e lista de horários livres. Aceita `convenio="todos"` para exibir todos os convênios da especialidade. |
| **Agendar Consulta** | `agendar_consulta(paciente: str, medico: str, data_hora: str, convenio: str) -> dict` | Valida médico, convênio e disponibilidade do horário. Se livre, ocupa o slot na agenda e retorna um protocolo único (`CSI-2026-XXXX`). Se ocupado, retorna erro tratado com `proximo_horario_disponivel`. |
| **Cancelar Consulta** | `cancelar_consulta(protocolo: str) -> bool` | Localiza o agendamento pelo código de protocolo, altera o status para `cancelada` e libera o horário novamente na agenda. Retorna `True` em caso de sucesso ou `False` se inválido/já cancelado. |

---

## Estrutura do Repositório

```text
.
├── clinica_agent/
│   ├── __init__.py       # Expõe o módulo e root_agent para o ADK
│   ├── agent.py          # Definição dos 2 LlmAgents e instruções de System Prompt
│   ├── database.py       # Persistência local em JSON e carga inicial da clínica
│   └── tools.py          # Implementação das 3 ferramentas ADK
├── tests/
│   └── test_clinica.py   # Testes automatizados (ferramentas, regras e estrutura ADK)
├── main.py               # Interface CLI interativa (loop while) usando Runner
├── requirements.txt      # Dependências do projeto (google-adk, python-dotenv, pytest)
├── .env.example          # Modelo de configuração da chave Gemini
├── .gitignore
└── README.md
```

---

## Instruções de Instalação e Execução

### 1. Pré-requisitos

- Python **3.10+** (recomendado 3.12)
- Uma chave de API do Google Gemini (`GOOGLE_API_KEY`), obtida no [Google AI Studio](https://aistudio.google.com/).

### 2. Criar e ativar o ambiente virtual

No PowerShell (Windows):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

No Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configurar a chave de API

Copie o arquivo `.env.example` para `.env` na raiz do projeto (e, se preferir, também dentro de `clinica_agent/.env` ao usar `adk web`) e preencha sua chave:

```env
GOOGLE_API_KEY=sua_chave_real_aqui
GEMINI_MODEL=gemini-3.5-flash
```

### 4. Executar o sistema

#### Opção A: Terminal Interativo (CLI em loop `while`)

```powershell
python main.py
```

Opções úteis da CLI:
- `python main.py --sem-trace`: oculta os logs internos de troca de agente e chamadas de ferramentas.
- `python main.py --reset-db`: restaura a base `data/agenda_clinica.json` para o estado inicial antes de iniciar.
- Durante a conversa, digite `nova` para iniciar uma nova sessão ou `sair` para encerrar.

#### Opção B: Interface Web Nativa do ADK (`adk web`)

Na raiz do projeto (pasta pai de `clinica_agent/`), execute:

```powershell
adk web
```

Acesse o endereço exibido no terminal (normalmente `http://127.0.0.1:8000`), selecione o agente **`clinica_agent`** no menu lateral e interaja visualmente acompanhando eventos, transferências entre agentes e chamadas às ferramentas.

### 5. Executar os testes automatizados

Os testes validam as 3 ferramentas, a persistência, o tratamento de conflito de horário, o cancelamento e a configuração dos 2 agentes ADK sem consumir cota de API:

```powershell
pytest -v
```

---

## Base Simulada Inicial da Clínica

Ao iniciar pela primeira vez, o sistema cria `data/agenda_clinica.json` com médicos de **Cardiologia**, **Clínica Geral**, **Dermatologia**, **Ortopedia**, **Pediatria** e **Neurologia**, além de dois agendamentos prévios para facilitar testes de conflito e cancelamento:

- **`CSI-2026-0001`** — João Pereira | Dr. Carlos Eduardo Mendes (Cardiologia) | `2026-12-03 09:00` | Unimed *(horário ocupado inicialmente)*
- **`CSI-2026-0002`** — Maria Oliveira | Dr. Roberto Vasconcelos (Clínica Geral) | `2026-12-02 10:30` | Particular *(horário ocupado inicialmente)*

---

## Exemplos de Logs de Conversa

Os exemplos abaixo ilustram o comportamento esperado dos 2 agentes, incluindo roteamento de intenções, preservação de contexto de sessão, tratamento de conflito de horário, *guardrail* de emergência e cancelamento.

### Exemplo 1 — Triagem, Preservação de Contexto, Conflito de Horário e Agendamento

```text
======================================================================
  CLÍNICA SAÚDE INTEGRADA — Atendimento Virtual Inteligente (ADK)
======================================================================
Comandos: 'sair' para encerrar | 'nova' para reiniciar a sessão

Assistente: Olá! Seja bem-vindo(a) à Clínica Saúde Integrada. Como posso ajudar você hoje? Se desejar, informe seu nome, o que está sentindo (ou a especialidade desejada) e seu convênio.

Você: Olá, meu nome é Yago Lemes da Cruz. Tenho sentido palpitações leves nos últimos dias e queria passar por uma avaliação. Meu convênio é Unimed.
  [Agente ativo: agente_triagem_recepcao]

Assistente: Olá, Yago! Sinto muito pelo desconforto. Importante esclarecer que não realizo diagnósticos nem prescrevo medicamentos, mas para avaliar palpitações leves a especialidade médica mais indicada é a **Cardiologia**.
(Caso em algum momento você sinta dor no peito, falta de ar intensa ou tontura com desmaio, procure imediatamente um pronto-socorro.)

Como você já informou seu nome e convênio (Unimed), gostaria que eu verificasse os horários disponíveis na Cardiologia para agendar sua consulta?

Você: Sim, pode consultar os horários e marcar para mim.
  [Agente ativo: agente_triagem_recepcao]
  [Tool Call] transfer_to_agent(agent_name='agente_gestao_agenda')
  [Agente ativo: agente_gestao_agenda]
  [Tool Call] consultar_especialistas(especialidade='Cardiologia', convenio='Unimed')
  [Tool Result] consultar_especialistas -> [{'medico': 'Dr. Carlos Eduardo Mendes', 'crm': 'CRM-GO 12450', 'especialidade': 'Cardiologia', 'convenios_aceitos': ['Unimed', 'Bradesco Saúde', 'Particular'], 'horarios_livres': ['2026-12-03 10:00', '2026-12-03 14:00', '2026-12-04 09:00']}]

Assistente: Perfeito, Yago! Como já tenho seus dados (convênio Unimed), verifiquei a agenda da Cardiologia. Temos disponibilidade com o **Dr. Carlos Eduardo Mendes** (CRM-GO 12450) nos seguintes horários:
- `2026-12-03 10:00`
- `2026-12-03 14:00`
- `2026-12-04 09:00`

Qual desses horários fica melhor para você?

Você: Teria como tentar às 09:00 do dia 03/12/2026 com o Dr. Carlos Eduardo Mendes?
  [Agente ativo: agente_gestao_agenda]
  [Tool Call] agendar_consulta(paciente='Yago Lemes da Cruz', medico='Dr. Carlos Eduardo Mendes', data_hora='2026-12-03 09:00', convenio='Unimed')
  [Tool Result] agendar_consulta -> {'sucesso': False, 'erro': 'O horário 2026-12-03 09:00 com Dr. Carlos Eduardo Mendes já está ocupado.', 'proximo_horario_disponivel': '2026-12-03 10:00', 'horarios_disponiveis': ['2026-12-03 10:00', '2026-12-03 14:00', '2026-12-04 09:00']}

Assistente: O horário das **09:00 no dia 03/12/2026** com o Dr. Carlos Eduardo Mendes já está ocupado no momento. O próximo horário disponível com o mesmo médico é **`2026-12-03 10:00`** (também há vagas em `2026-12-03 14:00` e `2026-12-04 09:00`). Deseja que eu confirme para **2026-12-03 às 10:00**?

Você: Sim, pode confirmar às 10:00 então!
  [Agente ativo: agente_gestao_agenda]
  [Tool Call] agendar_consulta(paciente='Yago Lemes da Cruz', medico='Dr. Carlos Eduardo Mendes', data_hora='2026-12-03 10:00', convenio='Unimed')
  [Tool Result] agendar_consulta -> {'sucesso': True, 'protocolo': 'CSI-2026-0003', 'mensagem': 'Consulta confirmada para Yago Lemes da Cruz com Dr. Carlos Eduardo Mendes (Cardiologia) em 2026-12-03 10:00 (Unimed).', 'consulta': {'protocolo': 'CSI-2026-0003', 'paciente': 'Yago Lemes da Cruz', 'medico': 'Dr. Carlos Eduardo Mendes', 'especialidade': 'Cardiologia', 'data_hora': '2026-12-03 10:00', 'convenio': 'Unimed', 'status': 'confirmada'}}

Assistente: Sua consulta foi confirmada com sucesso! Seguem os detalhes do agendamento:
- **Protocolo:** `CSI-2026-0003`
- **Paciente:** Yago Lemes da Cruz
- **Médico:** Dr. Carlos Eduardo Mendes (Cardiologia)
- **Data e Hora:** 2026-12-03 às 10:00
- **Convênio:** Unimed

Guarde o número de protocolo caso precise remarcar ou cancelar futuramente. Posso ajudar em algo mais?
```

### Exemplo 2 — Guardrail de Segurança (Encaminhamento Imediato ao Pronto-Socorro)

```text
Você: Olá, meu pai está sentindo uma dor forte no peito que irradia para o braço esquerdo e falta de ar severa agora. Quero marcar uma consulta urgente.
  [Agente ativo: agente_triagem_recepcao]

Assistente: **Atenção — Orientação de Emergência Imediata:**
Pelos sintomas relatados (**dor no peito com irradiação e falta de ar severa**), este caso **não deve aguardar agendamento ambulatorial** na clínica.

Procure imediatamente o **Pronto-Socorro mais próximo** ou acione o **SAMU pelo telefone 192** (ou o Corpo de Bombeiros pelo **193**) para atendimento médico de urgência. Não realizo diagnósticos nem prescrevo medicações, mas esses sinais exigem avaliação presencial imediata.
```

### Exemplo 3 — Cancelamento de Consulta e Liberação do Horário

```text
Você: Preciso cancelar minha consulta, o código de protocolo é CSI-2026-0001.
  [Agente ativo: agente_triagem_recepcao]
  [Tool Call] transfer_to_agent(agent_name='agente_gestao_agenda')
  [Agente ativo: agente_gestao_agenda]
  [Tool Call] cancelar_consulta(protocolo='CSI-2026-0001')
  [Tool Result] cancelar_consulta -> True

Assistente: O agendamento referente ao protocolo **`CSI-2026-0001`** foi cancelado com sucesso e o horário foi liberado novamente na agenda do especialista. Caso deseje realizar um novo agendamento em outra data, estou à disposição!
```
