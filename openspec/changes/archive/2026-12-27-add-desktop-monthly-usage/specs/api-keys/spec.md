## ADDED Requirements

### Requirement: Native Desktop monthly key spend
GET `/v1/usage/me` and its trailing-slash form SHALL require the same bearer-key validation as GET `/v1/usage` even when general proxy authentication is disabled. The response SHALL contain only the authenticated key's single model-independent `cost_usd` limit with window `monthly`. It MUST NOT substitute account, pool, token, credits or model-specific limits.

#### Scenario: Current key has one monthly dollar budget
- **WHEN** an authenticated key has one eligible budget
- **THEN** the server returns one `month` entry under `usage_periods` with UTC epoch start and end derived from that budget's reset and duration, six-place USD strings under `current_usage_amount` and `effective_usage_limit`, and top-level `reached` from the unrounded counters
- **AND** the response is marked `Cache-Control: no-store`

#### Scenario: No unambiguous monthly budget
- **WHEN** no eligible budget exists or more than one matches
- **THEN** the server returns HTTP 404 without exposing another budget

#### Scenario: No valid key
- **WHEN** the request lacks a valid proxy key
- **THEN** the server returns the existing HTTP 401 authentication error
