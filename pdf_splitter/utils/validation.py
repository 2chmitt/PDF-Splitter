from __future__ import annotations

from decimal import Decimal, InvalidOperation

BYTES_PER_MB = 1_000_000


def parse_megabytes(value: str) -> int:
    try:
        amount = Decimal(value.strip().replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError("Informe um tamanho válido, por exemplo 19 ou 18,5.") from exc
    if not amount.is_finite() or amount <= 0:
        raise ValueError("O tamanho máximo deve ser maior que zero.")
    return int(amount * BYTES_PER_MB)


def format_mb(size: int) -> str:
    return f"{size / BYTES_PER_MB:.2f} MB"
