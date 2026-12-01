from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest
from lakehouse_lab.paimon import session
from lakehouse_lab.runtime import evidence

pytestmark = [pytest.mark.paimon, pytest.mark.integration]


@pytest.fixture(scope="module")
def pm(tmp_path_factory):
    s = session(tmp_path_factory.mktemp("paimon"))
    s.sql("CREATE NAMESPACE IF NOT EXISTS pm.work")
    yield s
    s.stop()


@pytest.fixture
def table(pm):
    name = "pm.work.t" + uuid4().hex[:12]
    yield name
    pm.sql(f"DROP TABLE IF EXISTS {name}")


def data(s, t):
    return [tuple(r) for r in s.sql(f"SELECT * FROM {t} ORDER BY id").take(20)]


def snapshots(s, t):
    return [
        r.asDict()
        for r in s.sql(
            f"SELECT * FROM pm.work.`{t.split('.')[-1]}$snapshots` ORDER BY snapshot_id"
        ).take(20)
    ]


def test_append_and_concurrent_writers(pm, table):
    pm.sql(f"CREATE TABLE {table} (id INT) USING paimon")

    def put(key):
        pm.newSession().sql(f"INSERT INTO {table} VALUES ({key})")

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(put, [1, 2]))
    pm.sql(f"INSERT INTO {table} VALUES(2)")
    assert data(pm, table) == [(1,), (2,), (2,)]
    evidence("paimon-append", {"rows": data(pm, table), "snapshots": snapshots(pm, table)})


def test_dedup_sequence_delete_and_compact(pm, table):
    pm.sql(f"""CREATE TABLE {table} (id INT,rev INT,amount INT) USING paimon
        TBLPROPERTIES ('primary-key'='id','bucket'='1','sequence.field'='rev','merge-engine'='deduplicate','changelog-producer'='input')""")
    pm.sql(f"INSERT INTO {table} SELECT 1,cast(id as int),cast(id*10 as int) FROM range(1,51)")
    pm.sql(f"INSERT INTO {table} VALUES(1,2,20),(1,50,500)")
    assert data(pm, table) == [(1, 50, 500)]
    pm.sql(f"DELETE FROM {table} WHERE id=1")
    assert data(pm, table) == []
    pm.sql(f"INSERT INTO {table} VALUES(1,51,510)")
    before = data(pm, table)
    pm.sql(f"CALL pm.sys.compact(table=>'{table.removeprefix('pm.')}')")
    assert data(pm, table) == before == [(1, 51, 510)]
    evidence(
        "paimon-deduplicate",
        {"snapshots": snapshots(pm, table), "before": before, "after": data(pm, table)},
    )


@pytest.mark.parametrize(
    "engine,expected", [("partial-update", [(1, 30, 5)]), ("aggregation", [(1, 50, 5)])]
)
def test_merge_semantics(pm, table, engine, expected):
    opts = (
        ",'fields.a.aggregate-function'='sum','fields.b.aggregate-function'='sum'"
        if engine == "aggregation"
        else ""
    )
    pm.sql(f"""CREATE TABLE {table}(id INT,a INT,b INT) USING paimon TBLPROPERTIES
        ('primary-key'='id','bucket'='1','merge-engine'='{engine}'{opts})""")
    pm.sql(f"INSERT INTO {table} VALUES (1,20,5)")
    pm.sql(f"INSERT INTO {table} VALUES (1,30,NULL)")
    assert data(pm, table) == expected
    evidence(
        "paimon-" + engine,
        {"expected": expected, "actual": data(pm, table), "snapshots": snapshots(pm, table)},
    )


def test_reconsume_snapshot_interval(pm, table):
    pm.sql(f"""CREATE TABLE {table}(id INT,v INT) USING paimon TBLPROPERTIES
       ('primary-key'='id','bucket'='1','changelog-producer'='input')""")
    pm.sql(f"INSERT INTO {table} VALUES(1,10)")
    start = snapshots(pm, table)[-1]["snapshot_id"]
    pm.sql(f"INSERT INTO {table} VALUES(1,11),(2,20)")
    end = snapshots(pm, table)[-1]["snapshot_id"]
    query = f"SELECT id,v FROM paimon_incremental_query('{table}',{start},{end}) ORDER BY id"

    def read():
        return [tuple(r) for r in pm.sql(query).take(10)]

    first = read()
    assert first == read() == [(1, 11), (2, 20)]
    evidence(
        "paimon-changelog",
        {"start_exclusive": start, "end_inclusive": end, "first": first, "replayed": read()},
    )
