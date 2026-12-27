# Scoped quota in Codex Desktop

## Why
The provider usage reader exposes a single spending gauge. A key can instead have short, weekly, token or credit limits, and an unrestricted key can be backed by only a subset of the proxy's accounts. Global totals give these users the wrong denominator.

## What Changes
- Select the controlling quota for the authenticated key, then fall back to its permitted account capacity only when there are no key limits.
- Keep the monthly USD contract intact for real budgets. Expose the actual source, window and remaining percentage for other quota types and isolate any display conversion from billing.
- Advertise the new reader to the provider installer. Preserve existing usage JSON, enforcement and quota visibility.

## Impact
The change affects local usage reads and provider configuration. No database migration or provider request is required.
