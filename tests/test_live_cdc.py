"""Real MySQL DML captured by transactional triggers, then replayed to Iceberg."""

import os
import pytest
from lakehouse_lab.runtime import db, evidence
from lakehouse_lab.live_cdc import setup, sync, LIVE_SLOT
from lakehouse_lab.pipeline import namespace
from lakehouse_lab.publication import read_manifest, pinned_table

pytestmark = pytest.mark.integration


def source_rows():
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT count(*),sum(amount_cents),sum(IF(status='paid',amount_cents,0)) FROM live_orders"
        )
        return tuple(cur.fetchone())


def test_transactional_capture(spark):
    setup(spark)
    sync(spark)
    n = int(os.environ["LAB_SIZE"])
    table = namespace("dwd", LIVE_SLOT) + ".orders"
    initial = read_manifest(LIVE_SLOT)
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT seq FROM live_cdc_clock WHERE id=1")
        low = cur.fetchone()[0]
        key = n + 1000 + low * 2
        cur.execute("INSERT INTO live_orders VALUES (%s,%s,99,'paid')", (key, key))
        conn.rollback()
        cur.execute("SELECT seq FROM live_cdc_clock WHERE id=1")
        assert cur.fetchone()[0] == low
        cur.execute("INSERT INTO live_orders VALUES (%s,%s,99,'paid')", (key, key))
        cur.execute("UPDATE live_orders SET amount_cents=100 WHERE id=%s", (key,))
        cur.execute("DELETE FROM live_orders WHERE id=%s", (key,))
        cur.execute("INSERT INTO live_orders VALUES (%s,%s,777,'paid')", (key + 1, key + 1))
        conn.commit()
    high = low + 4
    with pytest.raises(ConnectionError):
        sync(spark, high, fail_after_commit=True)
    assert read_manifest(LIVE_SLOT) == initial
    sync(spark, high)
    sync(spark, high)
    final = read_manifest(LIVE_SLOT)
    assert final["watermark"] == high
    sql = f"SELECT count(*),sum(amount_cents),sum(paid_cents) FROM {pinned_table(final, table)}"
    actual = tuple(spark.sql(sql).first())
    assert actual == source_rows()
    assert spark.sql(f"SELECT count(*) FROM {table} WHERE id={key}").first()[0] == 0
    assert spark.sql(f"SELECT amount_cents FROM {table} WHERE id={key + 1}").first()[0] == 777
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT op FROM live_cdc_events WHERE seq>%s AND seq<=%s ORDER BY seq", (low, high)
        )
        event_ops = [r[0] for r in cur.fetchall()]
    assert event_ops == ["I", "U", "D", "I"]
    evidence(
        "live-cdc",
        {
            "feed": "mysql transactional triggers",
            "before": initial,
            "after": final,
            "actual": actual,
            "source": source_rows(),
            "captured_ops": event_ops,
        },
    )
