## Why

Desktop can show a gateway budget in its native status window without a separate ChatGPT login. Its monthly spend contract differs from the list of limits returned by `/v1/usage`.

## What Changes

- Expose the authenticated key's unfiltered monthly USD budget at GET /v1/usage/me.
- Return unavailable if the key has no single matching budget. Keep the existing self-service response unchanged.

## Impact

Applies to api-keys and the proxy router. No migration, change to charging or new credentials. Clients opt in through their provider's usage_url.
