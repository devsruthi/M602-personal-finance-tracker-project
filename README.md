# M602 Personal Finance Tracker

A small Python program for recording income and expenses. Amounts are stored in euros. The transaction file starts empty: there is no sample data.

## Run the application

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

On Windows, use `.venv\Scripts\activate` instead of `source .venv/bin/activate`.

A single window opens. Fill in the form to add a transaction, click a row to edit it, and use the chart list to switch graphs.

## What you can do

1. Add income.
2. Add an expense.
3. Choose a category.
4. View every saved transaction.
5. Edit a transaction.
6. Delete a transaction.
7. See total income, total expenses, and the balance.
8. Open two charts built from the saved transactions.
9. Switch the amounts on screen between EUR, USD, GBP, and INR.

Expense categories: Food, Rent, Shopping, Transport, Entertainment, Health, Education, Other.

Income categories: Salary, Freelance, Gift, Other.

## Files

| File | Purpose |
| --- | --- |
| `main.py` | The single Tkinter window |
| `finance_tracker.py` | `Transaction`, `FinanceTracker`, and `CurrencyConverter` |
| `data/transactions.csv` | Saved transactions |
| `requirements.txt` | `requests` and `matplotlib` |

`main.py` is the window. `finance_tracker.py` checks the data, updates the CSV file, draws the charts, and calls the exchange-rate API.

## How data is saved

The first time the program runs, it creates the `data` folder and `transactions.csv` if they are missing. A new file contains only the column headers.

Each add, edit, and delete saves the full list straight away. Starting the program again loads that file. Calculations and charts use those saved rows.

Columns:

```text
transaction_id,transaction_type,amount,category,date
```

Dates use the form `YYYY-MM-DD`.

## Currencies

Amounts are saved in euros. The Currency menu at the top right switches the totals, table, form, and charts to EUR, USD, GBP, or INR. EUR is the default. The rate comes from Frankfurter and is not stored in the CSV file.

```text
GET https://api.frankfurter.dev/v2/rate/EUR/{currency}
```

A new amount is typed in the selected currency and stored as euros. If the service cannot be reached, the view stays in the previous currency and the saved transactions are not changed.

## Charts

The chart on the window draws one of two matplotlib graphs from the CSV data:

- Bar chart of expenses by category.
- Bar chart of income versus expenses.

If there are no expenses, the expense charts are not drawn. The chart area shows: "No expense data available. Add transactions to view your spending chart."

## Classes

`Transaction` stores one row. Each attribute has a `@property` getter and setter. The setters reject a bad id, type, amount, category, or date.

`FinanceTracker` adds, views, edits, and deletes transactions. It also calculates the totals and reads and writes the CSV file.

`CurrencyConverter` stores the amount and the two currency codes, fetches the current rate, and returns the converted amount.
