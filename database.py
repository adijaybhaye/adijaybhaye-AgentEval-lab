import pyodbc
import json


SERVER = r"LAPTOP-9R570S6K\SQLEXPRESS"
DATABASE = "AgentEvalLab"


def get_connection():
    connection_string = (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        f"SERVER={SERVER};"
        f"DATABASE={DATABASE};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )

    return pyodbc.connect(connection_string)


def create_tables():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        IF OBJECT_ID('dbo.evaluation_results', 'U') IS NULL
        BEGIN
            CREATE TABLE dbo.evaluation_results (
                id INT IDENTITY(1,1) PRIMARY KEY,
                question NVARCHAR(MAX),
                answer NVARCHAR(MAX),
                score_percentage FLOAT,
                status NVARCHAR(50),
                created_at DATETIME2 DEFAULT SYSDATETIME()
            )
        END
    """)

    conn.commit()
    cursor.close()
    conn.close()


def save_result(result):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO dbo.evaluation_results
        (question, answer, score_percentage, status)
        VALUES (?, ?, ?, ?)
    """,
        result.get("question", ""),
        result.get("answer", ""),
        result.get("score_percentage", 0),
        result.get("status", "")
    )

    conn.commit()
    cursor.close()
    conn.close()


def get_results():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, question, answer, score_percentage,
               status, created_at
        FROM dbo.evaluation_results
        ORDER BY id DESC
    """)

    rows = cursor.fetchall()

    results = [
        {
            "id": row[0],
            "question": row[1],
            "answer": row[2],
            "score_percentage": row[3],
            "status": row[4],
            "created_at": str(row[5])
        }
        for row in rows
    ]

    cursor.close()
    conn.close()

    return results