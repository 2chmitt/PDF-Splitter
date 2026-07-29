from __future__ import annotations

import logging
import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from pdf_splitter.core.models import CompressionMode, PdfJob, ProcessingOptions
from pdf_splitter.core.page_ranges import PageRangeError, parse_page_range
from pdf_splitter.core.pdf_processor import PdfPasswordError, PdfProcessor, ProcessingCancelled, inspect_pdf
from pdf_splitter.gui.dialogs import ask_password, ask_range
from pdf_splitter.gui.styles import apply_styles
from pdf_splitter.utils.file_utils import ensure_writable_directory
from pdf_splitter.utils.report import write_report
from pdf_splitter.utils.validation import format_mb, parse_megabytes

LOGGER = logging.getLogger(__name__)


class MainWindow:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Divisor PDF")
        self.root.geometry("1050x760")
        self.root.minsize(880, 650)
        apply_styles(self.root)
        self.jobs: dict[str, PdfJob] = {}
        self.messages: queue.Queue[tuple] = queue.Queue()
        self.cancel_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.output_var = tk.StringVar()
        self.limit_var = tk.StringVar(value="19")
        self.mode_var = tk.StringVar(value=CompressionMode.LOSSLESS.value)
        self.status_var = tk.StringVar(value="Pronto para adicionar PDFs.")
        self.current_var = tk.StringVar(value="Nenhum arquivo em processamento")
        self.count_var = tk.StringVar(value="PDFs concluídos: 0 | Partes geradas: 0")
        self.open_after = tk.BooleanVar(value=True)
        self.make_report = tk.BooleanVar(value=True)
        self.overwrite = tk.BooleanVar(value=False)
        self.include_pages = tk.BooleanVar(value=True)
        self.optimize = tk.BooleanVar(value=True)
        self.remove_metadata = tk.BooleanVar(value=True)
        self.keep_navigation = tk.BooleanVar(value=True)
        self._build()
        self.root.after(100, self._poll_messages)

    def _build(self) -> None:
        container = ttk.Frame(self.root, padding=16)
        container.grid(sticky="nsew")
        self.root.rowconfigure(0, weight=1); self.root.columnconfigure(0, weight=1)
        container.columnconfigure(0, weight=1); container.rowconfigure(2, weight=1)
        ttk.Label(container, text="Divisor PDF", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(container, text="Selecione PDFs, defina páginas e gere partes dentro do limite — tudo localmente.", style="Hint.TLabel").grid(row=1, column=0, sticky="w", pady=(0, 12))

        files = ttk.LabelFrame(container, text="1. Arquivos e intervalos", padding=8)
        files.grid(row=2, column=0, sticky="nsew"); files.columnconfigure(0, weight=1); files.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(files, columns=("pages", "range", "size", "status"), show="tree headings", selectmode="extended")
        self.tree.heading("#0", text="Arquivo"); self.tree.heading("pages", text="Total de páginas")
        self.tree.heading("range", text="Intervalo"); self.tree.heading("size", text="Tamanho"); self.tree.heading("status", text="Status")
        self.tree.column("#0", width=330); self.tree.column("pages", width=110, anchor="e"); self.tree.column("range", width=150); self.tree.column("size", width=100, anchor="e")
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(files, command=self.tree.yview); scrollbar.grid(row=0, column=1, sticky="ns"); self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.bind("<Double-1>", self._edit_range)
        controls = ttk.Frame(files); controls.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Button(controls, text="Adicionar PDF", command=lambda: self._choose_files(False)).pack(side="left")
        ttk.Button(controls, text="Adicionar vários PDFs", command=lambda: self._choose_files(True)).pack(side="left", padx=6)
        ttk.Button(controls, text="Editar intervalo", command=self._edit_range).pack(side="left")
        ttk.Button(controls, text="Remover selecionado", command=self._remove).pack(side="left", padx=6)
        ttk.Button(controls, text="Limpar lista", command=self._clear).pack(side="left")

        settings = ttk.LabelFrame(container, text="2. Configurações", padding=10); settings.grid(row=3, column=0, sticky="ew", pady=10); settings.columnconfigure(1, weight=1)
        ttk.Label(settings, text="Tamanho máximo por arquivo:").grid(row=0, column=0, sticky="w")
        ttk.Entry(settings, textvariable=self.limit_var, width=10).grid(row=0, column=1, sticky="w"); ttk.Label(settings, text="MB — 19 MB dá margem para plataformas com limite de 20 MB (1 MB = 1.000.000 bytes).", style="Hint.TLabel").grid(row=0, column=1, sticky="w", padx=(90, 0))
        ttk.Label(settings, text="Pasta de saída:").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Entry(settings, textvariable=self.output_var).grid(row=1, column=1, sticky="ew", padx=(0, 6)); ttk.Button(settings, text="Selecionar pasta", command=self._choose_output).grid(row=1, column=2)
        ttk.Label(settings, text="Modo:").grid(row=2, column=0, sticky="w")
        ttk.Combobox(settings, textvariable=self.mode_var, state="readonly", values=[item.value for item in CompressionMode], width=28).grid(row=2, column=1, sticky="w")
        ttk.Label(settings, text="Sem perda preserva texto. Equilibrada/Forte rasterizam somente páginas isoladas que não couberem; isso pode perder pesquisa. Sem rasterização automática: use Sem perda.", wraplength=800, style="Hint.TLabel").grid(row=3, column=0, columnspan=3, sticky="w", pady=(3, 7))
        option_box = ttk.Frame(settings); option_box.grid(row=4, column=0, columnspan=3, sticky="w")
        for text, var in [("Abrir pasta ao concluir", self.open_after), ("Gerar relatório .txt", self.make_report), ("Sobrescrever existentes", self.overwrite), ("Incluir páginas no nome", self.include_pages), ("Tentar otimização antes de dividir", self.optimize), ("Remover metadados", self.remove_metadata), ("Manter links e anotações", self.keep_navigation)]:
            ttk.Checkbutton(option_box, text=text, variable=var).pack(side="left", padx=(0, 9))

        progress = ttk.LabelFrame(container, text="3. Processamento", padding=10); progress.grid(row=4, column=0, sticky="ew"); progress.columnconfigure(0, weight=1)
        ttk.Label(progress, textvariable=self.current_var).grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(progress, maximum=100); self.progress.grid(row=1, column=0, sticky="ew", pady=5)
        ttk.Label(progress, textvariable=self.status_var).grid(row=2, column=0, sticky="w"); ttk.Label(progress, textvariable=self.count_var, style="Hint.TLabel").grid(row=3, column=0, sticky="w")
        buttons = ttk.Frame(container); buttons.grid(row=5, column=0, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="Abrir pasta de saída", command=self._open_output).pack(side="left")
        self.cancel_button = ttk.Button(buttons, text="Cancelar", command=self._cancel, state="disabled"); self.cancel_button.pack(side="left", padx=8)
        self.process_button = ttk.Button(buttons, text="Processar", command=self._start); self.process_button.pack(side="left")

    def _choose_files(self, multiple: bool) -> None:
        selected = filedialog.askopenfilenames(filetypes=[("Arquivos PDF", "*.pdf")]) if multiple else [filedialog.askopenfilename(filetypes=[("Arquivos PDF", "*.pdf")])]
        for name in filter(None, selected): self._add_file(Path(name))

    def _add_file(self, path: Path) -> None:
        password = None
        try:
            try: pages, size = inspect_pdf(path)
            except PdfPasswordError:
                password = ask_password(self.root, path.name)
                if password is None: return
                pages, size = inspect_pdf(path, password)
            key = str(path.resolve())
            self.jobs[key] = PdfJob(path, pages, size, f"1-{pages}", password=password)
            if self.tree.exists(key): self.tree.delete(key)
            self.tree.insert("", "end", iid=key, text=path.name, values=(pages, f"1-{pages}", format_mb(size), "Pendente"))
            if not self.output_var.get(): self.output_var.set(str(path.parent / "PDFs_divididos"))
        except Exception as exc:
            LOGGER.exception("Erro ao abrir PDF %s", path); messagebox.showerror("Não foi possível adicionar", str(exc), parent=self.root)

    def _edit_range(self, _event=None) -> None:
        selected = self.tree.selection()
        if len(selected) != 1: return
        job = self.jobs[selected[0]]; value = ask_range(self.root, job.page_range)
        if value is None: return
        try: parse_page_range(value, job.total_pages)
        except PageRangeError as exc: messagebox.showerror("Intervalo inválido", str(exc), parent=self.root); return
        job.page_range = value; values = list(self.tree.item(selected[0], "values")); values[1] = value; self.tree.item(selected[0], values=values)

    def _remove(self) -> None:
        for item in self.tree.selection(): self.tree.delete(item); self.jobs.pop(item, None)

    def _clear(self) -> None:
        for item in self.tree.get_children(): self.tree.delete(item)
        self.jobs.clear()

    def _choose_output(self) -> None:
        if selected := filedialog.askdirectory(): self.output_var.set(selected)

    def _start(self) -> None:
        try:
            if not self.jobs: raise ValueError("Adicione ao menos um PDF.")
            max_bytes = parse_megabytes(self.limit_var.get())
            output_text = self.output_var.get().strip()
            if not output_text: raise ValueError("Selecione a pasta de saída.")
            output = Path(output_text)
            ensure_writable_directory(output)
            for job in self.jobs.values(): inspect_pdf(job.path, job.password); parse_page_range(job.page_range, job.total_pages)
        except Exception as exc: messagebox.showerror("Verifique os dados", str(exc), parent=self.root); return
        options = ProcessingOptions(max_bytes, output, CompressionMode(self.mode_var.get()), self.overwrite.get(), self.include_pages.get(), self.optimize.get(), self.remove_metadata.get(), self.keep_navigation.get())
        self.cancel_event.clear(); self.process_button.configure(state="disabled"); self.cancel_button.configure(state="normal")
        generate_report = self.make_report.get()
        self.worker = threading.Thread(target=self._process_all, args=(list(self.jobs.values()), options, generate_report), daemon=True); self.worker.start()

    def _process_all(self, jobs: list[PdfJob], options: ProcessingOptions, generate_report: bool) -> None:
        started = time.monotonic(); results = []
        queued_sources = [job.path for job in jobs]
        try:
            for number, job in enumerate(jobs, 1):
                self.messages.put(("current", f"Processando {job.path.name}"))
                processor = PdfProcessor(self.cancel_event, lambda msg, done, total, n=number: self.messages.put(("progress", msg, done, total, n, len(jobs), len(results))), queued_sources)
                results.extend(processor.process(job, options))
                self.messages.put(("counts", number, sum(r.output is not None for r in results)))
            report = write_report(results, options.output_dir) if generate_report else None
            self.messages.put(("done", results, time.monotonic() - started, report, options.output_dir))
        except ProcessingCancelled: self.messages.put(("cancelled",))
        except Exception as exc: LOGGER.exception("Falha no processamento"); self.messages.put(("error", str(exc)))

    def _poll_messages(self) -> None:
        try:
            while True:
                message = self.messages.get_nowait(); kind = message[0]
                if kind == "current": self.current_var.set(message[1])
                elif kind == "progress":
                    _, text, done, total, pdf, pdf_total, parts = message; self.progress["value"] = ((pdf - 1) + done / max(total, 1)) / pdf_total * 100; self.status_var.set(text); self.count_var.set(f"PDFs concluídos: {pdf - 1} de {pdf_total} | Partes geradas: {parts}")
                elif kind == "counts": self.count_var.set(f"PDFs concluídos: {message[1]} | Partes geradas: {message[2]}")
                elif kind == "done": self._finished(*message[1:])
                elif kind == "cancelled": self._reset_buttons(); self.status_var.set("Processamento cancelado; partes já concluídas foram preservadas.")
                elif kind == "error": self._reset_buttons(); messagebox.showerror("Erro no processamento", message[1], parent=self.root)
        except queue.Empty: pass
        self.root.after(100, self._poll_messages)

    def _finished(self, results, elapsed, report, output) -> None:
        self._reset_buttons(); self.progress["value"] = 100
        generated = sum(r.output is not None for r in results); warnings = sum(bool(r.warning) for r in results); pages = sum(len(r.pages) for r in results)
        summary = f"Processamento concluído\n\nPartes geradas: {generated}\nPáginas tratadas: {pages}\nAvisos/falhas: {warnings}\nTempo: {int(elapsed)//60:02d}:{int(elapsed)%60:02d}"
        if report: summary += f"\nRelatório: {report.name}"
        self.status_var.set("Processamento concluído."); messagebox.showinfo("Concluído", summary, parent=self.root)
        if self.open_after.get(): self._open_path(output)

    def _reset_buttons(self) -> None:
        self.process_button.configure(state="normal"); self.cancel_button.configure(state="disabled")

    def _cancel(self) -> None:
        self.cancel_event.set(); self.status_var.set("Cancelamento solicitado; aguardando a gravação atual...")

    def _open_output(self) -> None:
        path = Path(self.output_var.get())
        if path.is_dir(): self._open_path(path)
        else: messagebox.showwarning("Pasta indisponível", "Selecione ou crie uma pasta de saída.", parent=self.root)

    @staticmethod
    def _open_path(path: Path) -> None:
        if os.name == "nt": os.startfile(path)  # type: ignore[attr-defined]
        else: subprocess.Popen(["xdg-open", str(path)])

    def run(self) -> None:
        self.root.mainloop()
