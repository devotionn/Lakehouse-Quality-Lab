# Gravitino governance experiment

`make bootstrap`, `make up seed ingest`, then `make governance`.
The optional profile pins Gravitino 1.3.1, enables local Basic authentication and
authorization, and mounts the JDBC driver in its MySQL catalog library.
REST binds 127.0.0.1:18090.

The acceptance creates two independent metalakes and authenticated users,
attaches a jdbc-mysql catalog, discovers lab.orders, creates a temporary
source table and alters its schema through MySQL. Gravitino discovers the
new column. Own-tenant discovery succeeds; cross-metalake read receives 403,
invalid password 401 and reader mutation 403.

Both catalogs access the same synthetic MySQL database. The experiment proves
metadata authorization. Physical storage and separate source identities
remain Planned. Experimental metering uses observed request time and
hypothetical rates; unknown byte counts and total cost stay null.

[Evidence](../evidence/metadata-governance.json) ·
[CI](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554) ·
[Official access control](https://gravitino.apache.org/docs/1.3.1/security/access-control)
