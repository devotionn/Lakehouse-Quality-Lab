# Engineering workflow

Read docs/requirements.md and docs/implementation-status.md before changing behaviour. Write a failing assertion tied to its scenario, implement the smallest working change and run the corresponding gate. Keep SQL time handling in UTC and money in integer minor units or fixed Decimal. Only use synthetic/public fixtures. Never commit environment files, credentials or raw service logs. Preserve failed outcomes and distinguish configuration, local execution and CI execution. An optional stack cannot promote itself to verified through an empty or skipped test selection.
