from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from database import get_transactions, get_upload_history, init_db, replace_transactions
from detector import analyze_transactions

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="MoneyLeak API",
    description="Find potentially recurring expenses and hidden spending patterns.",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@app.on_event("startup")
def startup():
    init_db()


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})



def normalize_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and normalize bank-export CSV transactions."""

    if df.empty:
        raise ValueError("The uploaded CSV file is empty.")

    aliases = {
        "date": ["date", "transaction date", "txn date", "value date"],
        "description": [
            "description", "narration", "details",
            "merchant", "name", "particulars"
        ],
        "amount": [
            "amount", "debit", "withdrawal",
            "withdrawal amount", "transaction amount"
        ],
    }

    normalized = {
        str(col).strip().lower(): col
        for col in df.columns
    }

    selected = {}

    for target, options in aliases.items():
        for option in options:
            if option in normalized:
                selected[target] = normalized[option]
                break

    missing = [
        key for key in ("date", "description", "amount")
        if key not in selected
    ]

    if missing:
        raise ValueError(
            "Missing required columns: " + ", ".join(missing)
            + ". Required fields are date, description and amount."
        )

    result = df[
        [selected["date"], selected["description"], selected["amount"]]
    ].copy()

    result.columns = ["date", "description", "amount"]

    # Validate dates.
    result["date"] = pd.to_datetime(
        result["date"],
        errors="coerce",
        format="mixed",
        dayfirst=False
    )

    # Clean descriptions.
    result["description"] = (
        result["description"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    # Clean currency values.
    result["amount"] = (
        result["amount"]
        .astype(str)
        .str.replace(",", "", regex=False)
        .str.replace("₹", "", regex=False)
        .str.strip()
    )

    result["amount"] = pd.to_numeric(
        result["amount"],
        errors="coerce"
    )

    # Reject rows containing invalid required values.
    invalid_rows = (
        result["date"].isna()
        | result["amount"].isna()
        | (result["description"] == "")
    )

    if invalid_rows.any():
        raise ValueError(
            f"CSV contains {int(invalid_rows.sum())} invalid transaction "
            "row(s). Check dates, descriptions and amounts."
        )

    # Keep outgoing expenses only.
    result = result[result["amount"] > 0].copy()

    if result.empty:
        raise ValueError(
            "No valid outgoing transactions found. Amounts must be positive."
        )

    # Remove exact duplicate transactions.
    result = result.reset_index(drop=True)

    return result



@app.post("/api/upload")
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a .csv file."
        )

    raw = await file.read()

    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File is too large. Maximum size is 5 MB."
        )

    try:
        df = pd.read_csv(BytesIO(raw))

        clean = normalize_csv(df)

        before_deduplication = len(clean)

        clean = clean.drop_duplicates(
            subset=["date", "description", "amount"]
        ).reset_index(drop=True)

        imported_count = len(clean)
        duplicates_removed = before_deduplication - imported_count

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    rows = [
        (
            row.date.strftime("%Y-%m-%d"),
            str(row.description),
            float(row.amount),
            file.filename
        )
        for row in clean.itertuples(index=False)
    ]

    replace_transactions(rows, file.filename)

    message = f"Successfully imported {imported_count} transactions."

    if duplicates_removed > 0:
        message += f" {duplicates_removed} duplicate transaction(s) removed."

    return {
        "message": message,
        "imported": imported_count,
        "duplicates_removed": duplicates_removed
    }



@app.post("/api/demo")
def load_demo():
    demo_path = BASE_DIR / "sample_transactions.csv"
    df = pd.read_csv(demo_path)
    clean = normalize_csv(df)
    rows = [
        (row.date.strftime("%Y-%m-%d"), str(row.description), float(row.amount), "sample_transactions.csv")
        for row in clean.itertuples(index=False)
    ]
    replace_transactions(rows, "sample_transactions.csv")
    return {"message": "Demo data loaded.", "imported": len(rows)}


@app.get("/api/dashboard")
def dashboard():
    records = get_transactions()
    if not records:
        return analyze_transactions(pd.DataFrame(columns=["date", "description", "amount"]))
    return analyze_transactions(pd.DataFrame(records))


@app.get("/api/history")
def history():
    return get_upload_history()


@app.delete("/api/transactions")
def clear_transactions():
    replace_transactions([], "Cleared dataset")
    return {"message": "Transaction data cleared."}

@app.get("/api/export")
def export_transactions():
    records = get_transactions()

    if not records:
        raise HTTPException(
            status_code=404,
            detail="No transactions available to export."
        )

    df = pd.DataFrame(records)

    csv_data = df.to_csv(index=False)

    return StreamingResponse(
        iter([csv_data]),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="money_leak_transactions.csv"'
        }
    )
