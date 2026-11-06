# Sales Forecasting Pipeline

ETL from a retail transactions CSV into a PostgreSQL star schema, a monthly revenue forecast with Ridge regression, and a Power BI report on top of the database.

**Result, measured out of sample:** Ridge regression on a linear trend + 12 month indicators reaches **MAPE 20.3 %** (RMSE $14,538) on the last 12 months (2018), vs **24.9 %** (RMSE $18,932) for a seasonal naive baseline and **67.8 %** for a 3-month moving average. Ridge is closer to the actual value than the seasonal naive in 9 of the 12 test months. Full numbers: [`reports/forecast_evaluation.json`](reports/forecast_evaluation.json).

*(French summary below — [Résumé en français](#résumé-en-français).)*

---

## What it does

```text
data/train.csv ──(src/load_data.py)──► PostgreSQL (dim_customers, dim_products, fact_sales)
                                              │
                         (src/forecast_model.py) reads monthly revenue,
                         fits Ridge, writes 12 forecasts ──► forecast_sales
                                              │
                                   Power BI template (pbix/dashboard_sales.pbit)
```

1. **ETL** (`src/load_data.py`): reads 9,800 order lines (Jan 2015 – Dec 2018), normalises column names, parses `dd/mm/yyyy` dates, and loads 793 customers, 1,861 products and 9,800 fact rows. Tables are truncated and reloaded on each run.
2. **Forecast** (`src/forecast_model.py`): aggregates revenue by month (48 points), fits `sklearn.linear_model.Ridge` (default `alpha=1.0`) on a linear trend index and 12 month dummy variables, and writes forecasts for Jan–Dec 2019 to `forecast_sales` (truncate + insert).
3. **Evaluation** (`src/evaluate_forecast.py`): measures the forecast error out of sample (see below). Needs no database.
4. **Report**: a Power BI template connecting to the PostgreSQL tables, with a DAX calendar table, actual vs forecast revenue, and revenue by product category.

Database credentials are read from a local `.env` file (git-ignored), not hard-coded.

## Forecast evaluation

Protocol fixed before any computation, no random shuffling:

- **Fixed temporal split:** train on Jan 2015 – Dec 2017 (36 months), test on Jan – Dec 2018 (12 months, horizon 1 to 12).
- **Rolling origin:** for each of the 12 months of 2018, refit on all earlier months and forecast that month (horizon 1).
- **Baselines:** seasonal naive (same month of the previous year) and 3-month moving average.

| Model | Fixed split MAPE | Fixed split RMSE | Rolling-origin MAPE | Rolling-origin RMSE |
|---|---|---|---|---|
| Ridge (trend + months) | **20.32 %** | **$14,537.86** | **20.96 %** | **$14,617.77** |
| Seasonal naive | 24.86 % | $18,932.10 | 24.86 % | $18,932.10 |
| 3-month moving average | 67.78 % | $31,442.59 | 43.73 % | $25,244.50 |

Ridge beats the best baseline (seasonal naive) on both MAPE and RMSE, in both protocols. The margin is about 4.5 MAPE points measured on 12 months only, so it should be read as "modestly better than seasonal naive", not as a precise figure.

Reproduce (from the repository root):

```powershell
python src/evaluate_forecast.py
```

## Limitations

- **Few data points:** 48 monthly observations, of which 36 are used for training in the evaluation; one test year (12 points).
- **Simple model:** a linear trend plus fixed monthly effects. No external variables (promotions, prices, holidays, macro data), no product, region or segment breakdown.
- **No prediction interval:** forecasts are point estimates only. A month-level error of roughly ±20 % should be expected (the test MAPE).
- **Linear trend extrapolation:** the 2019 forecast assumes the 2015–2018 growth continues.
- **Static dataset:** the source is a public historical CSV (Superstore-style), not a live feed.

## Database schema

**`fact_sales`**

| Column | Type | Key |
|---|---|---|
| row_id | INT | PK |
| order_id | VARCHAR(50) | |
| order_date | DATE | |
| ship_date | DATE | |
| ship_mode | VARCHAR(50) | |
| customer_id | VARCHAR(50) | FK → dim_customers |
| product_id | VARCHAR(50) | FK → dim_products |
| total_revenue | NUMERIC(12,2) | |

**`dim_customers`**: customer_id (PK), customer_name, segment, country, city, state, region.
**`dim_products`**: product_id (PK), product_name, category, sub_category.
**`forecast_sales`**: forecast_date DATE (PK, first day of month), forecasted_revenue NUMERIC(12,2).

Full DDL: [`database/schema.sql`](database/schema.sql).

## Repository structure

```text
sales-forecasting-pipeline/
├── data/train.csv                  # source transactions (9,800 rows)
├── database/schema.sql             # table definitions
├── pbix/dashboard_sales.pbit       # Power BI template (no data)
├── reports/forecast_evaluation.json# evaluation results (committed)
├── src/
│   ├── load_data.py                # ETL into PostgreSQL
│   ├── forecast_model.py           # Ridge fit + 2019 forecasts into forecast_sales
│   └── evaluate_forecast.py        # out-of-sample evaluation vs baselines
└── requirements.txt
```

## How to run (Windows, PowerShell)

```powershell
# 1. Clone and create a virtual environment
git clone https://github.com/Abd-Elmouhib-Souri/sales-forecasting-pipeline.git
cd sales-forecasting-pipeline
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Evaluate the model (no database needed)
python src/evaluate_forecast.py

# 3. Start PostgreSQL in Docker (choose your own password)
docker run --name sales-pg -e POSTGRES_PASSWORD=<your_password> -p 5432:5432 -d postgres:16
Get-Content database\schema.sql | docker exec -i sales-pg psql -U postgres -d postgres
```

Create a `.env` file at the repository root (never commit it):

```text
DB_USER=postgres
DB_PASSWORD=<your_password>
DB_HOST=localhost
DB_PORT=5432
DB_NAME=postgres
```

```powershell
# 4. Load the data, then generate the forecasts
python src/load_data.py
python src/forecast_model.py
```

## Stack

Python 3.13 · pandas · NumPy · SQLAlchemy · psycopg2 · scikit-learn · PostgreSQL (Docker) · Power BI Desktop (DAX)

---

## Résumé en français

Pipeline ETL d'un CSV de transactions vers un schéma en étoile PostgreSQL, prévision mensuelle du chiffre d'affaires par régression Ridge (tendance linéaire + indicatrices de mois), et rapport Power BI.

**Évaluation hors échantillon** (entraînement 2015–2017, test sur les 12 mois de 2018, sans mélange aléatoire) : Ridge obtient une **MAPE de 20,3 %** contre **24,9 %** pour la baseline naïve saisonnière (même mois de l'année précédente) et 67,8 % pour la moyenne mobile sur 3 mois. La validation glissante (12 origines, horizon 1 mois) confirme l'ordre : 21,0 % contre 24,9 %. Reproduction : `python src/evaluate_forecast.py`.

**Limites :** 48 points mensuels seulement, aucune variable externe, pas d'intervalle de prévision, extrapolation linéaire de la tendance.

## Author

**Abd Elmouhib Souri** — engineering student at ESPRIM (Monastir, Tunisia), Data Science & AI.
[GitHub](https://github.com/Abd-Elmouhib-Souri) · [LinkedIn](https://www.linkedin.com/in/abd-elmouhib-souri/)
