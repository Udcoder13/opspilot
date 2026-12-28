# Deployment Failures

A release does not build, start or pass health checks.

## Symptoms
Deployment failed; build error; ModuleNotFoundError; health check failed after release.

## Troubleshooting steps
1. Read the build log for the first error.
2. Verify dependency versions are pinned and installed.
3. Confirm required environment variables exist on the target.
4. Roll back, then fix and redeploy in staging.

## When to escalate
Escalate if the steps do not restore service or users remain affected.
