"""Create three future slots in a disposable demo database."""

import os

import psycopg

if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("""INSERT INTO voice_slots SELECT date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
          + interval '1 day' + n*interval '1 hour' FROM generate_series(10,12) n ON CONFLICT DO NOTHING""")
