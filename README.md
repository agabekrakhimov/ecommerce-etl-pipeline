# 🛒 E-Commerce ETL Data Pipeline

An end-to-end data engineering pipeline that ingests raw e-commerce data, transforms it using **dbt**, orchestrates workflows with **Apache Airflow**, and loads clean data into a **PostgreSQL** data warehouse — all containerized with **Docker**.

---

## 🏗️ Architecture

```
Raw Data (CSV/API)
      │
      ▼
  [Extract]  ──── Python (src/extract.py)
      │
      ▼
  [Validate] ──── Python (src/quality.py)
      │
      ▼
  [Load]     ──── PostgreSQL (raw schema)
      │
      ▼
  [Transform] ─── dbt (staging → marts)
      │
      ▼
  [Orchestrate] ── Apache Airflow DAG
      │
      ▼
  Analytics-Ready Tables (PostgreSQL - marts schema)
```

## 📦 Tech Stack

| Layer | Tool |
|-------|------|
| Orchestration | Apache Airflow 2.7 |
| Transformation | dbt Core |
| Storage | PostgreSQL 15 |
| Language | Python 3.11 |
| Containerization | Docker + Docker Compose |

---

## 📂 Project Structure

```
ecommerce-etl-pipeline/
├── .github/
│   └── workflows/
│       └── tests.yml                # Runs pytest on push and pull request
├── dags/
│   └── ecommerce_pipeline_dag.py   # Airflow DAG definition
├── dbt/
│   ├── dbt_project.yml
│   └── models/
│       ├── staging/                 # Raw → cleaned staging models
│       │   ├── stg_orders.sql
│       │   ├── stg_customers.sql
│       │   └── stg_products.sql
│       └── marts/                   # Business-ready fact/dim tables
│           ├── fct_orders.sql
│           └── dim_customers.sql
├── src/
│   ├── extract.py                   # Data extraction logic
│   ├── load.py                      # Loading to PostgreSQL
│   ├── quality.py                   # Schema, null, duplicate, and range checks
│   └── utils.py                     # Helper functions
├── tests/
│   ├── test_pipeline.py             # Unit tests
│   └── test_quality.py              # Data quality unit tests
├── data/sample/                     # Sample datasets
├── docker-compose.yml
└── requirements.txt
```

---

## 🚀 Getting Started

### Prerequisites
- Docker & Docker Compose installed
- Python 3.11+

### 1. Clone the repository
```bash
git clone https://github.com/agabekrakhimov/ecommerce-etl-pipeline.git
cd ecommerce-etl-pipeline
```

### 2. Start all services
```bash
docker-compose up -d
```
This starts Airflow (webserver + scheduler), PostgreSQL, and Redis.

### 3. Access Airflow UI
```
URL: http://localhost:8080
Username: admin
Password: admin
```

### 4. Trigger the pipeline
Enable the `ecommerce_pipeline` DAG in the Airflow UI and trigger a run.

### 5. Run dbt transformations manually (optional)
```bash
pip install -r requirements.txt
cd dbt
dbt run
dbt test
```

---

## 📊 Data Model

### Staging Layer
| Model | Description |
|-------|-------------|
| `stg_orders` | Cleaned orders with parsed dates and validated amounts |
| `stg_customers` | Deduplicated customer records with standardized fields |
| `stg_products` | Products with category normalization |

### Marts Layer
| Model | Description |
|-------|-------------|
| `fct_orders` | Fact table: one row per order line item |
| `dim_customers` | Dimension table: customer profile + lifetime metrics |

---

## ✅ Data Quality

`src/quality.py` checks each batch before it is loaded into the `raw` schema. A failure raises `DataQualityError` (a `ValueError`) and stops the Airflow task before those rows are written. dbt still cleans rows that pass these checks.

| Check | Orders | Customers | Products |
|-------|--------|-----------|----------|
| Schema | required order columns | required customer columns, email contains `@` | required product columns |
| Nulls | ids, order date, quantity, price, status | id, name, email, country, signup date | id, name, category, cost, price |
| Duplicates | one row per `(order_id, product_id)` | one row per `customer_id` | one row per `product_id` |
| Ranges | `quantity > 0`, `unit_price > 0`, order date not in the future, ship date on or after the order date | signup date not in the future | `unit_price > 0`, `unit_cost >= 0` |

The extract and load tasks both call `validate_orders`, `validate_customers`, and `validate_products`.

## 🧪 Running Tests

Install the libraries the unit tests import, then run pytest from the repo root:

```bash
pip install pandas==2.1.4 numpy==1.26.2 pytest==7.4.3
pytest tests/ -v
```

That command covers schema validation and the data quality checks. GitHub Actions runs the same `pytest tests/ -v` command on every push to `main` and on every pull request (`.github/workflows/tests.yml`, Python 3.11).

Warehouse tests still need a running Postgres and dbt profile:

```bash
cd dbt && dbt test
```

---

## 📈 Sample Output

After a full pipeline run, you can query analytics-ready data:

```sql
-- Monthly revenue by product category
SELECT
    DATE_TRUNC('month', order_date) AS month,
    product_category,
    SUM(total_amount)               AS revenue,
    COUNT(DISTINCT order_id)        AS num_orders
FROM marts.fct_orders
GROUP BY 1, 2
ORDER BY 1, 3 DESC;
```

---

## 🔧 Configuration

All settings are managed via environment variables in `docker-compose.yml`:

| Variable | Description |
|----------|-------------|
| `POSTGRES_DB` | Database name |
| `POSTGRES_USER` | DB username |
| `POSTGRES_PASSWORD` | DB password |
| `AIRFLOW_DB_URI` | Airflow metadata DB connection string |

---

## 📚 What I Learned

- Building production-style ELT pipelines with separation of concerns
- Writing modular dbt models with staging and mart layers
- Scheduling and monitoring workflows with Airflow
- Containerizing a multi-service data stack with Docker Compose

---

## 🤝 Connect

**Ogabek Rakhimov** — [LinkedIn](https://www.linkedin.com/in/ogabekrakhimov/) | [GitHub](https://github.com/agabekrakhimov)
