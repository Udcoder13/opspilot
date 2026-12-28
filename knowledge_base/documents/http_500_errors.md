# HTTP 500 Internal Server Error

A 500 response means the server raised an unhandled exception.

## Symptoms
HTTP 500 errors starting right after a deployment; traceback in the application log; missing environment variable; unapplied database migration.

## Troubleshooting steps
1. Read the traceback in the application log and find the first exception.
2. Compare environment variables with the previous release.
3. Check for unapplied migrations (python manage.py showmigrations).
4. If errors began with a deployment, roll back to the last good release.

## When to escalate
Escalate if the steps do not restore service or users remain affected.
