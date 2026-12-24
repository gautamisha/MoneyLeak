# MoneyLeak 💸

### Intelligent Recurring Expense Detection & Spending Analytics

MoneyLeak is a personal finance analytics application that analyzes transaction data to identify recurring payments, detect potential price increases, and uncover repeated small expenses that often go unnoticed.

## Features

- **CSV Transaction Analysis:** Upload bank transaction exports for automated analysis.
- **Recurring Payment Detection:** Identify potential weekly, monthly, quarterly, and yearly payments.
- **Price Increase Detection:** Flag changes in recurring payment amounts.
- **Small Expense Detection:** Highlight repeated low-value transactions.
- **Spending Dashboard:** View estimated monthly recurring expenses and potential yearly costs.
- **Transaction History:** Store and analyze uploaded transaction records locally.

## Tech Stack

- Python
- FastAPI
- Pandas
- SQLite
- HTML
- CSS
- JavaScript

## How It Works

1. Upload a CSV containing transaction dates, descriptions, and amounts.
2. MoneyLeak normalizes and processes transaction data.
3. Merchant descriptions are grouped using text normalization.
4. Payment intervals are analyzed to identify recurring patterns.
5. Transaction amounts are compared to flag possible price increases.
6. Results are displayed on an interactive dashboard.

## Installation

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/MoneyLeak.git
cd MoneyLeak
```

Create and activate a virtual environment:

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
uvicorn main:app --reload
```

Open:

http://127.0.0.1:8000

## Sample Dataset

A sample transaction CSV is included to demonstrate recurring payment detection, possible price increases, and repeated small expenses.

## Important Notes

- Detection is heuristic and intended to identify potential patterns, not confirm active subscriptions.
- Positive transaction amounts are treated as outgoing expenses.
- Transaction data is stored locally in SQLite.
- This project is a demonstration application, not a banking or financial advisory service.
- Do not upload real bank statements, credentials, or database files to a public repository.

## Future Improvements

- Interactive spending charts
- Merchant categorization
- Advanced anomaly detection
- User authentication
- Cloud deployment
- Exportable spending reports

## Author

Isha Gautam