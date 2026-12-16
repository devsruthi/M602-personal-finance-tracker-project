"""Classes for transactions, CSV storage, charts, and currency conversion."""

import csv
import math
from datetime import datetime
from pathlib import Path

import requests

CSV_FIELDS = [
    "transaction_id",
    "transaction_type",
    "amount",
    "category",
    "date",
]

EXPENSE_CATEGORIES = (
    "Food",
    "Rent",
    "Shopping",
    "Transport",
    "Entertainment",
    "Health",
    "Education",
    "Other",
)
INCOME_CATEGORIES = ("Salary", "Freelance", "Gift", "Other")
TRANSACTION_TYPES = ("Income", "Expense")
SUPPORTED_CURRENCIES = ("EUR", "USD", "GBP", "INR")
API_URL = "https://api.frankfurter.dev/v2/rate"

NO_EXPENSE_CHART_MESSAGE = (
    "No expense data available. Add transactions to view your spending chart."
)
NO_TRANSACTION_CHART_MESSAGE = (
    "No transaction data available. Add income or expenses to view this chart."
)


class FinanceError(Exception):
    """A file or exchange-rate problem the window can show without crashing."""


def parse_transaction_id(value):
    """Return a positive whole-number id, or raise ValueError."""
    text = str(value).strip()
    if not text.isdigit() or int(text) <= 0:
        raise ValueError("Transaction ID must be a positive whole number.")
    return int(text)


def parse_transaction_type(value):
    """Return Income or Expense, or raise ValueError."""
    text = str(value).strip().capitalize()
    if text not in TRANSACTION_TYPES:
        raise ValueError("Transaction type must be Income or Expense.")
    return text


def parse_amount(value):
    """Return a positive amount with at most two decimal places."""
    text = str(value).strip().replace(",", ".")
    try:
        amount = float(text)
    except (TypeError, ValueError):
        raise ValueError("Enter an amount greater than zero.")
    if "." in text and len(text.split(".", 1)[1]) > 2:
        raise ValueError("Enter an amount with at most two decimal places.")
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("Enter an amount greater than zero.")
    return round(amount, 2)


def parse_date(value):
    """Return a YYYY-MM-DD date, or raise ValueError."""
    text = str(value).strip()
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Enter a valid date as YYYY-MM-DD.")
    return parsed.strftime("%Y-%m-%d")


def parse_currency(value):
    """Return a supported currency code, or raise ValueError."""
    code = str(value).strip().upper()
    if code not in SUPPORTED_CURRENCIES:
        allowed = ", ".join(SUPPORTED_CURRENCIES)
        raise ValueError(f"Choose a currency: {allowed}.")
    return code


def categories_for(transaction_type):
    """Return the category list for Income or Expense."""
    transaction_type = parse_transaction_type(transaction_type)
    if transaction_type == "Income":
        return INCOME_CATEGORIES
    return EXPENSE_CATEGORIES


class Transaction:
    """One income or expense record."""

    def __init__(self, transaction_id, transaction_type, amount, category, date):
        self._category = None
        self.transaction_id = transaction_id
        self.transaction_type = transaction_type
        self.amount = amount
        self.category = category
        self.date = date

    @property
    def transaction_id(self):
        return self._transaction_id

    @transaction_id.setter
    def transaction_id(self, value):
        self._transaction_id = parse_transaction_id(value)

    @property
    def transaction_type(self):
        return self._transaction_type

    @transaction_type.setter
    def transaction_type(self, value):
        cleaned = parse_transaction_type(value)
        if self._category is not None and self._category not in categories_for(cleaned):
            raise ValueError("That category does not match the transaction type.")
        self._transaction_type = cleaned

    @property
    def amount(self):
        return self._amount

    @amount.setter
    def amount(self, value):
        self._amount = parse_amount(value)

    @property
    def category(self):
        return self._category

    @category.setter
    def category(self, value):
        cleaned = str(value).strip()
        allowed = categories_for(self.transaction_type)
        if cleaned not in allowed:
            names = ", ".join(allowed)
            raise ValueError(f"Choose a category from: {names}.")
        self._category = cleaned

    @property
    def date(self):
        return self._date

    @date.setter
    def date(self, value):
        self._date = parse_date(value)

    def __str__(self):
        return (
            f"[{self.transaction_id}] {self.date} {self.transaction_type} "
            f"{self.amount:.2f} EUR - {self.category}"
        )


