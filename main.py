"""Limpiador de archivos para QAs - aplicación de escritorio.

Ejecuta ``python main.py`` para abrir la interfaz gráfica.
"""
from __future__ import annotations

import tkinter as tk
from datetime import datetime, timedelta
from tkinter import filedialog, messagebox, ttk
from typing import List

from cleaner import delete_files
from config import (
    DEFAULT_KEEP_PATTERNS,
    DEFAULT_TRASH_EXTENSIONS,
    DEFAULT_TRASH_PATTERNS,
    AppConfig,
)
from scanner import Candidate, scan

CHECK_ON = "\u2611"  # ☑
CHECK_OFF = "\u2610"  # ☐


def _human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.config = AppConfig.load()
        self.candidates: List[Candidate] = []

        root.title("Limpiador de archivos QA")
        root.geometry("980x680")
        root.minsize(820, 540)

        self._build_ui()
        self._refresh_folders()
        self._schedule_daily_reminder()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_folders = ttk.Frame(self.notebook)
        self.tab_rules = ttk.Frame(self.notebook)
        self.tab_cleanup = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_folders, text="1. Carpetas")
        self.notebook.add(self.tab_rules, text="2. Reglas")
        self.notebook.add(self.tab_cleanup, text="3. Revisar y limpiar")

        self._build_folders_tab()
        self._build_rules_tab()
        self._build_cleanup_tab()

    # ------------------------------------------------------ Folders tab
    def _build_folders_tab(self) -> None:
        frame = self.tab_folders

        ttk.Label(
            frame,
            text=(
                "Agrega las carpetas donde acumulas basura del día a día "
                "(capturas, videos, reportes descargados, etc.)."
            ),
            wraplength=900,
            justify="left",
        ).pack(anchor="w", padx=12, pady=(12, 6))

        list_frame = ttk.Frame(frame)
        list_frame.pack(fill="both", expand=True, padx=12, pady=6)

        self.folders_listbox = tk.Listbox(list_frame, selectmode="extended", height=12)
        self.folders_listbox.pack(side="left", fill="both", expand=True)

        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.folders_listbox.yview)
        sb.pack(side="right", fill="y")
        self.folders_listbox.configure(yscrollcommand=sb.set)

        btns = ttk.Frame(frame)
        btns.pack(fill="x", padx=12, pady=10)
        ttk.Button(btns, text="Agregar carpeta…", command=self._add_folder).pack(side="left")
        ttk.Button(btns, text="Quitar seleccionadas", command=self._remove_folder).pack(side="left", padx=6)

    def _add_folder(self) -> None:
        folder = filedialog.askdirectory(title="Selecciona la carpeta a monitorear")
        if not folder:
            return
        if folder in self.config.folders:
            messagebox.showinfo("Aviso", "Esa carpeta ya está en la lista.")
            return
        self.config.folders.append(folder)
        self.config.save()
        self._refresh_folders()

    def _remove_folder(self) -> None:
        sel = list(self.folders_listbox.curselection())
        if not sel:
            return
        for idx in sorted(sel, reverse=True):
            del self.config.folders[idx]
        self.config.save()
        self._refresh_folders()

    def _refresh_folders(self) -> None:
        self.folders_listbox.delete(0, "end")
        for f in self.config.folders:
            self.folders_listbox.insert("end", f)

    # -------------------------------------------------------- Rules tab
    def _build_rules_tab(self) -> None:
        frame = self.tab_rules

        top = ttk.Frame(frame)
        top.pack(fill="x", padx=12, pady=(12, 6))

        ttk.Label(top, text="Antigüedad mínima (días):").grid(row=0, column=0, sticky="w")
        self.age_var = tk.IntVar(value=self.config.min_age_days)
        ttk.Spinbox(top, from_=0, to=365, textvariable=self.age_var, width=5).grid(row=0, column=1, padx=(4, 16))

        self.recursive_var = tk.BooleanVar(value=self.config.recursive)
        ttk.Checkbutton(top, text="Incluir subcarpetas", variable=self.recursive_var).grid(row=0, column=2, padx=4)

        self.recycle_var = tk.BooleanVar(value=self.config.use_recycle_bin)
        ttk.Checkbutton(
            top,
            text="Enviar a la papelera (recomendado, reversible)",
            variable=self.recycle_var,
        ).grid(row=0, column=3, padx=12)

        self.strict_var = tk.BooleanVar(value=self.config.require_pattern_match)
        ttk.Checkbutton(
            top,
            text="Modo estricto (extensión Y palabra en el nombre)",
            variable=self.strict_var,
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))

        # Recordatorio diario
        rem = ttk.Frame(frame)
        rem.pack(fill="x", padx=12, pady=(6, 6))
        self.reminder_var = tk.BooleanVar(value=self.config.daily_reminder)
        ttk.Checkbutton(
            rem,
            text="Recordarme escanear al final del día a las",
            variable=self.reminder_var,
        ).pack(side="left")
        self.reminder_time_var = tk.StringVar(value=self.config.reminder_time)
        ttk.Entry(rem, textvariable=self.reminder_time_var, width=7).pack(side="left", padx=6)
        ttk.Label(rem, text="(formato HH:MM, 24h — solo si la app está abierta)").pack(side="left")

        # Tres columnas con los patrones
        cols = ttk.Frame(frame)
        cols.pack(fill="both", expand=True, padx=12, pady=6)

        self.ext_text = self._make_pattern_column(
            cols, "Extensiones a considerar basura", self.config.trash_extensions
        )
        self.trash_text = self._make_pattern_column(
            cols, "Palabras en el nombre (basura)", self.config.trash_patterns
        )
        self.keep_text = self._make_pattern_column(
            cols, "Palabras a conservar (nunca borrar)", self.config.keep_patterns
        )

        btns = ttk.Frame(frame)
        btns.pack(fill="x", padx=12, pady=12)
        ttk.Button(btns, text="Guardar reglas", command=self._save_rules).pack(side="left")
        ttk.Button(btns, text="Restaurar valores por defecto", command=self._restore_defaults).pack(side="left", padx=6)

    def _make_pattern_column(self, parent: tk.Widget, title: str, initial: List[str]) -> tk.Text:
        col = ttk.LabelFrame(parent, text=title)
        col.pack(side="left", fill="both", expand=True, padx=4)
        ttk.Label(col, text="(una entrada por línea, sin distinguir mayúsculas)").pack(anchor="w", padx=5, pady=(4, 0))
        text = tk.Text(col, height=14, width=28, undo=True)
        text.pack(fill="both", expand=True, padx=5, pady=5)
        text.insert("1.0", "\n".join(initial))
        return text

    def _save_rules(self) -> None:
        try:
            self.config.min_age_days = max(0, int(self.age_var.get()))
        except (tk.TclError, ValueError):
            self.config.min_age_days = 1

        self.config.recursive = bool(self.recursive_var.get())
        self.config.use_recycle_bin = bool(self.recycle_var.get())
        self.config.require_pattern_match = bool(self.strict_var.get())
        self.config.daily_reminder = bool(self.reminder_var.get())

        time_str = self.reminder_time_var.get().strip()
        if self._valid_time(time_str):
            self.config.reminder_time = time_str
        else:
            messagebox.showwarning("Hora inválida", "Usa el formato HH:MM (por ejemplo 18:30).")
            return

        self.config.trash_extensions = self._text_lines(self.ext_text)
        self.config.trash_patterns = self._text_lines(self.trash_text)
        self.config.keep_patterns = self._text_lines(self.keep_text)
        self.config.save()
        self._schedule_daily_reminder()
        messagebox.showinfo("Reglas", "Reglas guardadas correctamente.")

    @staticmethod
    def _valid_time(value: str) -> bool:
        try:
            datetime.strptime(value, "%H:%M")
            return True
        except ValueError:
            return False

    @staticmethod
    def _text_lines(text: tk.Text) -> List[str]:
        return [line.strip() for line in text.get("1.0", "end").splitlines() if line.strip()]

    def _restore_defaults(self) -> None:
        if not messagebox.askyesno("Restaurar", "¿Restaurar los patrones por defecto?"):
            return
        for widget, data in (
            (self.ext_text, DEFAULT_TRASH_EXTENSIONS),
            (self.trash_text, DEFAULT_TRASH_PATTERNS),
            (self.keep_text, DEFAULT_KEEP_PATTERNS),
        ):
            widget.delete("1.0", "end")
            widget.insert("1.0", "\n".join(data))
        self.age_var.set(1)
        self.recursive_var.set(True)
        self.recycle_var.set(True)
        self.strict_var.set(False)

    # ------------------------------------------------------ Cleanup tab
    def _build_cleanup_tab(self) -> None:
        frame = self.tab_cleanup

        top = ttk.Frame(frame)
        top.pack(fill="x", padx=12, pady=(12, 6))
        ttk.Button(top, text="Escanear ahora", command=self._run_scan).pack(side="left")
        self.status_var = tk.StringVar(value="Listo. Presiona 'Escanear ahora' para revisar candidatos.")
        ttk.Label(top, textvariable=self.status_var, foreground="#555").pack(side="left", padx=10)

        middle = ttk.Frame(frame)
        middle.pack(fill="both", expand=True, padx=12, pady=6)

        columns = ("name", "folder", "size", "modified", "reason")
        self.tree = ttk.Treeview(
            middle, columns=columns, show="tree headings", selectmode="extended"
        )
        self.tree.heading("#0", text="Borrar")
        self.tree.heading("name", text="Archivo")
        self.tree.heading("folder", text="Carpeta")
        self.tree.heading("size", text="Tamaño")
        self.tree.heading("modified", text="Modificado")
        self.tree.heading("reason", text="Motivo")

        self.tree.column("#0", width=60, stretch=False, anchor="center")
        self.tree.column("name", width=220)
        self.tree.column("folder", width=270)
        self.tree.column("size", width=80, anchor="e")
        self.tree.column("modified", width=140)
        self.tree.column("reason", width=160)

        vsb = ttk.Scrollbar(middle, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.bind("<Button-1>", self._tree_click)
        self.tree.bind("<Double-1>", self._tree_double_click)
        self.tree.bind("<space>", self._tree_toggle_selected)

        bottom = ttk.Frame(frame)
        bottom.pack(fill="x", padx=12, pady=10)

        ttk.Button(bottom, text="Marcar todos", command=lambda: self._set_all(True)).pack(side="left")
        ttk.Button(bottom, text="Desmarcar todos", command=lambda: self._set_all(False)).pack(side="left", padx=6)

        self.summary_var = tk.StringVar(value="")
        ttk.Label(bottom, textvariable=self.summary_var).pack(side="left", padx=14)

        ttk.Button(
            bottom,
            text="Eliminar seleccionados",
            command=self._confirm_delete,
        ).pack(side="right")

    # ------------------------------------------------------- Tree helpers
    def _item_checked(self, item: str) -> bool:
        return self.tree.item(item, "text") == CHECK_ON

    def _set_item_checked(self, item: str, checked: bool) -> None:
        self.tree.item(item, text=CHECK_ON if checked else CHECK_OFF)

    def _tree_click(self, event: tk.Event) -> None:
        region = self.tree.identify_region(event.x, event.y)
        col = self.tree.identify_column(event.x)
        if region == "tree" or col == "#0":
            item = self.tree.identify_row(event.y)
            if item:
                self._set_item_checked(item, not self._item_checked(item))
                self._update_summary()

    def _tree_double_click(self, event: tk.Event) -> None:
        # Abrir la carpeta del archivo en el explorador si se hace doble click en la fila
        item = self.tree.identify_row(event.y)
        if not item:
            return
        idx = self.tree.index(item)
        try:
            candidate = self.candidates[idx]
        except IndexError:
            return
        self._open_in_file_manager(candidate.path)

    def _tree_toggle_selected(self, _event: tk.Event) -> str:
        for item in self.tree.selection():
            self._set_item_checked(item, not self._item_checked(item))
        self._update_summary()
        return "break"

    def _set_all(self, checked: bool) -> None:
        for item in self.tree.get_children():
            self._set_item_checked(item, checked)
        self._update_summary()

    def _update_summary(self) -> None:
        total = len(self.candidates)
        total_size = sum(c.size for c in self.candidates)
        selected_size = 0
        selected_count = 0
        for item, cand in zip(self.tree.get_children(), self.candidates):
            if self._item_checked(item):
                selected_count += 1
                selected_size += cand.size
        self.summary_var.set(
            f"{selected_count}/{total} seleccionados — "
            f"{_human_size(selected_size)} de {_human_size(total_size)} a liberar"
        )

    # --------------------------------------------------------------- Scan
    def _run_scan(self) -> None:
        if not self.config.folders:
            messagebox.showwarning(
                "Sin carpetas",
                "Primero agrega carpetas a monitorear en la pestaña 'Carpetas'.",
            )
            self.notebook.select(self.tab_folders)
            return

        self.status_var.set("Escaneando…")
        self.root.update_idletasks()

        try:
            self.candidates = scan(self.config)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Error al escanear", str(exc))
            self.status_var.set("Error al escanear")
            return

        self.candidates.sort(key=lambda c: c.modified)

        for item in self.tree.get_children():
            self.tree.delete(item)

        for c in self.candidates:
            self.tree.insert(
                "",
                "end",
                text=CHECK_ON,
                values=(
                    c.path.name,
                    str(c.path.parent),
                    _human_size(c.size),
                    c.modified.strftime("%Y-%m-%d %H:%M"),
                    c.matched_reason,
                ),
            )

        if not self.candidates:
            self.status_var.set("No se encontraron archivos basura con las reglas actuales.")
        else:
            self.status_var.set(
                f"Escaneo completado: {len(self.candidates)} archivos candidatos. "
                "Revisa la lista y desmarca cualquiera que quieras conservar."
            )
        self._update_summary()
        self.notebook.select(self.tab_cleanup)

    def _confirm_delete(self) -> None:
        selected: List[Candidate] = []
        for item, cand in zip(self.tree.get_children(), self.candidates):
            if self._item_checked(item):
                selected.append(cand)

        if not selected:
            messagebox.showinfo("Nada seleccionado", "No hay archivos marcados para borrar.")
            return

        total_size = sum(c.size for c in selected)
        action = "Mover a la papelera" if self.config.use_recycle_bin else "Borrar DEFINITIVAMENTE"
        reversible = (
            "Podrás restaurarlos desde la papelera si te arrepientes."
            if self.config.use_recycle_bin
            else "Esta acción NO se puede deshacer."
        )
        if not messagebox.askyesno(
            "Confirmar",
            f"{action} {len(selected)} archivo(s) "
            f"({_human_size(total_size)})?\n\n{reversible}",
        ):
            return

        deleted, errors, used_recycle = delete_files(
            (c.path for c in selected),
            use_recycle_bin=self.config.use_recycle_bin,
        )

        summary_lines = [f"Archivos procesados: {len(deleted)} de {len(selected)}"]
        if self.config.use_recycle_bin and not used_recycle:
            summary_lines.append(
                "Aviso: el paquete 'send2trash' no está instalado, "
                "por lo que los archivos se borraron definitivamente. "
                "Instálalo con: pip install send2trash"
            )
        if errors:
            summary_lines.append(f"Errores: {len(errors)}")
            for p, err in errors[:5]:
                summary_lines.append(f"  • {p.name}: {err}")
            if len(errors) > 5:
                summary_lines.append(f"  …y {len(errors) - 5} más")

        messagebox.showinfo("Resultado", "\n".join(summary_lines))
        # Re-escanear para refrescar la lista
        self._run_scan()

    # ------------------------------------------------------- Utilidades
    @staticmethod
    def _open_in_file_manager(path) -> None:
        import os
        import subprocess
        import sys

        target = str(path.parent if path.is_file() else path)
        try:
            if sys.platform.startswith("win"):
                os.startfile(target)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", target])
            else:
                subprocess.Popen(["xdg-open", target])
        except Exception:
            pass

    # -------------------------------------------------- Recordatorio diario
    def _schedule_daily_reminder(self) -> None:
        # Cancelar el recordatorio anterior si lo hubiera
        previous = getattr(self, "_reminder_after_id", None)
        if previous is not None:
            try:
                self.root.after_cancel(previous)
            except Exception:
                pass
            self._reminder_after_id = None

        if not self.config.daily_reminder:
            return
        try:
            hh, mm = map(int, self.config.reminder_time.split(":"))
        except ValueError:
            return
        now = datetime.now()
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        delay_ms = max(1000, int((target - now).total_seconds() * 1000))
        self._reminder_after_id = self.root.after(delay_ms, self._fire_daily_reminder)

    def _fire_daily_reminder(self) -> None:
        self._reminder_after_id = None
        try:
            self.root.bell()
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            if messagebox.askyesno(
                "Final del día",
                "Es hora de revisar los archivos acumulados del día. ¿Escanear ahora?",
            ):
                self._run_scan()
        finally:
            # Re-programar para mañana
            self._schedule_daily_reminder()


def main() -> None:
    root = tk.Tk()
    try:
        # Estilo moderno si está disponible
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except Exception:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
