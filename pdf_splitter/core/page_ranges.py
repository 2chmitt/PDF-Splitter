from __future__ import annotations

import re


class PageRangeError(ValueError):
    """Intervalo de páginas inválido para o documento."""


def parse_page_range(expression: str, total_pages: int) -> list[int]:
    """Converte uma seleção 1-based em índices 0-based únicos e ordenados."""
    if total_pages < 1:
        raise PageRangeError("O PDF não possui páginas.")
    value = expression.strip().lower()
    if not value:
        raise PageRangeError("Informe um intervalo de páginas.")
    if value in {"todas", "todos"}:
        return list(range(total_pages))
    if not re.fullmatch(r"[0-9,\-\s]+", value):
        raise PageRangeError("Use apenas números, vírgulas e hífens (ou 'todas').")
    selected: set[int] = set()
    for raw_token in value.split(","):
        token = raw_token.strip()
        if not token:
            raise PageRangeError("Há um item vazio no intervalo.")
        if "-" in token:
            if token.count("-") != 1:
                raise PageRangeError(f"Intervalo inválido: {token}.")
            start_text, end_text = (item.strip() for item in token.split("-"))
            if not start_text or not end_text:
                raise PageRangeError(f"Intervalo inválido: {token}.")
            start, end = int(start_text), int(end_text)
            if start > end:
                raise PageRangeError(f"O intervalo {token} está invertido.")
            numbers = range(start, end + 1)
        else:
            numbers = (int(token),)
        for page in numbers:
            if page < 1:
                raise PageRangeError("A numeração de páginas começa em 1.")
            if page > total_pages:
                raise PageRangeError(
                    f"A página {page} não existe; o PDF possui {total_pages} páginas."
                )
            selected.add(page - 1)
    return sorted(selected)


def contiguous_groups(pages: list[int]) -> list[list[int]]:
    """Mantém lacunas como blocos distintos, evitando incluir páginas não escolhidas."""
    if not pages:
        return []
    groups = [[pages[0]]]
    for page in pages[1:]:
        if page == groups[-1][-1] + 1:
            groups[-1].append(page)
        else:
            groups.append([page])
    return groups


def describe_pages(pages: list[int]) -> str:
    display = [page + 1 for page in pages]
    if display and display == list(range(display[0], display[-1] + 1)):
        return str(display[0]) if len(display) == 1 else f"{display[0]}-{display[-1]}"
    return ",".join(map(str, display))
