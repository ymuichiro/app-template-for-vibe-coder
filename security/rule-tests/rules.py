# Semgrep test-only fixtures; never imported by the app or packaged into its image.
# ruleid: python-dynamic-sql
cursor.execute(f"SELECT id FROM users WHERE name = '{username}'")
# ok: python-dynamic-sql
cursor.execute("SELECT id FROM users WHERE name = %s", (username,))
# ruleid: python-destructive-sql
cursor.execute("DELETE FROM documents")
# ok: python-destructive-sql
cursor.execute("DELETE FROM documents WHERE id = %s", (document_id,))
for item in items:
    # ruleid: python-db-query-in-loop
    cursor.execute("SELECT id FROM documents WHERE id = %s", (item,))
# ruleid: python-unbounded-sql-read
cursor.fetchall()
# ruleid: python-no-dynamic-file-path
open(user_path)
# ok: python-no-dynamic-file-path
open("/app/static-known-file")
# ruleid: python-unsafe-archive-extraction
archive.extractall(user_path)
