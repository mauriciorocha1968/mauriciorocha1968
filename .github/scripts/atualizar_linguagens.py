#!/usr/bin/env python3
"""Recalcula a participação das linguagens e regrava o bloco do README.

Usa a medição que o GitHub já faz em cada repositório (Linguist), inclusive
nos privados. O token só lê. Nomes de repositório não vão para o README nem
para a saída do processo.
"""

from __future__ import annotations

import html
import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

INICIO = "<!-- LINGUAGENS:INICIO -->"
FIM = "<!-- LINGUAGENS:FIM -->"
API = "https://api.github.com"
README = "README.md"
GRAFICO = "Imagens/linguagens.svg"
LIMITE = 8
CORES = {
    "C#": "#178600",
    "Pascal": "#E3F171",
    "CSS": "#663399",
    "HTML": "#e34c26",
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "TSQL": "#e38c00",
    "PLpgSQL": "#336790",
    "SQL": "#e38c00",
    "PowerShell": "#012456",
    "Python": "#3572A5",
    "Razor": "#512bd4",
    "Outras": "#8b949e",
}


def obter(url: str, token: str):
    pedido = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "mauriciorocha1968-linguagens",
        },
    )
    try:
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            return json.load(resposta)
    except urllib.error.HTTPError as erro:
        if erro.code in (401, 403):
            raise SystemExit("O token não conseguiu ler os repositórios.") from None
        return None


def repositorios(token: str):
    pagina = 1
    while True:
        lista = obter(
            f"{API}/user/repos?per_page=100&affiliation=owner&visibility=all&page={pagina}",
            token,
        )
        if not isinstance(lista, list):
            raise SystemExit("A API não devolveu a lista de repositórios.")
        if not lista:
            break
        for repo in lista:
            if repo.get("fork") or repo.get("size", 0) == 0:
                continue
            nome = repo.get("full_name")
            if nome:
                yield nome
        if len(lista) < 100:
            break
        pagina += 1


def somar(token: str) -> dict[str, int]:
    totais: dict[str, int] = {}
    encontrados = 0
    for nome in repositorios(token):
        encontrados += 1
        linguagens = obter(f"{API}/repos/{nome}/languages", token)
        if not isinstance(linguagens, dict):
            continue
        for linguagem, bytes_codigo in linguagens.items():
            if isinstance(bytes_codigo, int):
                totais[linguagem] = totais.get(linguagem, 0) + bytes_codigo
    if encontrados == 0:
        raise SystemExit("Nenhum repositório acessível.")
    if not totais:
        raise SystemExit("Nenhuma linguagem encontrada.")
    return totais


def participacoes(totais: dict[str, int]) -> list[tuple[str, float, str]]:
    ordenadas = sorted(totais.items(), key=lambda item: item[1], reverse=True)
    total = sum(valor for _, valor in ordenadas) or 1
    principais = ordenadas[:LIMITE]
    restante = total - sum(valor for _, valor in principais)
    itens = [(nome, valor * 100 / total) for nome, valor in principais]
    if restante > 0:
        itens.append(("Outras", restante * 100 / total))
    return [
        (nome, percentual, f"{percentual:.1f}".replace(".", ",") + "%")
        for nome, percentual in itens
    ]


def grafico_svg(itens: list[tuple[str, float, str]]) -> str:
    largura = 480
    altura_linha = 32
    margem = 16
    rotulo = 112
    barra_max = 250
    altura = margem * 2 + altura_linha * max(len(itens), 1)
    partes = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" role="img">',
        f'<rect width="{largura}" height="{altura}" rx="8" fill="#161b22"/>',
    ]
    for indice, (nome, percentual, texto) in enumerate(itens):
        y = margem + indice * altura_linha
        cor = CORES.get(nome, "#8b949e")
        largura_barra = barra_max * percentual / 100
        if 0 < largura_barra < 2:
            largura_barra = 2
        nome_xml = html.escape(nome)
        texto_xml = html.escape(texto)
        partes.append(
            f'<text x="16" y="{y + 20}" fill="#e6edf3" font-family="Segoe UI, Ubuntu, sans-serif" font-size="13">{nome_xml}</text>'
        )
        partes.append(
            f'<rect x="{16 + rotulo}" y="{y + 6}" width="{barra_max}" height="16" rx="4" fill="#21262d"/>'
        )
        partes.append(
            f'<rect x="{16 + rotulo}" y="{y + 6}" width="{largura_barra:.1f}" height="16" rx="4" fill="{cor}"/>'
        )
        partes.append(
            f'<text x="{16 + rotulo + barra_max + 10}" y="{y + 19}" fill="#e6edf3" font-family="Segoe UI, Ubuntu, sans-serif" font-size="12">{texto_xml}</text>'
        )
    partes.append("</svg>")
    return "\n".join(partes) + "\n"


def renderizar(totais: dict[str, int]) -> str:
    itens = participacoes(totais)
    agora = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d %b %Y").lower()
    linhas = "\n".join(
        f"<tr><td>{html.escape(nome)}</td><td align=\"right\">{html.escape(texto)}</td></tr>"
        for nome, _, texto in itens
    )
    alternativa = html.escape(", ".join(f"{nome} {texto}" for nome, _, texto in itens))
    return "\n".join(
        [
            "<table>",
            "<tr>",
            "<td valign=\"top\">",
            "",
            "<table>",
            "<tr><th align=\"left\">Linguagem</th><th align=\"right\">Participação</th></tr>",
            linhas,
            "</table>",
            "",
            f"Atualizado em {agora}.",
            "",
            "</td>",
            "<td valign=\"top\">",
            f'<img src="Imagens/linguagens.svg" alt="{alternativa}" width="460">',
            "</td>",
            "</tr>",
            "</table>",
        ]
    )


def sem_data(bloco: str) -> str:
    return "\n".join(
        linha for linha in bloco.splitlines() if not linha.startswith("Atualizado em ")
    )


def aplicar(readme: str, bloco: str) -> str | None:
    if INICIO not in readme or FIM not in readme:
        raise SystemExit("O README não tem os marcadores de linguagens.")
    antes, resto = readme.split(INICIO, 1)
    atual, depois = resto.split(FIM, 1)
    if sem_data(atual.strip()) == sem_data(bloco):
        return None
    return f"{antes}{INICIO}\n{bloco}\n{FIM}{depois}"


def main() -> None:
    token = os.environ.get("STATS_TOKEN", "").strip()
    if not token:
        raise SystemExit("O segredo STATS_TOKEN não está configurado.")
    totais = somar(token)
    itens = participacoes(totais)
    novo = aplicar(open(README, encoding="utf-8").read(), renderizar(totais))
    svg = grafico_svg(itens)
    svg_atual = open(GRAFICO, encoding="utf-8").read() if os.path.exists(GRAFICO) else ""
    if novo is None and svg_atual == svg:
        print("Proporção inalterada.")
        return
    if novo is not None:
        with open(README, "w", encoding="utf-8") as arquivo:
            arquivo.write(novo)
    if svg_atual != svg:
        os.makedirs(os.path.dirname(GRAFICO), exist_ok=True)
        with open(GRAFICO, "w", encoding="utf-8") as arquivo:
            arquivo.write(svg)
    print("README atualizado.")


if __name__ == "__main__":
    main()
