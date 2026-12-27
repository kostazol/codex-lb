## MODIFIED Requirements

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
- **THEN** select five hours, then seven days (including weekly), then monthly, then daily if no preferred window exists
- **AND** only within the chosen period, select the smallest unrounded remaining fraction and use the earliest reset for ties
