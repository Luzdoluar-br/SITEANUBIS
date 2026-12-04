"""Material público de cada projeto. É a ÚNICA fonte para o site e para as mensagens da Kiza: cada projeto só fala do que é seu.
Aqui só entra conteúdo que já é público. Convites vêm do ambiente (CONVITE_VULPUS, CONVITE_SONHE, CONVITE_ANUBIS), nunca do código."""
from __future__ import annotations

import os

PERFIS: dict[str, dict] = {
    "anubis": {
        "nome": "ANÚBIS", "simbolo": "☥", "papel": "Organização matriz", "cor": "#F5B942",
        "frase": "O núcleo que administra, conecta e coordena os projetos do ecossistema.",
        "resumo": ("A ANÚBIS é a organização central: concentra a administração, o atendimento, os processos disciplinares, as parcerias e a "
                   "documentação dos projetos. Os projetos mantêm a própria identidade; a ANÚBIS cuida da estrutura que os sustenta."),
        "destaques": ["Equipe administrativa única para todos os projetos", "Atendimento e cortes centralizados", "Programa oficial de parcerias",
                      "Registros, auditoria e decisões documentadas"],
    },
    "vulpus": {
        "nome": "VULPUS", "simbolo": "🦊", "papel": "Comunidade e servidor Minecraft", "cor": "#E0902B",
        "frase": "Uma comunidade de Minecraft Bedrock guiada por raposas, com a Kiza como mascote.",
        "resumo": ("A VULPUS é uma comunidade de Minecraft com atmosfera quente e medieval, tema de raposas (kitsune) e a Kiza Misuchi como mascote. "
                   "Tem servidor próprio, economia, clãs, eventos, sorteios, chat de voz por proximidade e uma comunidade ativa no Discord."),
        "destaques": ["Servidor de Minecraft Bedrock", "Economia, loja e clãs", "Chat de voz por proximidade", "Eventos, sorteios e a mascote Kiza"],
    },
    "sonhe": {
        "nome": "SONHE", "simbolo": "🌙", "papel": "Comunidade e universo narrativo", "cor": "#9B8CD9",
        "frase": "Um subúrbio onírico, nostálgico e misterioso, para explorar sem pressa.",
        "resumo": ("O SONHE é uma comunidade com universo narrativo próprio: um subúrbio de sonho, expedições, registros de campo e a Madotsuki, "
                   "que acompanha quem passa por lá. Atmosfera onírica, calma e um pouco estranha, sem perder o convite à descoberta."),
        "destaques": ["Universo narrativo e exploração", "Expedições e relatórios de campo", "Diário de sonhos e a Madotsuki", "Servidor de Minecraft com identidade própria"],
    },
}


def convite(projeto: str) -> str:
    return (os.environ.get(f"CONVITE_{projeto.upper()}") or "").strip()


def perfil_publico(projeto: str) -> dict:
    p = dict(PERFIS[projeto])
    p["slug"] = projeto
    p["convite"] = convite(projeto)
    return p


def mensagem_campanha(projeto: str, modalidade: str, parceiro: str, extra: str = "", mencao_mutua: bool = False) -> dict:
    """Texto que a Kiza publica. Normal = padronizada; mega = apresentação ampliada, com a mensagem do administrador e, se marcado, menção mútua.
    Devolve {titulo, descricao, campos:[(nome, valor)], rodape, cor} (a Kiza monta o embed; o painel mostra como prévia)."""
    p = PERFIS[projeto]
    link = convite(projeto)
    campos = [("Em uma frase", p["frase"])]
    if modalidade == "mega":
        campos.append(("O que você encontra", "\n".join(f"• {d}" for d in p["destaques"])))
        desc = p["resumo"]
        if extra:
            desc = f"{extra.strip()}\n\n{desc}"
        if mencao_mutua:
            campos.append(("Parceria", f"Obrigada, **{parceiro}**, pela parceria. Vale conhecer o servidor deles também."))
        titulo = f"{p['simbolo']} {p['nome']} · mega parceria com {parceiro}"
    else:
        desc = p["frase"] if not extra else f"{p['frase']}\n\n{extra.strip()}"
        campos = [("Sobre", p["papel"])]
        titulo = f"{p['simbolo']} {p['nome']} · parceria"
    if link:
        campos.append(("Entrar", link))
    return {"titulo": titulo, "descricao": desc[:1800], "campos": [(n, v[:900]) for n, v in campos],
            "rodape": "Mensagem enviada pela Solaris a pedido da ANÚBIS. Pare de receber: fale com a equipe do seu servidor.", "cor": p["cor"]}
