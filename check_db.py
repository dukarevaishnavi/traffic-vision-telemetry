import os
import psycopg2

conn = psycopg2.connect(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    dbname=os.getenv("DB_NAME", "vehicle_analytics"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD", "vaish8485"),
)
cur = conn.cursor()
cur.execute(
    "SELECT column_name, data_type FROM information_schema.columns "
    "WHERE table_name='vehicle_events' ORDER BY ordinal_position;"
)
for col in cur.fetchall():
    print(col)

cur.execute("SELECT COUNT(*) FROM vehicle_events;")
print("Total rows:", cur.fetchone()[0])
conn.close()
