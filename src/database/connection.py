"""
Global Vessel Intelligence System (GVIS)

Reusable MySQL database connection module.
"""

import os
import logging
from pathlib import Path
from contextlib import contextmanager

import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv


# Project configuration
BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env", override=True)

logger = logging.getLogger(__name__)


def get_connection():
    """
    Establish and return a MySQL database connection.
    """

    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
            connection_timeout=10,
            autocommit=False,
            charset="utf8mb4",
            time_zone="+00:00"
        )

        logger.info("MySQL connection established.")

        return connection

    except Error:
        logger.exception("MySQL connection failed.")
        raise


@contextmanager
def database_connection():
    """
    Manage database connections and transactions.

    Commits successful transactions, rolls back failed
    transactions and closes connections automatically.
    """

    connection = get_connection()

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
        logger.info("MySQL connection closed.")


def test_connection():
    """
    Verify database connectivity and available tables.
    """

    with database_connection() as connection:

        cursor = connection.cursor()

        try:
            cursor.execute(
                "SELECT VERSION(), DATABASE()"
            )

            version, database = cursor.fetchone()

            print("=" * 55)
            print("GVIS DATABASE CONNECTION TEST")
            print("=" * 55)

            print("Connection Status : SUCCESS")
            print(f"MySQL Version     : {version}")
            print(f"Database          : {database}")

            cursor.execute("SHOW TABLES")

            tables = cursor.fetchall()

            print(f"Total Tables      : {len(tables)}")

            print("\nAvailable Tables:")

            for table in tables:
                print(f"  - {table[0]}")

            print("=" * 55)

        finally:
            cursor.close()


if __name__ == "__main__":
    test_connection()
