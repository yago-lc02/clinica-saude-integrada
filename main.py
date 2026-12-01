"""Interface CLI interativa (loop while) para o atendimento da Clínica Saúde Integrada."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid

from dotenv import load_dotenv

load_dotenv()

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from clinica_agent.agent import DEFAULT_MODEL, root_agent
from clinica_agent.database import reset_db

APP_NAME = "clinica_saude_integrada"


def _verificar_api_key() -> bool:
    """Verifica se a chave de API do Gemini está configurada no ambiente."""
    return bool(os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))


def _formatar_argumentos(args: dict | None) -> str:
    """Formata argumentos de chamada de ferramenta para exibição em log."""
    if not args:
        return ""
    return ", ".join(f"{k}={v!r}" for k, v in args.items())


async def executar_cli(mostrar_trace: bool = True) -> None:
    """Executa o loop interativo de conversa no terminal com memória de sessão ADK."""
    load_dotenv()

    if not _verificar_api_key():
        print(
            "\n[ERRO] Chave de API não encontrada.\n"
            "Configure GOOGLE_API_KEY (ou GEMINI_API_KEY) no arquivo .env ou na variável de ambiente.\n"
            "Exemplo:\n"
            "  copy .env.example .env\n"
            "  # Edite .env e informe sua GOOGLE_API_KEY\n",
            file=sys.stderr,
        )
        sys.exit(1)

    session_service = InMemorySessionService()
    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
    )

    user_id = "paciente_cli"
    session_id = f"sessao_{uuid.uuid4().hex[:8]}"
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=user_id,
        session_id=session_id,
        state={"clinica": "Clínica Saúde Integrada"},
    )

    print("=" * 70)
    print("  CLÍNICA SAÚDE INTEGRADA — Atendimento Virtual Inteligente (ADK)")
    print(f"  Modelo configurado: {DEFAULT_MODEL}")
    print("=" * 70)
    print("Comandos: 'sair' para encerrar | 'nova' para reiniciar a sessão\n")
    print(
        "Assistente: Olá! Seja bem-vindo(a) à Clínica Saúde Integrada. "
        "Como posso ajudar você hoje? Se desejar, informe seu nome, o que está "
        "sentindo (ou a especialidade desejada) e seu convênio."
    )

    while True:
        try:
            entrada = input("\nVocê: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAtendimento encerrado. Até logo!")
            break

        if not entrada:
            continue

        if entrada.lower() in {"sair", "exit", "quit"}:
            print("Assistente: Obrigado por entrar em contato com a Clínica Saúde Integrada. Até logo!")
            break

        if entrada.lower() == "nova":
            session_id = f"sessao_{uuid.uuid4().hex[:8]}"
            await session_service.create_session(
                app_name=APP_NAME,
                user_id=user_id,
                session_id=session_id,
                state={"clinica": "Clínica Saúde Integrada"},
            )
            print("[Sistema] Nova sessão iniciada com memória limpa.")
            continue

        mensagem = types.Content(role="user", parts=[types.Part(text=entrada)])
        ultimo_autor = None

        try:
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=mensagem,
            ):
                autor = getattr(event, "author", None)
                if mostrar_trace and autor and autor != "user" and autor != ultimo_autor:
                    print(f"  [Agente ativo: {autor}]")
                    ultimo_autor = autor

                erro_evento = getattr(event, "error_message", None)
                if erro_evento:
                    print(f"\n[Erro do modelo ({getattr(event, 'error_code', 'API')})]: {erro_evento}")
                    continue

                content = getattr(event, "content", None)
                if content and getattr(content, "parts", None):
                    for part in content.parts:
                        fn_call = getattr(part, "function_call", None)
                        if fn_call and mostrar_trace:
                            args_str = _formatar_argumentos(getattr(fn_call, "args", None))
                            print(f"  [Tool Call] {fn_call.name}({args_str})")

                        fn_resp = getattr(part, "function_response", None)
                        if fn_resp and mostrar_trace:
                            print(
                                f"  [Tool Result] {fn_resp.name} -> {getattr(fn_resp, 'response', None)}"
                            )

                if event.is_final_response() and content and getattr(content, "parts", None):
                    textos = [p.text for p in content.parts if getattr(p, "text", None)]
                    if textos:
                        print(f"\nAssistente: {''.join(textos)}")
        except Exception as exc:
            print(
                f"\n[Erro na chamada ao modelo '{DEFAULT_MODEL}']: {exc}\n"
                "Dica: se for instabilidade temporária (503) ou cota (429), tente novamente "
                "em alguns segundos ou ajuste GEMINI_MODEL no arquivo .env."
            )


def main() -> None:
    """Ponto de entrada da CLI."""
    parser = argparse.ArgumentParser(
        description="Atendimento virtual da Clínica Saúde Integrada (Google ADK)"
    )
    parser.add_argument(
        "--sem-trace",
        action="store_true",
        help="Oculta logs de troca de agente e chamadas de ferramentas no terminal.",
    )
    parser.add_argument(
        "--reset-db",
        action="store_true",
        help="Restaura a agenda simulada para o estado inicial antes de iniciar.",
    )
    args = parser.parse_args()

    if args.reset_db:
        reset_db()
        print("[Sistema] Agenda restaurada para o estado inicial.")

    asyncio.run(executar_cli(mostrar_trace=not args.sem_trace))


if __name__ == "__main__":
    main()
