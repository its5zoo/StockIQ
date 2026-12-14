# StockIQ — AI MSME Business Intelligence

StockIQ is an end-to-end business intelligence, demand forecasting, inventory optimization, budget-aware purchase planning, and scenario simulation web application built for Indian Micro, Small, and Medium Enterprises (MSMEs).

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide React, React Router
- **Backend:** Python 3.14, FastAPI, Pandas, NumPy, Statsmodels, Scikit-learn, Pydantic, Pytest
- **AI Advisor:** Google Gemini (`google-genai`) with automatic deterministic BI fallback when `GEMINI_API_KEY` is absent or unavailable

## Installation & Setup

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` (optional; works without `GEMINI_API_KEY` using deterministic BI fallback):

```powershell
copy .env.example .env
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
```

## Running the Application Locally

Start the backend API server (default `http://127.0.0.1:8000`):

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the frontend dev server (default `http://localhost:5173`, proxies `/api` to `127.0.0.1:8000`):

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser. On startup, StockIQ automatically generates and ingests a reproducible 150-day, 50-SKU synthetic Indian MSME dataset (`backend/data/demo/`) through the exact same validation pipeline used for custom CSV uploads.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | `""` | Optional server-side Gemini API key for AI Business Advisor |
| `GEMINI_MODEL` | `gemini-3.5-flash` | Configurable Gemini model ID |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `MAX_UPLOAD_MB` | `10` | Maximum per-file CSV upload size in MB |
| `REVIEW_PERIOD_DAYS` | `7` | Default purchasing review period (days) |
| `DEFAULT_SAFETY_BUFFER_DAYS` | `3` | Fallback safety buffer when MAE is unavailable |
| `LOAD_DEMO_ON_STARTUP` | `false` | Auto-load synthetic demo dataset on server boot |
| `MONGODB_URI` | `mongodb://127.0.0.1:27017` | Local MongoDB connection string |
| `MONGODB_DB` | `stockiq` | MongoDB database name for uploaded datasets |

## Data Assumptions & Limitations

- **Sales vs. True Demand:** Historical sales reflect observed transactions and may understate true demand during past stockout periods (demand censorship).
- **Gross Margin Estimation:** Estimated gross margins use current `unit_cost` from `inventory.csv` and average observed selling price; this is not historical net profit.
- **Inventory Position:** Assumes `inventory_position == current_stock` (open purchase orders and reserved stock are unavailable in the CSV schema).
- **Order Quantities:** Individual units are assumed because pack sizes and minimum order quantities (MOQs) are not provided in the input schema.
- **Purchase Allocation Heuristic:** Uses a deterministic multi-factor priority score (stockout urgency, shortage units, lead time, estimated margin, demand velocity, forecast reliability) rather than an exact mixed-integer knapsack solver.

## Forecasting & Inventory Models

- **Candidate Forecasting Models:** Naive, 7-day Moving Average, Simple Exponential Smoothing (`statsmodels`), Weekly Seasonal Naive (when >= 21 days history), and Syntetos-Boylan Approximation (SBA) for intermittent demand (>= 40% zero-sale days).
- **Validation:** Strict chronological holdout evaluation (no random splits, no data leakage) scored by MAE and WAPE (with zero-denominator protection). Limited histories (< 14 days) use a clearly labeled Provisional Mean Estimate without uncertainty bands.
- **Anomaly Detection:** Rolling 14-day median and Median Absolute Deviation (MAD) with zero-variance fallback.
- **Inventory Formulas:** `lead_time_demand`, error-based or configurable `safety_stock`, `dynamic_reorder_point = lead_time_demand + safety_stock`, `target_inventory = demand(lead_time + review_period) + safety_stock`, and `recommended_order = max(0, ceil(target_inventory - current_stock))`.

## Running Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v tests
```

Build check for the frontend:

```powershell
cd frontend
npm run build
```
