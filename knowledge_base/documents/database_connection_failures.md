# Database Connection Failures

The application cannot open or keep a database connection.

## Symptoms
OperationalError connection refused; too many connections; could not connect to database; connection pool exhausted.

## Troubleshooting steps
1. Check the database service is running and reachable.
2. Verify host, port, database name and credentials in configuration.
3. Look for connection pool exhaustion and leaked connections.
4. Check recent network or firewall changes.

## When to escalate
Escalate if the steps do not restore service or users remain affected.
