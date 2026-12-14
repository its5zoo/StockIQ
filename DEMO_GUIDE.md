# StockIQ — Live Judge Demo Guide (3–5 Minutes)

## Before You Begin
- Open **`http://localhost:5173`** in your browser.
- Confirm the workspace starts completely clean (**Empty Workspace** badge and onboarding upload screen).
- Keep your three test CSV files (`sales.csv`, `inventory.csv`, `products.csv`) ready on your machine (sample fixtures are also available in `backend/data/demo/` and `backend/data/corrupted/`).

---

## Step-by-Step Walkthrough

### 1. Empty Onboarding & Strict CSV Validation (`/`)
- Point out the clean onboarding screen explaining StockIQ, downloadable CSV templates, and that **Analyze Business** stays disabled until files are validated.
- Drag and drop your `sales.csv`, `inventory.csv`, and `products.csv`.
- *(Optional)* Upload a corrupted CSV first to demonstrate row-level error reporting and that invalid uploads never crash or corrupt the app.
- Click **Validate Data** → review the **Data Quality Report** (accepted vs rejected row counts).
- Click **Analyze Business** → the entire dashboard populates dynamically from the uploaded files.

### 2. Business Overview & AI Decision Center (`/`)
- Highlight the **4 primary KPIs**: *Total Revenue*, *Products at Risk*, *Inventory Value*, and *Money Blocked in Stock*.
- Focus on the **AI Decision Center** cards—each card clearly answers:
  1. What is the problem?
  2. What evidence / sales rate indicates it?
  3. What should the owner do?
  4. How much will it cost?
  5. What is the expected benefit or risk?
- Click **View Details** on a critical item to open the product intelligence drawer, then click **Take Action** to jump directly to the **Smart Purchase Plan**.

### 3. Sales Analysis (`/analytics`)
- Show revenue trends, weekday vs weekend demand patterns, category revenue share, and **Unusual Sales** spikes/drops retained transparently with possible explanations.

### 4. Demand Forecast (`/forecast`)
- Switch between products and forecast windows (**7 Days**, **15 Days**, **30 Days**) to show live recalculation of **Expected Sales**.
- Expand **Advanced Details** to show the selected statistical model, chronological backtest MAE, WAPE, and model reasoning without cluttering the owner view.

### 5. Inventory Health (`/inventory`)
- Filter by **Critical** (items running out before supplier arrival), **Overstock**, and **Slow-Moving** (showing **Stock Will Last** and **Units to Purchase**).
- Show CSV export via **Export Inventory CSV**.

### 6. Budget-Aware Purchase Planner (`/purchase-planner`)
- Enter a constrained budget such as **`₹10,000`** to show how StockIQ ranks shortages, funds partial quantities where needed, excludes discontinued/invalid SKUs, displays unfunded requirements, and never exceeds the budget.

### 7. What-if Simulator (`/simulator`)
- Increase demand by **`+30%`** and add a **`+5 day`** supplier delay.
- Compare **Baseline** vs **Simulated** stockout counts and purchase costs side-by-side, then click **Reset Scenario** (confirming original uploaded data is never mutated).

### 8. AI Advisor (`/advisor`) & Guided Tour
- Click a suggested prompt such as **"How should I spend ₹10,000?"** or **"Which products will run out soon?"** to show grounded, non-fabricated explanations.
- Mention the **Start Product Tour** button in the top bar for new users, and click **Reset Workspace** when finished to return cleanly to an empty state.
