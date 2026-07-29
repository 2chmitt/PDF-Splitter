from __future__ import annotations

from pdf_splitter.gui.main_window import MainWindow
from pdf_splitter.utils.logging_config import configure_logging


def main() -> None:
    configure_logging()
    MainWindow().run()


if __name__ == "__main__":
    main()
