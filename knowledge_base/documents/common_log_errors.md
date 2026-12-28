# Common Application Log Errors

Frequent error signatures and their usual meaning.

## Symptoms
KeyError means a missing key or setting; PermissionError means file or role rights; DiskFull means no space left.

## Troubleshooting steps
1. Group errors by exception type and count them.
2. Start with the earliest error, not the most frequent.
3. Correlate timestamps with deployments and configuration changes.

## When to escalate
Escalate if the steps do not restore service or users remain affected.
