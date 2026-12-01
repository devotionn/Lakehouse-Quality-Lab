"""Real Gravitino REST catalog, schema discovery and authenticated metadata grants."""

from decimal import Decimal
import os
from secrets import token_hex
import time
from uuid import uuid4
import httpx
import pytest
from lakehouse_lab.runtime import db, evidence
from lakehouse_lab.usage import Usage, estimate

pytestmark = pytest.mark.integration


def client(user, password):
    return httpx.Client(
        base_url="http://127.0.0.1:18090/api/",
        auth=(user, password),
        headers={"Accept": "application/vnd.gravitino.v1+json"},
        timeout=30,
    )


def request(c, method, path, body=None):
    r = c.request(method, path, json=body)
    if r.status_code >= 400:
        try:
            kind = r.json().get("type", "HTTP error")
        except ValueError:
            kind = "HTTP error"
        pytest.fail(f"{method} {path}: HTTP {r.status_code}, {kind}")
    result = r.json()
    assert result["code"] == 0
    return result


def identifiers(payload):
    return {item["name"] for item in payload["identifiers"]}


def test_real_metadata_access():
    password = os.environ["LAB_GOV_ADMIN_PASSWORD"]
    uid = uuid4().hex[:10]
    a, b = "tenant_a_" + uid, "tenant_b_" + uid
    alice, bob = "alice_" + uid, "bob_" + uid
    alice_pw, bob_pw = token_hex(24), token_hex(24)
    table = "governance_" + uid
    with (
        client("admin", password) as admin,
        client(alice, alice_pw) as reader,
        client(bob, bob_pw) as other,
    ):
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            try:
                if admin.get("version").status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(2)
        else:
            pytest.fail("Gravitino did not become ready with basic authentication")
        for name, pw in ((alice, alice_pw), (bob, bob_pw)):
            request(admin, "POST", "idp/users", {"user": name, "password": pw})
        for tenant, user in ((a, alice), (b, bob)):
            root = f"metalakes/{tenant}"
            request(
                admin,
                "POST",
                "metalakes",
                {"name": tenant, "comment": "isolated metadata lab", "properties": {}},
            )
            request(admin, "POST", root + "/users", {"name": user})
            request(
                admin,
                "POST",
                root + "/catalogs",
                {
                    "name": "source",
                    "type": "RELATIONAL",
                    "provider": "jdbc-mysql",
                    "comment": "actual mobility MySQL catalog",
                    "properties": {
                        "jdbc-url": "jdbc:mysql://mysql:3306?sslMode=DISABLED&allowPublicKeyRetrieval=true",
                        "jdbc-user": "lab",
                        "jdbc-password": os.environ["MYSQL_PASSWORD"],
                        "jdbc-driver": "com.mysql.cj.jdbc.Driver",
                    },
                },
            )
            assert "lab" in identifiers(request(admin, "GET", root + "/catalogs/source/schemas"))
            request(
                admin,
                "POST",
                root + "/roles",
                {
                    "name": "read_source",
                    "properties": {},
                    "securableObjects": [
                        {
                            "fullName": "source",
                            "type": "CATALOG",
                            "privileges": [{"name": "USE_CATALOG", "condition": "ALLOW"}],
                        },
                        {
                            "fullName": "source.lab",
                            "type": "SCHEMA",
                            "privileges": [
                                {"name": "USE_SCHEMA", "condition": "ALLOW"},
                                {"name": "SELECT_TABLE", "condition": "ALLOW"},
                            ],
                        },
                    ],
                },
            )
            request(
                admin,
                "PUT",
                root + f"/permissions/users/{user}/grant",
                {"roleNames": ["read_source"]},
            )
        ap = f"metalakes/{a}/catalogs/source/schemas/lab/tables"
        bp = f"metalakes/{b}/catalogs/source/schemas/lab/tables"
        assert "orders" in identifiers(request(reader, "GET", ap))
        assert "orders" in identifiers(request(other, "GET", bp))
        denied = other.get(ap + "/orders")
        assert denied.status_code in (403, 404), denied.status_code
        with client(alice, "wrong") as invalid:
            invalid_auth = invalid.get(ap + "/orders")
        assert invalid_auth.status_code == 401
        with db() as conn, conn.cursor() as cur:
            cur.execute(f"CREATE TABLE {table}(id BIGINT PRIMARY KEY,amount DECIMAL(12,4))")
            conn.commit()
        try:
            assert table in identifiers(request(reader, "GET", ap))
            before = request(reader, "GET", ap + "/" + table)["table"]
            assert {c["name"] for c in before["columns"]} == {"id", "amount"}
            with db() as conn, conn.cursor() as cur:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN note VARCHAR(40)")
                conn.commit()
            started = time.monotonic()
            after = request(reader, "GET", ap + "/" + table)["table"]
            elapsed = time.monotonic() - started
            assert {c["name"] for c in after["columns"]} == {"id", "amount", "note"}
            reject = reader.put(
                ap + "/" + table,
                json={"updates": [{"@type": "rename", "newName": table + "_other"}]},
            )
            assert reject.status_code in (403, 404)
            usage = estimate(Usage(a, uid, Decimal(str(elapsed))), Decimal("0.001"), Decimal("0"))
            evidence(
                "metadata-governance",
                {
                    "catalog": "source",
                    "namespace": "lab",
                    "before_columns": [c["name"] for c in before["columns"]],
                    "after_columns": [c["name"] for c in after["columns"]],
                    "cross_tenant_status": denied.status_code,
                    "invalid_auth_status": invalid_auth.status_code,
                    "reader_modify_status": reject.status_code,
                    "usage": usage,
                },
            )
        finally:
            with db() as conn, conn.cursor() as cur:
                cur.execute(f"DROP TABLE IF EXISTS {table}")
                conn.commit()
