"""Single-window personal finance tracker."""

import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import messagebox, ttk

import matplotlib

matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from finance_tracker import (
    SUPPORTED_CURRENCIES,
    TRANSACTION_TYPES,
    CurrencyConverter,
    FinanceError,
    FinanceTracker,
    categories_for,
)

DATA_FILE = Path(__file__).resolve().parent / "data" / "transactions.csv"
CHART_CHOICES = (
    "Expenses by category",
    "Income vs expenses",
)

PAGE = "#e6f4f1"
INK = "#12352f"
HEADER = "#0f5c56"
MUTED = "#5f7a76"
CARD = "#ffffff"
LINE = "#b7d6d1"
TEAL = "#0f766e"
TEAL_DARK = "#115e59"
INCOME = "#047857"
EXPENSE = "#be123c"
SELECTED = "#ccfbf1"


class FinanceApp(tk.Tk):
    """One page for transactions, totals, charts, and currency conversion."""

    def __init__(self, file_path=DATA_FILE):
        super().__init__()
        self.title("Personal Finance Tracker")
        self.geometry("1100x800")
        self.minsize(860, 680)
        self.configure(bg=PAGE)
        self.tracker = FinanceTracker(file_path)
        self.converter = CurrencyConverter()
        self.editing_id = None
        self._refreshing = False
        self._fitting_columns = False
        self._build()
        self._refresh()

    def _build(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(
            "Treeview",
            background=CARD,
            fieldbackground=CARD,
            foreground=INK,
            rowheight=30,
            font=("Helvetica", 12),
            borderwidth=0,
            indent=0,
        )
        style.configure("Item", padding=(6, 2, 6, 2))
        style.map("Treeview", background=[("selected", SELECTED)], foreground=[("selected", INK)])
        style.configure("TLabelframe", background=CARD, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
        style.configure(
            "TLabelframe.Label",
            background=HEADER,
            foreground="white",
            font=("Helvetica", 12, "bold"),
            padding=(8, 3),
        )
        style.configure("TLabel", background=CARD, foreground=INK, font=("Helvetica", 12))
        style.configure("TEntry", fieldbackground=CARD, foreground=INK)
        style.configure("TCombobox", fieldbackground=CARD, foreground=INK, background=CARD)
        style.configure("Header.TCombobox", fieldbackground=CARD, foreground=INK, background=CARD)
        style.configure("TButton", font=("Helvetica", 12), padding=6)
        style.configure("Save.TButton", background=TEAL, foreground="white", font=("Helvetica", 12, "bold"), padding=6)
        style.map("Save.TButton", background=[("active", TEAL_DARK), ("pressed", TEAL_DARK)])
        style.configure("Quiet.TButton", background="#d7efeb", foreground=INK, padding=6)
        style.map("Quiet.TButton", background=[("active", "#c5e6e1")])
        style.configure("Danger.TButton", background="#ffe4e6", foreground=EXPENSE, padding=6)
        style.map("Danger.TButton", background=[("active", "#fecdd3")])

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(2, weight=1)
        self.rowconfigure(3, weight=1)

        header = tk.Frame(self, bg=HEADER)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(
            header,
            text="Personal Finance Tracker",
            bg=HEADER,
            fg="white",
            font=("Helvetica", 20, "bold"),
        ).pack(anchor="w", padx=18, pady=(12, 0))
        tk.Label(
            header,
            text="Income, expenses, and your balance in one place",
            bg=HEADER,
            fg="#d1fae5",
            font=("Helvetica", 12),
        ).pack(anchor="w", padx=18, pady=(0, 12))

        summary = tk.Frame(self, bg=PAGE)
        summary.grid(row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=12)
        self.income_var = tk.StringVar()
        self.expense_var = tk.StringVar()
        self.balance_var = tk.StringVar()
        self._summary_card(summary, "Income", self.income_var, INCOME).pack(side="left", fill="x", expand=True, padx=(0, 10))
        self._summary_card(summary, "Expenses", self.expense_var, EXPENSE).pack(side="left", fill="x", expand=True, padx=5)
        self._summary_card(summary, "Balance", self.balance_var, TEAL).pack(side="left", fill="x", expand=True, padx=(10, 0))

        form = self._section(self, "Add or edit a transaction", row=2, column=0, sticky="nsew", padx=(16, 8), pady=8)
        self.type_var = tk.StringVar(value="Expense")
        self.amount_var = tk.StringVar()
        self.category_var = tk.StringVar()
        self.date_var = tk.StringVar(value=date.today().isoformat())
        self._field(form, "Type", 0)
        self.type_box = ttk.Combobox(
            form, textvariable=self.type_var, values=TRANSACTION_TYPES, state="readonly", width=28
        )
        self.type_box.grid(row=0, column=1, sticky="ew", padx=8, pady=4)
        self.type_box.bind("<<ComboboxSelected>>", self._sync_categories)
        self._field(form, "Amount (EUR)", 1)
        amount_check = (self.register(self._amount_key), "%P", "%s")
        ttk.Entry(
            form, textvariable=self.amount_var, width=30, validate="key", validatecommand=amount_check
        ).grid(row=1, column=1, sticky="ew", padx=8, pady=4)
        self._field(form, "Category", 2)
        self.category_box = ttk.Combobox(form, textvariable=self.category_var, state="readonly", width=28)
        self.category_box.grid(row=2, column=1, sticky="ew", padx=8, pady=4)
        self._field(form, "Date", 3)
        ttk.Entry(form, textvariable=self.date_var, width=30).grid(row=3, column=1, sticky="ew", padx=8, pady=4)
        form.columnconfigure(1, weight=1)
        self._sync_categories()

        buttons = tk.Frame(form, bg=CARD)
        buttons.grid(row=4, column=0, columnspan=2, sticky="e", padx=8, pady=(8, 10))
        self.save_button = ttk.Button(buttons, text="Save", command=self._save, style="Save.TButton")
        self.save_button.pack(side="left")
        ttk.Button(buttons, text="Clear", command=self._clear_form, style="Quiet.TButton").pack(side="left", padx=8)
        ttk.Button(buttons, text="Delete", command=self._delete, style="Danger.TButton").pack(side="left")
        tk.Label(
            form,
            text="Click a row in the table to edit it.",
            bg=CARD,
            fg=MUTED,
            font=("Helvetica", 11),
            anchor="e",
        ).grid(row=5, column=0, columnspan=2, sticky="e", padx=8, pady=(0, 4))
        self.status_var = tk.StringVar(value="")
        self.status_label = tk.Label(
            form,
            textvariable=self.status_var,
            bg=CARD,
            fg=EXPENSE,
            anchor="e",
            justify="right",
            wraplength=280,
            font=("Helvetica", 12),
        )
        self.status_label.grid(row=6, column=0, columnspan=2, sticky="e", padx=8, pady=(0, 8))

        table_frame = self._section(self, "Transactions", row=2, column=1, sticky="nsew", padx=(8, 16), pady=8)
        self.table_columns = ("date", "type", "category", "amount")
        headings = ("Date", "Type", "Category", "Amount (EUR)")
        self.column_weights = (20, 16, 28, 32)
        table_body = tk.Frame(table_frame, bg=CARD)
        table_body.pack(fill="both", expand=True, padx=8, pady=8)
        table_body.columnconfigure(0, weight=1)
        table_body.rowconfigure(1, weight=1)
        self.table_header = tk.Frame(table_body, bg="#d8f3e4", height=34)
        self.table_header.grid(row=0, column=0, sticky="ew")
        self.table_header.grid_propagate(False)
        self.header_labels = []
        for column, heading in zip(self.table_columns, headings):
            anchor = "e" if column == "amount" else "w"
            label = tk.Label(
                self.table_header,
                text=heading,
                bg="#d8f3e4",
                fg="#111111",
                font=("Helvetica", 12, "bold"),
                anchor=anchor,
                padx=6,
            )
            self.header_labels.append(label)
        self.tree = ttk.Treeview(table_body, columns=self.table_columns, show="", selectmode="browse")
        self.tree.column("#0", width=0, minwidth=0, stretch=False)
        for column in self.table_columns:
            anchor = "e" if column == "amount" else "w"
            self.tree.column(column, width=80, minwidth=48, anchor=anchor, stretch=True)
        self.tree.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table_body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=1, column=1, sticky="ns")
        self.tree.bind("<Configure>", self._fit_columns)
        self.tree.tag_configure("Income", foreground=INCOME)
        self.tree.tag_configure("Expense", foreground=EXPENSE)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.after_idle(self._fit_columns)
        self.type_filter = tk.StringVar(value="All")
        type_box = ttk.Combobox(
            table_frame.header_canvas,
            textvariable=self.type_filter,
            values=("All",) + TRANSACTION_TYPES,
            state="readonly",
            width=12,
            style="Header.TCombobox",
        )
        type_box.bind("<<ComboboxSelected>>", lambda _event: self._apply_type_filter())
        table_frame.header_canvas.create_window(0, 20, anchor="e", window=type_box, tags="control")

        chart_frame = self._section(self, "Spending chart", row=3, column=1, sticky="nsew", padx=(8, 16), pady=(0, 8))
        self.chart_var = tk.StringVar(value=CHART_CHOICES[0])
        chart_box = ttk.Combobox(
            chart_frame.header_canvas,
            textvariable=self.chart_var,
            values=CHART_CHOICES,
            state="readonly",
            width=22,
            style="Header.TCombobox",
        )
        chart_box.bind("<<ComboboxSelected>>", lambda _event: self._draw_chart())
        chart_frame.header_canvas.create_window(0, 20, anchor="e", window=chart_box, tags="control")
        self.figure = Figure(figsize=(5.2, 2.8), dpi=100, facecolor=CARD)
        self.canvas = FigureCanvasTkAgg(self.figure, master=chart_frame)
        chart_widget = self.canvas.get_tk_widget()
        chart_widget.configure(bg=CARD, highlightthickness=0)
        chart_widget.pack(fill="both", expand=True, padx=8, pady=8)

        currency = self._section(self, "Currency conversion", row=3, column=0, sticky="nsew", padx=(16, 8), pady=(0, 8))
        self.fx_amount = tk.StringVar()
        self.fx_from = tk.StringVar(value="EUR")
        self.fx_to = tk.StringVar(value="INR")
        self.fx_rate = tk.StringVar(value="")
        self.fx_total = tk.StringVar(value="")
        currency.columnconfigure(1, weight=1)
        self._currency_row(
            currency,
            "Amount",
            0,
            ttk.Entry(currency, textvariable=self.fx_amount, width=24, validate="key", validatecommand=amount_check),
        )
        self._currency_row(
            currency,
            "From",
            1,
            ttk.Combobox(currency, textvariable=self.fx_from, values=SUPPORTED_CURRENCIES, state="readonly", width=22),
        )
        self._currency_row(
            currency,
            "To",
            2,
            ttk.Combobox(currency, textvariable=self.fx_to, values=SUPPORTED_CURRENCIES, state="readonly", width=22),
        )
        ttk.Button(currency, text="Convert", command=self._convert, style="Save.TButton").grid(
            row=3, column=1, sticky="ew", padx=8, pady=(10, 4)
        )
        result_box = tk.Frame(currency, bg="#e7f6f1", highlightbackground=LINE, highlightthickness=1)
        result_box.grid(row=4, column=0, columnspan=2, sticky="ew", padx=8, pady=(8, 10))
        result_box.grid_remove()
        self.fx_result_box = result_box
        self.fx_rate_label = tk.Label(
            result_box,
            textvariable=self.fx_rate,
            bg="#e7f6f1",
            fg=MUTED,
            anchor="w",
            font=("Helvetica", 11),
        )
        self.fx_rate_label.pack(fill="x", padx=14, pady=(10, 0))
        self.fx_message = tk.Label(
            result_box,
            textvariable=self.fx_total,
            bg="#e7f6f1",
            fg=HEADER,
            anchor="w",
            justify="left",
            wraplength=360,
            font=("Helvetica", 14, "bold"),
        )
        self.fx_message.pack(fill="x", padx=14, pady=(2, 10))

    def _fit_columns(self, _event=None):
        """Give every column a share of the table so Amount stays on screen."""
        if self._fitting_columns:
            return
        usable = self.tree.winfo_width() - 4
        if usable < 80:
            return
        total = sum(self.column_weights)
        widths = [int(usable * weight / total) for weight in self.column_weights]
        widths[-1] = usable - sum(widths[:-1])
        self._fitting_columns = True
        try:
            for column, width in zip(self.table_columns, widths):
                anchor = "e" if column == "amount" else "w"
                self.tree.column(column, width=max(width, 48), minwidth=48, anchor=anchor, stretch=True)
        finally:
            self._fitting_columns = False
        self._align_headers()

    def _align_headers(self, _event=None):
        """Place each title on the same rectangle as the cells in that column."""
        rows = self.tree.get_children()
        boxes = [self.tree.bbox(rows[0], column) for column in self.table_columns] if rows else []
        if rows and all(boxes):
            for label, box in zip(self.header_labels, boxes):
                x_position, _y_position, width, _height = box
                label.place(x=x_position, y=0, width=width, height=34)
            return
        usable = max(self.tree.winfo_width(), 1)
        configured = [int(self.tree.column(column, "width")) for column in self.table_columns]
        total = sum(configured) or 1
        x_position = 0
        for label, width in zip(self.header_labels, configured):
            column_width = max(int(usable * width / total), 1)
            label.place(x=x_position, y=0, width=column_width, height=34)
            x_position += column_width

    def _section(self, parent, title, **grid_options):
        """A panel whose title bar is green across the full width, with rounded top corners."""
        shell = tk.Frame(parent, bg=PAGE)
        shell.grid(**grid_options)
        shell.rowconfigure(1, weight=1)
        shell.columnconfigure(0, weight=1)
        header = tk.Canvas(shell, bg=PAGE, height=40, highlightthickness=0, bd=0)
        header.grid(row=0, column=0, sticky="ew")
        title_id = header.create_text(18, 20, text=title, anchor="w", fill="white", font=("Helvetica", 13, "bold"))

        def redraw(_event=None):
            header.delete("bar")
            width = max(header.winfo_width(), 2)
            height = max(header.winfo_height(), 2)
            self._round_rect(header, 0, 0, width, height + 12, 12, fill=HEADER, outline=HEADER, tags="bar")
            header.coords("control", width - 12, 20)
            header.tag_raise(title_id)
            header.tag_raise("control")

        header.bind("<Configure>", redraw)
        body = tk.Frame(shell, bg=CARD)
        body.grid(row=1, column=0, sticky="nsew")
        body.header_canvas = header
        return body

    def _round_rect(self, canvas, x1, y1, x2, y2, radius, **kwargs):
        radius = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1,
        ]
        return canvas.create_polygon(points, smooth=True, splinesteps=36, **kwargs)

    def _summary_card(self, parent, caption, variable, color):
        canvas = tk.Canvas(parent, bg=PAGE, height=88, highlightthickness=0, bd=0)
        caption_id = canvas.create_text(22, 30, text=caption, anchor="w", fill=MUTED, font=("Helvetica", 11))
        value_id = canvas.create_text(22, 58, text=variable.get(), anchor="w", fill=color, font=("Helvetica", 18, "bold"))

        def redraw(_event=None):
            canvas.delete("card")
            width = canvas.winfo_width()
            height = canvas.winfo_height()
            if width < 8 or height < 8:
                return
            self._round_rect(
                canvas, 2, 2, width - 2, height - 2, 12, fill=CARD, outline=LINE, width=1, tags="card"
            )
            canvas.create_line(20, 10, width - 20, 10, fill=color, width=4, capstyle="round", tags="card")
            canvas.tag_raise(caption_id)
            canvas.tag_raise(value_id)

        variable.trace_add("write", lambda *_args: canvas.itemconfigure(value_id, text=variable.get()))
        canvas.bind("<Configure>", redraw)
        return canvas

    def _amount_key(self, proposed, current):
        """Allow digits and one decimal mark while typing. Reject letters and symbols."""
        if proposed == "" or len(proposed) < len(current):
            return True
        separator = False
        for character in proposed:
            if character.isdigit():
                continue
            if character in ",." and not separator:
                separator = True
                continue
            return False
        return True

    def _field(self, parent, caption, row):
        ttk.Label(parent, text=caption).grid(row=row, column=0, sticky="w", padx=8, pady=4)

    def _currency_row(self, parent, caption, row, widget):
        ttk.Label(parent, text=caption).grid(row=row, column=0, sticky="w", padx=8, pady=4)
        widget.grid(row=row, column=1, sticky="ew", padx=8, pady=4)

    def _sync_categories(self, _event=None):
        values = categories_for(self.type_var.get())
        self.category_box["values"] = values
        if self.category_var.get() not in values:
            self.category_var.set(values[0])

    def _refresh(self):
        self._refreshing = True
        try:
            self.income_var.set(f"{self.tracker.total_income():.2f} EUR")
            self.expense_var.set(f"{self.tracker.total_expenses():.2f} EUR")
            self.balance_var.set(f"{self.tracker.balance():.2f} EUR")
            self._fill_table()
            self._draw_chart()
        finally:
            self._refreshing = False
        self.after_idle(self._fit_columns)

    def _apply_type_filter(self):
        self._refreshing = True
        try:
            self._fill_table()
        finally:
            self._refreshing = False
        self.after_idle(self._fit_columns)

    def _fill_table(self):
        chosen = self.type_filter.get()
        self.tree.delete(*self.tree.get_children())
        for item in self.tracker.view_transactions():
            if chosen != "All" and item.transaction_type != chosen:
                continue
            self.tree.insert(
                "",
                "end",
                iid=str(item.transaction_id),
                values=(
                    item.date,
                    item.transaction_type,
                    item.category,
                    f"{item.amount:.2f}",
                ),
                tags=(item.transaction_type,),
            )

    def _draw_chart(self):
        choice = self.chart_var.get()
        if choice.startswith("Income"):
            self.tracker.draw_income_expense_chart(self.figure)
        else:
            self.tracker.draw_expense_bar_chart(self.figure)
        self.figure.patch.set_facecolor(CARD)
        self.canvas.draw()

    def _save(self):
        transaction_type = self.type_var.get()
        amount = self.amount_var.get()
        category = self.category_var.get()
        chosen_date = self.date_var.get()
        try:
            if self.editing_id is None:
                self.tracker.add_transaction(transaction_type, amount, category, chosen_date)
                message = "Transaction saved."
            else:
                self.tracker.edit_transaction(
                    self.editing_id,
                    transaction_type,
                    amount,
                    category,
                    chosen_date,
                )
                message = "Transaction updated."
        except (ValueError, FinanceError) as error:
            self._status(str(error), error=True)
            return
        self._clear_form()
        self._refresh()
        self._status(message)

    def _delete(self):
        if self.editing_id is None:
            self._status("Select a transaction to delete.", error=True)
            return
        if not messagebox.askyesno("Delete transaction", "Delete the selected transaction?"):
            return
        try:
            self.tracker.delete_transaction(self.editing_id)
        except (ValueError, FinanceError) as error:
            self._status(str(error), error=True)
            return
        self._clear_form()
        self._refresh()
        self._status("Transaction deleted.")

    def _convert(self):
        try:
            self.converter.amount = self.fx_amount.get()
            self.converter.source_currency = self.fx_from.get()
            self.converter.target_currency = self.fx_to.get()
            result = self.converter.convert()
        except (ValueError, FinanceError) as error:
            self.fx_rate.set("")
            self.fx_rate_label.pack_forget()
            self.fx_total.set(str(error))
            self.fx_message.configure(fg=EXPENSE, font=("Helvetica", 12, "bold"))
            self.fx_result_box.grid()
            return
        if result["date"]:
            self.fx_rate.set(f"1 {result['source']} = {result['rate']} {result['target']}   ·   {result['date']}")
        else:
            self.fx_rate.set(f"1 {result['source']} = 1 {result['target']}")
        if not self.fx_rate_label.winfo_ismapped():
            self.fx_rate_label.pack(fill="x", padx=14, pady=(10, 0), before=self.fx_message)
        self.fx_total.set(
            f"{self.converter.amount:,.2f} {result['source']}   =   {result['converted']:,.2f} {result['target']}"
        )
        self.fx_message.configure(fg=HEADER, font=("Helvetica", 14, "bold"))
        self.fx_result_box.grid()

    def _on_select(self, _event):
        if self._refreshing:
            return
        selected = self.tree.selection()
        if not selected:
            return
        transaction = self.tracker.get_transaction(int(selected[0]))
        self.editing_id = transaction.transaction_id
        self.type_var.set(transaction.transaction_type)
        self._sync_categories()
        self.amount_var.set(f"{transaction.amount:.2f}")
        self.category_var.set(transaction.category)
        self.date_var.set(transaction.date)
        self.save_button.configure(text="Update")
        self._status(f"Editing transaction {transaction.transaction_id}.")

    def _clear_form(self):
        self.editing_id = None
        self.type_var.set("Expense")
        self.amount_var.set("")
        self.date_var.set(date.today().isoformat())
        self._sync_categories()
        self.save_button.configure(text="Save")
        selected = self.tree.selection()
        if selected:
            self.tree.selection_remove(selected)

    def _status(self, text, error=False):
        self.status_var.set(text)
        self.status_label.configure(fg=EXPENSE if error else TEAL)


def main():
    try:
        app = FinanceApp()
    except (FinanceError, ValueError) as error:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Personal Finance Tracker", str(error))
        root.destroy()
        return
    app.mainloop()


if __name__ == "__main__":
    main()
