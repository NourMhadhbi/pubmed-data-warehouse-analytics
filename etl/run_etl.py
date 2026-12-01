
import os
import time
import psycopg2
import subprocess
import sys

DB = os.getenv("PGDATABASE", "pubmed_dw")
USER = os.getenv("PGUSER", "postgres")
PASSWORD = os.environ["PGPASSWORD"]
HOST = os.getenv("PGHOST", "postgres")
PORT = os.getenv("PGPORT", "5432")

NOTEBOOK = "/app/DW_PubMed_PostgreSQL.ipynb"
FORCE = os.getenv("FORCE_REBUILD", "0") == "1"


def connect():
    return psycopg2.connect(
        host=HOST,
        port=PORT,
        dbname=DB,
        user=USER,
        password=PASSWORD
    )


# Attendre PostgreSQL
for attempt in range(60):
    try:
        conn = connect()
        break
    except psycopg2.OperationalError:
        print("Attente de PostgreSQL...")
        time.sleep(5)
else:
    raise RuntimeError("PostgreSQL indisponible")

conn.autocommit = True

with conn.cursor() as cur:
    cur.execute("""
        CREATE TABLE IF NOT EXISTS public.etl_execution (
            id INTEGER PRIMARY KEY,
            termine BOOLEAN NOT NULL DEFAULT FALSE,
            date_execution TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        SELECT termine
        FROM public.etl_execution
        WHERE id = 1
    """)
    result = cur.fetchone()

    if result and result[0] and not FORCE:
        cur.execute("""
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'dw'
              AND table_name = 'fact_publication'
        """)
        if cur.fetchone()[0] == 1:
            print("Data Warehouse déjà construit. ETL ignoré.")
            conn.close()
            sys.exit(0)

print("Démarrage du pipeline PubMed P1 à P6...")

# Désactiver le marqueur avant reconstruction
with conn.cursor() as cur:
    cur.execute("""
        INSERT INTO public.etl_execution (id, termine)
        VALUES (1, FALSE)
        ON CONFLICT (id)
        DO UPDATE SET termine = FALSE,
                      date_execution = CURRENT_TIMESTAMP
    """)

conn.close()

# Exécuter le notebook complet
env = os.environ.copy()
env["MPLBACKEND"] = "Agg"
env["RUN_ETL"] = "1"

subprocess.run(
    [
        sys.executable,
        "-m",
        "jupyter",
        "nbconvert",
        "--to", "notebook",
        "--execute",
        "--ExecutePreprocessor.timeout=-1",
        "--output", "DW_PubMed_executed.ipynb",
        "--output-dir", "/app/resultats_dw_pg",
        NOTEBOOK
    ],
    cwd="/app",
    env=env,
    check=True
)

# Marquer le succès seulement après exécution complète
conn = connect()
conn.autocommit = True

with conn.cursor() as cur:
    cur.execute("""
        INSERT INTO public.etl_execution (id, termine)
        VALUES (1, TRUE)
        ON CONFLICT (id)
        DO UPDATE SET termine = TRUE,
                      date_execution = CURRENT_TIMESTAMP
    """)

conn.close()

print("ETL PubMed terminé avec succès.")
