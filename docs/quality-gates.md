# Quality gates

| Trigger | Checks | Failure evidence |
|---|---|---|
| Pull request | Ruff lint and format, mypy, selected Pytest unit and regression tests, coverage, dependency audit and high-severity Bandit scan | JUnit XML, coverage output, Allure raw results, audit findings |
| Push to build branch or main | Same fast gate plus real Docker persistence | Independent Spark smoke, MySQL/MinIO, metadata, recovery, service logs on failure |
| Weekly / manual | Select the workload and runner architecture; full includes query timings and isolated dependency outages | Raw observations, resource limits, checkpoint and snapshot evidence, generated Allure HTML |
| Phase 2 push / manual | Independently seeded real Doris, Kyuubi, Uvicorn, standalone Spark, Gravitino and real trigger CDC jobs | Per-module JUnit/Allure/JSON; distributed Spark event logs |
| Capacity calibration | Separate fresh volumes per 10K, 100K, 1M scale | Golden rows, timings, resource limits and raw Spark event logs |

The reusable JVM preparation workflow fills content-keyed caches for versioned
JARs and the Allure CLI archive before parallel persistence jobs. Each restored
artifact is independently verified against the pinned SHA-256. Transient Maven
Central throttling and retrieval failures are retried with bounded backoff
against the official Central endpoints. Failed downloads remain CI failures.

A rule execution error is a gate failure at error severity. Unexpectedly passing dirty controls fail a test. No-op reruns are tested by reconciling business state. Skips and deselected markers do not extend coverage. Audit checks Python packages for published advisories; Bandit checks high-severity findings. Neither replaces image or JVM dependency security review. Coverage is measured for the selected run; a fast-suite percentage excludes work performed in other jobs. Enforcing required GitHub checks in branch protection is an owner setting.
