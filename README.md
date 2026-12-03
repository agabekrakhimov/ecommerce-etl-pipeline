# 🛒 E-Commerce ETL Data Pipeline

An end-to-end data engineering pipeline that ingests raw e-commerce data, transforms it using **dbt**, orchestrates workflows with **Apache Airflow**, and loads clean data into a **PostgreSQL** data warehouse — all containerized with **Docker**.

---

## ⚡ Quick start

Use Python 3.11 (Airflow 2.7 does not install on 3.12). From the repo root:

```bash
make install   # runtime deps + ruff
make test      # unit tests
make lint      # ruff on src/ and tests/
make run       # extract and validate data/sample
```

The same unit tests run in a slim image that does not install Airflow or dbt:

```bash
docker build -t ecommerce-etl-pipeline .
docker run --rm ecommerce-etl-pipeline
```

The full warehouse stack (Airflow, Postgres, Redis) is still `docker-compose up -d`, described below.

---

## 🏗️ Architecture

Airflow schedules the pipeline. Each run extracts the sample CSVs, loads the raw schema, then builds staging views and marts with dbt.

```
Apache Airflow DAG (dags/ecommerce_pipeline_dag.py)
        │
        ▼
Raw CSV / API
        │
        ▼
Extract ──── src/extract.py  (schema checks)
        │
        ▼
Load ─────── src/load.py ──► PostgreSQL raw schema
        │
        ▼
Transform ── dbt staging views ──► dbt marts tables
        │
        ▼
dbt tests ──► analytics-ready tables (marts schema)
```

---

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
├── dags/
│   └── ecommerce_pipeline_dag.py   # Airflow DAG definition
├── data/sample/                    # CSVs used by make run
│   ├── orders.csv
│   ├── customers.csv
│   └── products.csv
├── dbt/
│   ├── dbt_project.yml
│   └── models/
│       ├── staging/                # Raw → cleaned staging models
│       │   ├── stg_orders.sql
│       │   └── stg_customers.sql
│       └── marts/                  # Business-ready fact/dim tables
│           ├── fct_orders.sql
│           └── dim_customers.sql
├── src/
│   ├── extract.py                  # Data extraction logic
│   ├── load.py                     # Loading to PostgreSQL
│   └── utils.py                    # Helper functions
├── tests/
│   └── test_pipeline.py            # Unit tests
├── docker-compose.yml
├── Dockerfile                      # Slim image that runs pytest
├── .dockerignore
├── Makefile
├── ruff.toml
├── requirements.txt
├── requirements-dev.txt            # ruff
└── requirements-test.txt           # pandas + pytest for the image
```

---

## 🚀 Getting Started

### Prerequisites
- Docker & Docker Compose installed
- Python 3.11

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

## 🧪 Running Tests

```bash
make test

# dbt data quality tests (needs a warehouse)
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