class FinanceTracker:
    """Stores transactions in memory and in data/transactions.csv."""

    def __init__(self, file_path):
        self._transactions = []
        self.file_path = file_path
        self.load_transactions()

    @property
    def file_path(self):
        return self._file_path

    @file_path.setter
    def file_path(self, value):
        text = str(value).strip()
        if not text:
            raise ValueError("A file path is required.")
        self._file_path = text

    @property
    def transactions(self):
        return self._transactions

    @transactions.setter
    def transactions(self, value):
        if not isinstance(value, list) or any(not isinstance(item, Transaction) for item in value):
            raise ValueError("Transactions must be a list of Transaction objects.")
        self._transactions = value

    def add_transaction(self, transaction_type, amount, category, date):
        """Validate one transaction, append it, and save the CSV immediately."""
        transaction = Transaction(
            self._next_id(),
            transaction_type,
            amount,
            category,
            date,
        )
        self.transactions.append(transaction)
        try:
            self.save_transactions()
        except FinanceError:
            self.transactions.pop()
            raise
        return transaction

    def view_transactions(self):
        """Return all transactions, oldest date first."""
        return sorted(self.transactions, key=lambda item: (item.date, item.transaction_id))

    def get_transaction(self, transaction_id):
        """Return one transaction, or raise ValueError if the id is missing."""
        return self.transactions[self._find_index(transaction_id)]

    def edit_transaction(self, transaction_id, transaction_type, amount, category, date):
        """Replace one saved transaction and update its CSV row."""
        index = self._find_index(transaction_id)
        updated = Transaction(transaction_id, transaction_type, amount, category, date)
        original = self.transactions[index]
        self.transactions[index] = updated
        try:
            self.save_transactions()
        except FinanceError:
            self.transactions[index] = original
            raise
        return updated

    def delete_transaction(self, transaction_id):
        """Remove one transaction from memory and from the CSV file."""
        index = self._find_index(transaction_id)
        removed = self.transactions.pop(index)
        try:
            self.save_transactions()
        except FinanceError:
            self.transactions.insert(index, removed)
            raise
        return removed

    def total_income(self):
        """Sum every Income amount loaded from the CSV file."""
        income = sum(item.amount for item in self.transactions if item.transaction_type == "Income")
        return round(income, 2)

    def total_expenses(self):
        """Sum every Expense amount loaded from the CSV file."""
        expenses = sum(item.amount for item in self.transactions if item.transaction_type == "Expense")
        return round(expenses, 2)

    def balance(self):
        """Return income minus expenses."""
        return round(self.total_income() - self.total_expenses(), 2)

    def expenses_by_category(self):
        """Return expense totals for categories that have been used."""
        totals = {name: 0.0 for name in EXPENSE_CATEGORIES}
        for item in self.transactions:
            if item.transaction_type == "Expense":
                totals[item.category] = round(totals[item.category] + item.amount, 2)
        return {name: amount for name, amount in totals.items() if amount > 0}

    def load_transactions(self):
        """Read the CSV file. Create an empty file with headers when it is missing."""
        path = Path(self.file_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.stat().st_size == 0:
                self._write_file(path, [])
                self.transactions = []
                return
            loaded = []
            seen_ids = set()
            with path.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                self._check_headers(reader.fieldnames)
                for line_number, row in enumerate(reader, start=2):
                    if not any((row.get(name) or "").strip() for name in CSV_FIELDS):
                        continue
                    try:
                        transaction = Transaction(
                            row.get("transaction_id"),
                            row.get("transaction_type"),
                            row.get("amount"),
                            row.get("category"),
                            row.get("date"),
                        )
                    except ValueError as error:
                        raise FinanceError(
                            f"Row {line_number} in the transactions file is invalid: {error}"
                        ) from error
                    if transaction.transaction_id in seen_ids:
                        raise FinanceError(
                            f"Row {line_number} repeats transaction ID {transaction.transaction_id}."
                        )
                    seen_ids.add(transaction.transaction_id)
                    loaded.append(transaction)
            self.transactions = loaded
        except FinanceError:
            raise
        except FileNotFoundError as error:
            raise FinanceError("The transactions file could not be found.") from error
        except PermissionError as error:
            raise FinanceError("Permission denied while reading the transactions file.") from error
        except UnicodeError as error:
            raise FinanceError("The transactions file must be UTF-8 text.") from error
        except csv.Error as error:
            raise FinanceError(
                "The transactions file could not be read. Check that it is a valid CSV file."
            ) from error
        except OSError as error:
            raise FinanceError("The transactions file could not be read.") from error

    def save_transactions(self):
        """Write the header and every current transaction. Existing rows stay in the list."""
        path = Path(self.file_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._write_file(path, self.transactions)
        except PermissionError as error:
            raise FinanceError("Permission denied while saving the transactions file.") from error
        except UnicodeError as error:
            raise FinanceError("The transactions file must be UTF-8 text.") from error
        except csv.Error as error:
            raise FinanceError("The transactions file could not be saved.") from error
        except OSError as error:
            raise FinanceError("The transactions file could not be saved.") from error

    def draw_income_expense_chart(self, figure):
        """Draw income and expenses from the loaded transactions."""
        figure.clear()
        if not self.transactions:
            return self._chart_message(figure, NO_TRANSACTION_CHART_MESSAGE)
        axis = figure.add_subplot(111)
        income = self.total_income()
        expenses = self.total_expenses()
        axis.bar(["Income", "Expenses"], [income, expenses], color=["#0f766e", "#e11d48"], width=0.45)
        axis.set_ylabel("EUR")
        self._axes_only(axis)
        self._finish_chart(figure)
        return None

    def draw_expense_bar_chart(self, figure):
        """Draw a bar chart of real expenses by category."""
        totals = self.expenses_by_category()
        figure.clear()
        if not totals:
            return self._chart_message(figure, NO_EXPENSE_CHART_MESSAGE)
        axis = figure.add_subplot(111)
        names = list(totals.keys())
        axis.bar(names, list(totals.values()), color="#0f766e")
        axis.set_ylabel("Amount (EUR)")
        self._axes_only(axis)
        self._finish_chart(figure)
        return None

    def _next_id(self):
        if not self.transactions:
            return 1
        return max(item.transaction_id for item in self.transactions) + 1

    def _find_index(self, transaction_id):
        try:
            target = parse_transaction_id(transaction_id)
        except ValueError:
            raise ValueError("No transaction found with that ID.")
        for index, item in enumerate(self.transactions):
            if item.transaction_id == target:
                return index
        raise ValueError("No transaction found with that ID.")

    def _check_headers(self, fieldnames):
        names = fieldnames or []
        missing = [name for name in CSV_FIELDS if name not in names]
        if missing:
            columns = ", ".join(CSV_FIELDS)
            raise FinanceError(f"The transactions file must have these columns: {columns}.")

    def _write_file(self, path, transactions):
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for item in transactions:
                writer.writerow(
                    {
                        "transaction_id": item.transaction_id,
                        "transaction_type": item.transaction_type,
                        "amount": f"{item.amount:.2f}",
                        "category": item.category,
                        "date": item.date,
                    }
                )

    def _chart_message(self, figure, message):
        axis = figure.add_subplot(111)
        axis.set_axis_off()
        axis.text(0.5, 0.5, message, ha="center", va="center", fontsize=11, wrap=True, color="#12352f")
        return message

    def _axes_only(self, axis):
        """Keep the bottom and left spines. Hide the top and right frame lines."""
        axis.spines["top"].set_visible(False)
        axis.spines["right"].set_visible(False)
        axis.tick_params(top=False, right=False)

    def _finish_chart(self, figure):
        figure.patch.set_facecolor("#ffffff")
        for axis in figure.axes:
            axis.set_facecolor("#ffffff")
            axis.title.set_color("#12352f")
            axis.tick_params(colors="#12352f")
            axis.xaxis.label.set_color("#5f7a76")
            axis.yaxis.label.set_color("#5f7a76")
            for spine in axis.spines.values():
                spine.set_color("#b7d6d1")
        try:
            figure.tight_layout()
        except ValueError:
            pass


class CurrencyConverter:
    """Converts an amount with a live Frankfurter exchange rate."""

    def __init__(self, amount=1, source_currency="EUR", target_currency="USD", timeout=10):
        self.amount = amount
        self.source_currency = source_currency
        self.target_currency = target_currency
        self.timeout = timeout

    @property
    def amount(self):
        return self._amount

    @amount.setter
    def amount(self, value):
        self._amount = parse_amount(value)

    @property
    def source_currency(self):
        return self._source_currency

    @source_currency.setter
    def source_currency(self, value):
        self._source_currency = parse_currency(value)

    @property
    def target_currency(self):
        return self._target_currency

    @target_currency.setter
    def target_currency(self, value):
        self._target_currency = parse_currency(value)

    @property
    def timeout(self):
        return self._timeout

    @timeout.setter
    def timeout(self, value):
        try:
            seconds = int(value)
        except (TypeError, ValueError):
            raise ValueError("Timeout must be a positive number of seconds.")
        if seconds <= 0:
            raise ValueError("Timeout must be a positive number of seconds.")
        self._timeout = seconds

    def convert(self):
        """Fetch the current rate and return the rate, date, and converted amount."""
        source = self.source_currency
        target = self.target_currency
        amount = self.amount
        if source == target:
            return {
                "source": source,
                "target": target,
                "rate": 1.0,
                "date": "",
                "converted": round(amount, 2),
            }
        url = f"{API_URL}/{source}/{target}"
        try:
            response = requests.get(url, timeout=self.timeout)
            response.raise_for_status()
            payload = response.json()
        except requests.Timeout as error:
            raise FinanceError(
                "The exchange rate is unavailable right now. The request timed out. "
                "Your transactions are not affected."
            ) from error
        except requests.ConnectionError as error:
            raise FinanceError(
                "The exchange rate is unavailable right now. Check your internet connection "
                "and try again. Your transactions are not affected."
            ) from error
        except requests.HTTPError as error:
            raise FinanceError(
                "The exchange-rate service returned an error. Please try again later. "
                "Your transactions are not affected."
            ) from error
        except requests.RequestException as error:
            raise FinanceError(
                "The exchange rate could not be fetched. Check your internet connection "
                "and try again. Your transactions are not affected."
            ) from error
        except ValueError as error:
            raise FinanceError(
                "The exchange-rate service returned an unexpected response. "
                "Your transactions are not affected."
            ) from error
        rate = self._read_rate(payload, source, target)
        return {
            "source": source,
            "target": target,
            "rate": rate,
            "date": str(payload.get("date", "")),
            "converted": round(amount * rate, 2),
        }

    def _read_rate(self, payload, source, target):
        if not isinstance(payload, dict):
            raise FinanceError(
                "The exchange-rate service returned an unexpected response. "
                "Your transactions are not affected."
            )
        if payload.get("base") != source or payload.get("quote") != target:
            raise FinanceError(
                "The exchange-rate service returned an unexpected response. "
                "Your transactions are not affected."
            )
        try:
            rate = float(payload["rate"])
        except (KeyError, TypeError, ValueError) as error:
            raise FinanceError(
                "The exchange-rate service returned an unexpected response. "
                "Your transactions are not affected."
            ) from error
        if rate <= 0:
            raise FinanceError(
                "The exchange-rate service returned an unexpected response. "
                "Your transactions are not affected."
            )
        return rate
