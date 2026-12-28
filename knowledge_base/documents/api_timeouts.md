# API Timeout Issues

A request takes longer than the client or gateway allows.

## Symptoms
Request timeout; 504 gateway timeout; upstream timed out; slow endpoint.

## Troubleshooting steps
1. Identify which upstream call or query is slow.
2. Check the health and latency of dependent services.
3. Set explicit timeouts with limited retries and backoff.
4. Add indexes or move long work to a background job.

## When to escalate
Escalate if the steps do not restore service or users remain affected.
