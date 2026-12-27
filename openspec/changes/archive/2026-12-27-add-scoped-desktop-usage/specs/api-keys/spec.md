## ADDED Requirements

### Requirement: Scoped Desktop quota selection
The authenticated Desktop quota reader SHALL select a model-independent key limit before considering subscription data. It SHALL preserve actual reset times and compute ratios from unrounded counters, including fractional credits. A key with only model-specific rules MUST NOT fall back to subscription data when there is no model context.

#### Scenario: Key limit active
- **GIVEN** the key has a five-hour credit rule with a limit of 100 and 59 credits spent
- **WHEN** the client requests the key's remaining quota
- **THEN** the response represents 41 percent left until that rule resets regardless of the upstream pool

#### Scenario: No key limits
- **WHEN** the key has no rules and account pool reporting is allowed
- **THEN** only usable subscription accounts within the key's assignment scope contribute
- **AND** each window uses a capacity-weighted ratio from live measurements and the earliest contributing reset

#### Scenario: No safe reading
- **WHEN** the permitted account set is empty, reporting is disabled, or there is no measured window with a future reset
- **THEN** the reader returns HTTP 404 without exposing quotas from other accounts or inventing unused capacity

#### Scenario: Older installer
- **WHEN** a client requests GET `/v1/usage`
- **THEN** the server advertises support via a response header without changing the existing response body

#### Scenario: Several concurrent limits
- **WHEN** multiple key-wide rules or multiple scoped windows apply
- **THEN** use the smallest unrounded remaining fraction, preferring the shortest duration and earliest reset for ties

## MODIFIED Requirements

### Requirement: Native Desktop monthly key spend
GET `/v1/usage/me` and its trailing-slash form SHALL require the same bearer-key validation as GET `/v1/usage` even when general proxy authentication is disabled. The endpoint SHALL return the selected quota under the scoped selection rules. Only a real model-independent monthly USD budget SHALL produce monetary values by default.

#### Scenario: Current key has one monthly dollar budget
- **WHEN** the selected rule is a monthly dollar budget
- **THEN** the server returns one `month` entry under `usage_periods` with UTC epoch start and end derived from that budget's reset and duration, six-place USD strings and top-level `reached` from the unrounded counters
- **AND** the response is marked `Cache-Control: no-store`

#### Scenario: No unambiguous monthly budget
- **WHEN** the selected quota uses a different period, a non-monetary unit or upstream capacity
- **THEN** the response describes its actual source, metric, window, remaining percentage and reset time
- **AND** only an explicit request with `display=percent` includes a synthetic monthly USD gauge out of 100 marked as a display scale, with the selected window's real reset
- **AND** the display conversion MUST NOT change accounting or enforcement

#### Scenario: Missing reading
- **WHEN** no quota can be selected safely
- **THEN** the server returns HTTP 404 with `Cache-Control: no-store`

#### Scenario: No valid key
- **WHEN** the request lacks a valid proxy key
- **THEN** the server returns the existing HTTP 401 authentication error
