import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

from auth import hash_password

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://app_user:app_password@localhost:5432/week7")
TENANTS = [(1, "Tenant A"), (2, "Tenant B")]
USERS = [
    ("arun", "arun@123", "user", 1),
    ("priya", "priya@123", "viewer", 1),
    ("kavin", "kavin@123", "user", 2),
    ("meena", "meena@123", "viewer", 2),
]
DOCUMENTS = [
    (1, 1, "Tenant A refund policy", "Refunds within 30 days."),
    (2, 1, "Tenant A price list", "Plan Basic costs 499."),
    (3, 2, "Tenant B holiday list", "Office closed on 25 December."),
    (4, 2, "Tenant B salary sheet", "Private salary data of tenant B."),
]


def connect(tenant_id=None):
    connection = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    if tenant_id is not None:
        connection.execute(f"SET LOCAL app.tenant_id = '{int(tenant_id)}'")
    return connection


def setup_database():
    with connect() as connection:
        connection.execute("TRUNCATE chats, documents, users, tenants")
        for tenant in TENANTS:
            connection.execute("INSERT INTO tenants VALUES (%s, %s)", tenant)
        for username, password, role, tenant_id in USERS:
            values = (username, hash_password(password), role, tenant_id)
            connection.execute("INSERT INTO users VALUES (%s, %s, %s, %s)", values)
    for document in DOCUMENTS:
        with connect(document[1]) as connection:
            connection.execute("INSERT INTO documents VALUES (%s, %s, %s, %s)", document)


def get_user(username):
    with connect() as connection:
        return connection.execute("SELECT * FROM users WHERE username = %s", (username,)).fetchone()


def list_documents(connection, tenant_id):
    sql = "SELECT id, title, content FROM documents WHERE tenant_id = %s ORDER BY id"
    return connection.execute(sql, (tenant_id,)).fetchall()


def get_document(connection, tenant_id, document_id):
    sql = "SELECT id, title, content FROM documents WHERE tenant_id = %s AND id = %s"
    return connection.execute(sql, (tenant_id, document_id)).fetchone()


def save_chat(connection, tenant_id, username, message):
    sql = "INSERT INTO chats (tenant_id, username, message) VALUES (%s, %s, %s)"
    connection.execute(sql, (tenant_id, username, message))


def list_chats(connection, tenant_id):
    return connection.execute("SELECT id, username, message FROM chats WHERE tenant_id = %s", (tenant_id,)).fetchall()


if __name__ == "__main__":
    setup_database()
    for username, password, role, tenant_id in USERS:
        print(f"User {username} ({role}) in tenant {tenant_id}, hash {get_user(username)['password_hash'][:20]}...")
    for tenant_id in [1, 2]:
        with connect(tenant_id) as connection:
            print(f"Tenant {tenant_id} documents:", [doc["title"] for doc in list_documents(connection, tenant_id)])
