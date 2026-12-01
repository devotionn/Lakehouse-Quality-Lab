# Contributing

Start from a scenario in docs/requirements.md. Add a failing control, capture the failure, implement the change and run the narrow gate followed by the relevant persistence suite. Run `make lint test` before submitting. Include seed, scale, dependency versions, backend and a link to test results. Mark a new integration Not Verified until its real endpoints have been exercised. Never check in .env, signed URLs, service logs with credentials, or enterprise datasets.

Dependency changes require an upstream release link, lockfile update and execution against affected engines. Synthetic business metrics use cents and UTC. SQL reconciliation must keep detailed comparisons in the engine. New formats and gateways must remain optional.
