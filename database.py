import sqlite3

from auth import hash_password

DB_FILE = "users.db"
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


def run_sql(sql, values=()):
    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row
    rows = [dict(row) for row in connection.execute(sql, values).fetchall()]
    connection.commit()
    connection.close()
    return rows


def setup_database():
    for table in ["chats", "documents", "users", "tenants"]:
        run_sql(f"DROP TABLE IF EXISTS {table}")
    run_sql("CREATE TABLE tenants (id INTEGER PRIMARY KEY, name TEXT)")
    run_sql("CREATE TABLE users (username TEXT PRIMARY KEY, password_hash TEXT, role TEXT, tenant_id INTEGER)")
    run_sql("CREATE TABLE documents (id INTEGER PRIMARY KEY, tenant_id INTEGER, title TEXT, content TEXT)")
    run_sql("CREATE TABLE chats (id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id INTEGER, username TEXT, message TEXT)")
    for tenant in TENANTS:
        run_sql("INSERT INTO tenants VALUES (?, ?)", tenant)
    for username, password, role, tenant_id in USERS:
        run_sql("INSERT INTO users VALUES (?, ?, ?, ?)", (username, hash_password(password), role, tenant_id))
    for document in DOCUMENTS:
        run_sql("INSERT INTO documents VALUES (?, ?, ?, ?)", document)


def get_user(username):
    rows = run_sql("SELECT * FROM users WHERE username = ?", (username,))
    if not rows:
        return None
    return rows[0]


def list_documents(tenant_id):
    return run_sql("SELECT id, title, content FROM documents WHERE tenant_id = ?", (tenant_id,))


def get_document(tenant_id, document_id):
    rows = run_sql("SELECT id, title, content FROM documents WHERE tenant_id = ? AND id = ?", (tenant_id, document_id))
    if not rows:
        return None
    return rows[0]


def save_chat(tenant_id, username, message):
    run_sql("INSERT INTO chats (tenant_id, username, message) VALUES (?, ?, ?)", (tenant_id, username, message))


def list_chats(tenant_id):
    return run_sql("SELECT id, username, message FROM chats WHERE tenant_id = ?", (tenant_id,))


if __name__ == "__main__":
    setup_database()
    for username, password, role, tenant_id in USERS:
        print(f"User {username} ({role}) in tenant {tenant_id}, hash {get_user(username)['password_hash'][:20]}...")
    print("Tenant A documents:", [doc["title"] for doc in list_documents(1)])
    print("Tenant B documents:", [doc["title"] for doc in list_documents(2)])
