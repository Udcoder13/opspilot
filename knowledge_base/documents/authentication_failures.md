# Authentication Failures

Users or services cannot prove their identity.

## Symptoms
401 unauthorized; 403 forbidden; login failed; token expired; invalid signature.

## Troubleshooting steps
1. Distinguish 401 (not authenticated) from 403 (not permitted).
2. Check token expiry and server clock skew.
3. Verify signing keys or secrets were not rotated.
4. Check account lockout and permission changes.

## When to escalate
Escalate if the steps do not restore service or users remain affected.
