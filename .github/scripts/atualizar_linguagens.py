#!/usr/bin/env python3
"""Recalcula a participação das linguagens e regrava o bloco do README.

Usa a medição que o GitHub já faz em cada repositório (Linguist), inclusive
nos privados. O token só lê. Nomes de repositório não vão para o README nem
para a saída do processo.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

INICIO = "<!-- LINGUAGENS:INICIO -->"
FIM = "<!-- LINGUAGENS:FIM -->"
API = "https://api.github.com"
README = "README.md"
LIMITE = 8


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


def linhas(totais: dict[str, int]) -> list[str]:
    ordenadas = sorted(totais.items(), key=lambda item: item[1], reverse=True)
    total = sum(valor for _, valor in ordenadas)
    principais = ordenadas[:LIMITE]
    restante = total - sum(valor for _, valor in principais)
    def percentual(valor: int) -> str:
        return f"{valor * 100 / total:.1f}".replace(".", ",") + "%"

    blocos = []
    for linguagem, valor in principais:
        blocos.append(f"| {linguagem} | {percentual(valor)} |")
    if restante > 0:
        blocos.append(f"| Outras | {percentual(restante)} |")
    return blocos


def renderizar(totais: dict[str, int]) -> str:
    agora = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d %b %Y").lower()
    corpo = "\n".join(
        [
            "| Linguagem | Participação |",
            "| --- | ---: |",
            *linhas(totais),
            "",
            f"Atualizado em {agora}.",
        ]
    )
    return corpo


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
    novo = aplicar(open(README, encoding="utf-8").read(), renderizar(somar(token)))
    if novo is None:
        print("Proporção inalterada.")
        return
    with open(README, "w", encoding="utf-8") as arquivo:
        arquivo.write(novo)
    print("README atualizado.")


if __name__ == "__main__":
    main()
