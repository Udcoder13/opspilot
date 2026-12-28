# Application Crashes

The process exits or restarts unexpectedly.

## Symptoms
Application crashed; worker killed; OutOfMemory; segmentation fault; restart loop.

## Troubleshooting steps
1. Read the last log lines before the exit.
2. Check memory usage and out-of-memory kills.
3. Identify the input or job running at the time of the crash.
4. Roll back recent code or dependency upgrades.

## When to escalate
Escalate if the steps do not restore service or users remain affected.
