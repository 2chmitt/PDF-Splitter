from __future__ import annotations

from tkinter import simpledialog


def ask_password(parent, filename: str) -> str | None:
    return simpledialog.askstring("PDF protegido", f"Digite a senha de {filename}:", show="•", parent=parent)


def ask_range(parent, current: str) -> str | None:
    return simpledialog.askstring("Intervalo de páginas", "Informe páginas (ex.: 1-50,70-90 ou todas):", initialvalue=current, parent=parent)
