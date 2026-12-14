import psycopg

from database import connect

QUERY = "SELECT id, tenant_id, title FROM documents ORDER BY id"
lines = [f"Query without a tenant filter: {QUERY}", ""]
for tenant_id in [1, 2]:
    with connect(tenant_id) as connection:
        rows = connection.execute(QUERY).fetchall()
    lines.append(f"SET LOCAL app.tenant_id = '{tenant_id}' -> {len(rows)} rows")
    for row in rows:
        lines.append(f"  {row['id']} | tenant {row['tenant_id']} | {row['title']}")
try:
    with connect() as connection:
        connection.execute(QUERY).fetchall()
except psycopg.Error as error:
    lines.append(f"No app.tenant_id set -> error, no rows: {str(error).splitlines()[0]}")

print("\n".join(lines))
with open("proof_results.txt", "w", encoding="utf-8") as file:
    file.write("\n".join(lines) + "\n")
