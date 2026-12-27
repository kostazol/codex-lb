from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.core.usage.credit_pricing import CREDIT_SCALE
from app.core.utils.time import naive_utc_to_epoch, utcnow
from app.db.models import Account, AccountStatus, ApiKeyLimit, LimitType, LimitWindow, UsageHistory
from app.db.session import SessionLocal
from app.modules.api_keys.repository import ApiKeysRepository
from app.modules.api_keys.service import ApiKeyCreateData, ApiKeysService, LimitRuleInput
from app.modules.request_logs.repository import RequestLogsRepository

pytestmark = pytest.mark.integration


async def _create_api_key(
    *,
    name: str,
    limits: list[LimitRuleInput] | None = None,
    usage_sections: str = "upstream_limits,account_pool_usage",
) -> tuple[str, str]:
    async with SessionLocal() as session:
        service = ApiKeysService(ApiKeysRepository(session))
        created = await service.create_key(
            ApiKeyCreateData(
                name=name,
                allowed_models=None,
                usage_sections=usage_sections,
                limits=limits or [],
            )
        )
    return created.id, created.key


async def _seed_upstream_usage(*, now) -> None:
    suffix = str(int(now.timestamp() * 1_000_000))
    account_a_id = f"acc-plus-a-{suffix}"
    account_b_id = f"acc-plus-b-{suffix}"

    async with SessionLocal() as session:
        session.add_all(
            [
                Account(
                    id=account_a_id,
                    chatgpt_account_id=f"chatgpt-plus-a-{suffix}",
                    email=f"plus-a-{suffix}@example.com",
                    plan_type="plus",
                    access_token_encrypted=b"a",
                    refresh_token_encrypted=b"b",
                    id_token_encrypted=b"c",
                    last_refresh=now,
                    status=AccountStatus.ACTIVE,
                    reset_at=None,
                ),
                Account(
                    id=account_b_id,
                    chatgpt_account_id=f"chatgpt-plus-b-{suffix}",
                    email=f"plus-b-{suffix}@example.com",
                    plan_type="plus",
                    access_token_encrypted=b"d",
                    refresh_token_encrypted=b"e",
                    id_token_encrypted=b"f",
                    last_refresh=now,
                    status=AccountStatus.ACTIVE,
                    reset_at=None,
                ),
                UsageHistory(
                    account_id=account_a_id,
                    recorded_at=now,
                    window="primary",
                    used_percent=10.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(hours=4)),
                    window_minutes=300,
                ),
                UsageHistory(
                    account_id=account_b_id,
                    recorded_at=now,
                    window="primary",
                    used_percent=20.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(hours=4)),
                    window_minutes=300,
                ),
                UsageHistory(
                    account_id=account_a_id,
                    recorded_at=now,
                    window="secondary",
                    used_percent=20.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(days=6)),
                    window_minutes=10080,
                ),
                UsageHistory(
                    account_id=account_b_id,
                    recorded_at=now,
                    window="secondary",
                    used_percent=30.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(days=6)),
                    window_minutes=10080,
                ),
            ]
        )
        await session.commit()


async def _seed_upstream_usage_partial(
    *,
    now,
    windows: tuple[str, ...],
    primary_reset_at: int | None | object = ...,
    secondary_reset_at: int | None | object = ...,
) -> None:
    suffix = str(int(now.timestamp() * 1_000_000))
    account_id = f"acc-plus-partial-{suffix}"

    entries: list[Account | UsageHistory] = [
        Account(
            id=account_id,
            chatgpt_account_id=f"chatgpt-plus-partial-{suffix}",
            email=f"plus-partial-{suffix}@example.com",
            plan_type="plus",
            access_token_encrypted=b"a",
            refresh_token_encrypted=b"b",
            id_token_encrypted=b"c",
            last_refresh=now,
            status=AccountStatus.ACTIVE,
            reset_at=None,
        )
    ]

    if "primary" in windows:
        if primary_reset_at is ...:
            primary_reset: int | None = naive_utc_to_epoch(now + timedelta(hours=4))
        else:
            primary_reset = primary_reset_at
        entries.append(
            UsageHistory(
                account_id=account_id,
                recorded_at=now,
                window="primary",
                used_percent=10.0,
                reset_at=primary_reset,
                window_minutes=300,
            )
        )
    if "secondary" in windows:
        if secondary_reset_at is ...:
            secondary_reset: int | None = naive_utc_to_epoch(now + timedelta(days=6))
        else:
            secondary_reset = secondary_reset_at
        entries.append(
            UsageHistory(
                account_id=account_id,
                recorded_at=now,
                window="secondary",
                used_percent=20.0,
                reset_at=secondary_reset,
                window_minutes=10080,
            )
        )

    async with SessionLocal() as session:
        session.add_all(entries)
        await session.commit()


async def _seed_upstream_usage_with_statuses(*, now) -> None:
    suffix = str(int(now.timestamp() * 1_000_000))
    active_id = f"acc-plus-active-{suffix}"
    paused_id = f"acc-plus-paused-{suffix}"
    deactivated_id = f"acc-plus-deactivated-{suffix}"

    async with SessionLocal() as session:
        session.add_all(
            [
                Account(
                    id=active_id,
                    chatgpt_account_id=f"chatgpt-plus-active-{suffix}",
                    email=f"plus-active-{suffix}@example.com",
                    plan_type="plus",
                    access_token_encrypted=b"a",
                    refresh_token_encrypted=b"b",
                    id_token_encrypted=b"c",
                    last_refresh=now,
                    status=AccountStatus.ACTIVE,
                    reset_at=None,
                ),
                Account(
                    id=paused_id,
                    chatgpt_account_id=f"chatgpt-plus-paused-{suffix}",
                    email=f"plus-paused-{suffix}@example.com",
                    plan_type="plus",
                    access_token_encrypted=b"d",
                    refresh_token_encrypted=b"e",
                    id_token_encrypted=b"f",
                    last_refresh=now,
                    status=AccountStatus.PAUSED,
                    reset_at=None,
                ),
                Account(
                    id=deactivated_id,
                    chatgpt_account_id=f"chatgpt-plus-deactivated-{suffix}",
                    email=f"plus-deactivated-{suffix}@example.com",
                    plan_type="plus",
                    access_token_encrypted=b"g",
                    refresh_token_encrypted=b"h",
                    id_token_encrypted=b"i",
                    last_refresh=now,
                    status=AccountStatus.DEACTIVATED,
                    reset_at=None,
                ),
                UsageHistory(
                    account_id=active_id,
                    recorded_at=now,
                    window="primary",
                    used_percent=20.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(hours=4)),
                    window_minutes=300,
                ),
                UsageHistory(
                    account_id=paused_id,
                    recorded_at=now,
                    window="primary",
                    used_percent=100.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(hours=4)),
                    window_minutes=300,
                ),
                UsageHistory(
                    account_id=deactivated_id,
                    recorded_at=now,
                    window="primary",
                    used_percent=60.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(hours=4)),
                    window_minutes=300,
                ),
                UsageHistory(
                    account_id=active_id,
                    recorded_at=now,
                    window="secondary",
                    used_percent=25.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(days=6)),
                    window_minutes=10080,
                ),
                UsageHistory(
                    account_id=paused_id,
                    recorded_at=now,
                    window="secondary",
                    used_percent=100.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(days=6)),
                    window_minutes=10080,
                ),
                UsageHistory(
                    account_id=deactivated_id,
                    recorded_at=now,
                    window="secondary",
                    used_percent=75.0,
                    reset_at=naive_utc_to_epoch(now + timedelta(days=6)),
                    window_minutes=10080,
                ),
            ]
        )
        await session.commit()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("headers", "expected_message"),
    [
        ({}, "Missing API key in Authorization header"),
        ({"Authorization": "Bearer invalid-key"}, "Invalid API key"),
    ],
)
@pytest.mark.parametrize("path", ["/v1/usage", "/v1/usage/me", "/v1/usage/me/"])
async def test_v1_usage_requires_valid_bearer_key_when_global_auth_disabled(
    async_client, headers, expected_message, path
):
    response = await async_client.get(path, headers=headers)

    assert response.status_code == 401
    payload = response.json()
    assert payload["error"]["code"] == "invalid_api_key"
    assert payload["error"]["message"] == expected_message


@pytest.mark.asyncio
async def test_v1_usage_returns_zero_usage_for_key_without_logs(async_client):
    _, plain_key = await _create_api_key(name="zero-usage")

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    assert response.json() == {
        "request_count": 0,
        "total_tokens": 0,
        "cached_input_tokens": 0,
        "total_cost_usd": 0.0,
        "limits": [],
        "upstream_limits": [],
        "account_pool_usage": {
            "primary": None,
            "secondary": None,
        },
    }


@pytest.mark.asyncio
async def test_v1_usage_omits_disabled_account_pool_usage_section(async_client):
    _, plain_key = await _create_api_key(
        name="no-account-pool-usage",
        usage_sections="upstream_limits",
    )

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    assert response.json() == {
        "request_count": 0,
        "total_tokens": 0,
        "cached_input_tokens": 0,
        "total_cost_usd": 0.0,
        "limits": [],
        "upstream_limits": [],
        "account_pool_usage": None,
    }


@pytest.mark.asyncio
async def test_v1_usage_scopes_usage_and_limits_to_authenticated_key(async_client):
    key_a_id, key_a = await _create_api_key(
        name="usage-key-a",
        limits=[LimitRuleInput(limit_type="total_tokens", limit_window="weekly", max_value=1_000)],
    )
    key_b_id, _ = await _create_api_key(
        name="usage-key-b",
        limits=[LimitRuleInput(limit_type="cost_usd", limit_window="monthly", max_value=5_000_000)],
    )

    now = utcnow()
    limit_a_total_reset = now + timedelta(days=6)
    limit_a_cost_reset = now + timedelta(days=20)
    limit_b_reset = now + timedelta(days=20)

    async with SessionLocal() as session:
        repo = ApiKeysRepository(session)
        await repo.replace_limits(
            key_a_id,
            [
                ApiKeyLimit(
                    api_key_id=key_a_id,
                    limit_type=LimitType.TOTAL_TOKENS,
                    limit_window=LimitWindow.WEEKLY,
                    max_value=1_000,
                    current_value=420,
                    model_filter="gpt-5.4",
                    reset_at=limit_a_total_reset,
                ),
                ApiKeyLimit(
                    api_key_id=key_a_id,
                    limit_type=LimitType.COST_USD,
                    limit_window=LimitWindow.MONTHLY,
                    max_value=10_000_000,
                    current_value=2_500_000,
                    model_filter=None,
                    reset_at=limit_a_cost_reset,
                ),
            ],
        )
        await repo.replace_limits(
            key_b_id,
            [
                ApiKeyLimit(
                    api_key_id=key_b_id,
                    limit_type=LimitType.COST_USD,
                    limit_window=LimitWindow.MONTHLY,
                    max_value=5_000_000,
                    current_value=5,
                    model_filter=None,
                    reset_at=limit_b_reset,
                )
            ],
        )

        logs = RequestLogsRepository(session)
        await logs.add_log(
            account_id=None,
            api_key_id=key_a_id,
            request_id="req_v1_usage_a1",
            model="gpt-5.4",
            input_tokens=100,
            output_tokens=25,
            cached_input_tokens=20,
            latency_ms=100,
            status="success",
            error_code=None,
            requested_at=now - timedelta(minutes=2),
        )
        await logs.add_log(
            account_id=None,
            api_key_id=key_a_id,
            request_id="req_v1_usage_a2",
            model="gpt-5.4",
            input_tokens=10,
            output_tokens=5,
            cached_input_tokens=2,
            latency_ms=80,
            status="success",
            error_code=None,
            requested_at=now - timedelta(minutes=1),
        )
        await logs.add_log(
            account_id=None,
            api_key_id=key_b_id,
            request_id="req_v1_usage_b1",
            model="gpt-5.4-mini",
            input_tokens=999,
            output_tokens=111,
            cached_input_tokens=50,
            latency_ms=90,
            status="success",
            error_code=None,
            requested_at=now - timedelta(minutes=3),
        )

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {key_a}"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["request_count"] == 2
    assert payload["total_tokens"] == 140
    assert payload["cached_input_tokens"] == 22
    assert payload["total_cost_usd"] > 0
    assert payload["limits"] == [
        {
            "limit_type": "total_tokens",
            "limit_window": "weekly",
            "max_value": 1000,
            "current_value": 420,
            "remaining_value": 580,
            "model_filter": "gpt-5.4",
            "reset_at": limit_a_total_reset.isoformat() + "Z",
            "source": "api_key_limit",
        },
        {
            "limit_type": "cost_usd",
            "limit_window": "monthly",
            "max_value": 10000000,
            "current_value": 2500000,
            "remaining_value": 7500000,
            "model_filter": None,
            "reset_at": limit_a_cost_reset.isoformat() + "Z",
            "source": "api_key_limit",
        },
    ]


@pytest.mark.asyncio
async def test_v1_usage_still_works_when_global_api_key_auth_is_disabled(async_client):
    _, plain_key = await _create_api_key(name="self-usage-auth-disabled")

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_v1_usage_returns_aggregate_credit_limits_when_upstream_usage_exists(async_client):
    _, plain_key = await _create_api_key(name="fallback-aggregate")
    now = utcnow()
    await _seed_upstream_usage(now=now)

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["upstream_limits"][0] == {
        "limit_type": "credits",
        "limit_window": "5h",
        "max_value": 450,
        "current_value": 68,
        "remaining_value": 382,
        "model_filter": None,
        "reset_at": payload["upstream_limits"][0]["reset_at"],
        "source": "aggregate",
    }
    assert payload["upstream_limits"][1] == {
        "limit_type": "credits",
        "limit_window": "7d",
        "max_value": 15120,
        "current_value": 3780,
        "remaining_value": 11340,
        "model_filter": None,
        "reset_at": payload["upstream_limits"][1]["reset_at"],
        "source": "aggregate",
    }
    assert payload["upstream_limits"][0]["reset_at"].endswith("Z")
    assert payload["upstream_limits"][1]["reset_at"].endswith("Z")
    assert payload["limits"] == payload["upstream_limits"]


@pytest.mark.asyncio
async def test_v1_usage_aggregate_ignores_elapsed_samples_of_silent_accounts(async_client):
    _, plain_key = await _create_api_key(name="aggregate-elapsed")
    now = utcnow()
    suffix = str(int(now.timestamp() * 1_000_000))
    live_id = f"acc-plus-live-{suffix}"
    silent_id = f"acc-plus-silent-{suffix}"
    live_primary_reset = naive_utc_to_epoch(now + timedelta(hours=4))
    live_secondary_reset = naive_utc_to_epoch(now + timedelta(days=6))
    live_monthly_reset = naive_utc_to_epoch(now + timedelta(days=20))

    def _account(account_id: str, plan_type: str = "plus") -> Account:
        return Account(
            id=account_id,
            chatgpt_account_id=f"chatgpt-{account_id}",
            email=f"{account_id}@example.com",
            plan_type=plan_type,
            access_token_encrypted=b"a",
            refresh_token_encrypted=b"b",
            id_token_encrypted=b"c",
            last_refresh=now,
            status=AccountStatus.ACTIVE,
            reset_at=None,
        )

    def _sample(account_id: str, window: str, used: float, reset_at: int, minutes: int) -> UsageHistory:
        return UsageHistory(
            account_id=account_id,
            recorded_at=now,
            window=window,
            used_percent=used,
            reset_at=reset_at,
            window_minutes=minutes,
        )

    # The silent account stopped reporting both windows weeks ago, so its last
    # samples are never rewritten: their resets are long past.
    async with SessionLocal() as session:
        session.add_all(
            [
                _account(live_id),
                _account(silent_id),
                _sample(live_id, "primary", 20.0, live_primary_reset, 300),
                _sample(live_id, "secondary", 20.0, live_secondary_reset, 10080),
                _sample(silent_id, "primary", 99.0, naive_utc_to_epoch(now - timedelta(days=19)), 300),
                _sample(silent_id, "secondary", 90.0, naive_utc_to_epoch(now - timedelta(days=16)), 10080),
                # Only free plans carry a monthly capacity.
                _account(f"{live_id}-free", "free"),
                _account(f"{silent_id}-free", "free"),
                _sample(f"{live_id}-free", "monthly", 10.0, live_monthly_reset, 43200),
                _sample(f"{silent_id}-free", "monthly", 90.0, naive_utc_to_epoch(now - timedelta(days=40)), 43200),
            ]
        )
        await session.commit()

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    windows = {limit["limit_window"]: limit for limit in response.json()["upstream_limits"]}

    def _iso(epoch: int) -> str:
        return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat().replace("+00:00", "Z")

    assert (windows["5h"]["reset_at"], windows["5h"]["current_value"]) == (_iso(live_primary_reset), 45)
    assert (windows["7d"]["reset_at"], windows["7d"]["current_value"]) == (_iso(live_secondary_reset), 1512)
    assert (windows["monthly"]["reset_at"], windows["monthly"]["current_value"]) == (_iso(live_monthly_reset), 113)


@pytest.mark.asyncio
async def test_v1_usage_hides_upstream_limits_for_api_key_clients_when_setting_enabled(async_client):
    _, plain_key = await _create_api_key(name="hidden-upstream-aggregate")
    now = utcnow()
    await _seed_upstream_usage(now=now)

    settings = await async_client.put(
        "/api/settings",
        json={"hideUpstreamQuotaFromApiKeys": True},
    )
    assert settings.status_code == 200

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["limits"] == []
    assert payload["upstream_limits"] == []
    assert payload["account_pool_usage"] is None


@pytest.mark.asyncio
async def test_v1_usage_returns_api_key_and_upstream_credit_limits_separately(async_client):
    key_id, plain_key = await _create_api_key(
        name="credit-override",
        limits=[
            LimitRuleInput(limit_type="credits", limit_window="5h", max_value=60),
            LimitRuleInput(limit_type="credits", limit_window="7d", max_value=1000),
        ],
    )
    now = utcnow()
    await _seed_upstream_usage(now=now)

    async with SessionLocal() as session:
        repo = ApiKeysRepository(session)
        await repo.replace_limits(
            key_id,
            [
                ApiKeyLimit(
                    api_key_id=key_id,
                    limit_type=LimitType.CREDITS,
                    limit_window=LimitWindow.FIVE_HOURS,
                    max_value=60 * CREDIT_SCALE,
                    current_value=999 * CREDIT_SCALE,
                    model_filter=None,
                    reset_at=now + timedelta(hours=5),
                ),
                ApiKeyLimit(
                    api_key_id=key_id,
                    limit_type=LimitType.CREDITS,
                    limit_window=LimitWindow.SEVEN_DAYS,
                    max_value=1000 * CREDIT_SCALE,
                    current_value=10 * CREDIT_SCALE,
                    model_filter=None,
                    reset_at=now + timedelta(days=7),
                ),
            ],
        )

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["limits"] == [
        {
            "limit_type": "credits",
            "limit_window": "5h",
            "max_value": 60,
            "current_value": 999,
            "remaining_value": 0,
            "model_filter": None,
            "reset_at": payload["limits"][0]["reset_at"],
            "source": "api_key_limit",
        },
        {
            "limit_type": "credits",
            "limit_window": "7d",
            "max_value": 1000,
            "current_value": 10,
            "remaining_value": 990,
            "model_filter": None,
            "reset_at": payload["limits"][1]["reset_at"],
            "source": "api_key_limit",
        },
    ]
    assert [limit["source"] for limit in payload["upstream_limits"]] == ["aggregate", "aggregate"]
    assert [limit["limit_window"] for limit in payload["upstream_limits"]] == ["5h", "7d"]


@pytest.mark.asyncio
async def test_v1_usage_prefers_raw_limits_when_aggregate_credit_pair_is_partial(async_client):
    key_id, plain_key = await _create_api_key(
        name="fallback-partial-raw",
        limits=[
            LimitRuleInput(limit_type="total_tokens", limit_window="daily", max_value=300),
            LimitRuleInput(limit_type="total_tokens", limit_window="weekly", max_value=1000),
        ],
    )
    now = utcnow()
    await _seed_upstream_usage_partial(now=now, windows=("primary",))

    daily_reset = now + timedelta(hours=2)
    weekly_reset = now + timedelta(days=4)

    async with SessionLocal() as session:
        repo = ApiKeysRepository(session)
        await repo.replace_limits(
            key_id,
            [
                ApiKeyLimit(
                    api_key_id=key_id,
                    limit_type=LimitType.TOTAL_TOKENS,
                    limit_window=LimitWindow.DAILY,
                    max_value=300,
                    current_value=50,
                    model_filter=None,
                    reset_at=daily_reset,
                ),
                ApiKeyLimit(
                    api_key_id=key_id,
                    limit_type=LimitType.TOTAL_TOKENS,
                    limit_window=LimitWindow.WEEKLY,
                    max_value=1000,
                    current_value=200,
                    model_filter=None,
                    reset_at=weekly_reset,
                ),
            ],
        )

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["limits"] == [
        {
            "limit_type": "total_tokens",
            "limit_window": "daily",
            "max_value": 300,
            "current_value": 50,
            "remaining_value": 250,
            "model_filter": None,
            "reset_at": daily_reset.isoformat() + "Z",
            "source": "api_key_limit",
        },
        {
            "limit_type": "total_tokens",
            "limit_window": "weekly",
            "max_value": 1000,
            "current_value": 200,
            "remaining_value": 800,
            "model_filter": None,
            "reset_at": weekly_reset.isoformat() + "Z",
            "source": "api_key_limit",
        },
    ]
    assert [limit["limit_window"] for limit in payload["upstream_limits"]] == ["5h"]


@pytest.mark.asyncio
async def test_v1_usage_falls_back_to_raw_credit_limits_when_aggregate_reset_is_missing(async_client):
    key_id, plain_key = await _create_api_key(
        name="fallback-missing-reset",
        limits=[
            LimitRuleInput(limit_type="credits", limit_window="5h", max_value=60),
            LimitRuleInput(limit_type="credits", limit_window="7d", max_value=1000),
        ],
    )
    now = utcnow()
    await _seed_upstream_usage_partial(now=now, windows=("primary", "secondary"), primary_reset_at=None)

    primary_reset = now + timedelta(hours=5)
    secondary_reset = now + timedelta(days=7)

    async with SessionLocal() as session:
        repo = ApiKeysRepository(session)
        await repo.replace_limits(
            key_id,
            [
                ApiKeyLimit(
                    api_key_id=key_id,
                    limit_type=LimitType.CREDITS,
                    limit_window=LimitWindow.FIVE_HOURS,
                    max_value=60 * CREDIT_SCALE,
                    current_value=12 * CREDIT_SCALE,
                    model_filter=None,
                    reset_at=primary_reset,
                ),
                ApiKeyLimit(
                    api_key_id=key_id,
                    limit_type=LimitType.CREDITS,
                    limit_window=LimitWindow.SEVEN_DAYS,
                    max_value=1000 * CREDIT_SCALE,
                    current_value=250 * CREDIT_SCALE,
                    model_filter=None,
                    reset_at=secondary_reset,
                ),
            ],
        )
        await session.commit()

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["limits"] == [
        {
            "limit_type": "credits",
            "limit_window": "5h",
            "max_value": 60,
            "current_value": 12,
            "remaining_value": 48,
            "model_filter": None,
            "reset_at": primary_reset.isoformat() + "Z",
            "source": "api_key_limit",
        },
        {
            "limit_type": "credits",
            "limit_window": "7d",
            "max_value": 1000,
            "current_value": 250,
            "remaining_value": 750,
            "model_filter": None,
            "reset_at": secondary_reset.isoformat() + "Z",
            "source": "api_key_limit",
        },
    ]
    assert [limit["limit_window"] for limit in payload["upstream_limits"]] == ["7d"]


@pytest.mark.asyncio
async def test_v1_usage_ignores_paused_and_deactivated_accounts_in_aggregate_credit_windows(async_client):
    _, plain_key = await _create_api_key(name="aggregate-active-only")
    now = utcnow()
    await _seed_upstream_usage_with_statuses(now=now)

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["upstream_limits"] == [
        {
            "limit_type": "credits",
            "limit_window": "5h",
            "max_value": 225,
            "current_value": 45,
            "remaining_value": 180,
            "model_filter": None,
            "reset_at": payload["upstream_limits"][0]["reset_at"],
            "source": "aggregate",
        },
        {
            "limit_type": "credits",
            "limit_window": "7d",
            "max_value": 7560,
            "current_value": 1890,
            "remaining_value": 5670,
            "model_filter": None,
            "reset_at": payload["upstream_limits"][1]["reset_at"],
            "source": "aggregate",
        },
    ]
    assert payload["limits"] == payload["upstream_limits"]


@pytest.mark.asyncio
@pytest.mark.parametrize("weekly_slot", ["primary", "secondary"])
@pytest.mark.parametrize(
    ("monthly_lead_seconds", "expected_windows"),
    [
        (6, {"monthly"}),
        (0, {"7d", "monthly"}),
        (-6, {"7d"}),
    ],
)
async def test_upstream_limits_follow_current_free_windows(
    async_client, weekly_slot, monthly_lead_seconds, expected_windows
):
    _, plain_key = await _create_api_key(name="free-changing-usage")
    now = utcnow() - timedelta(minutes=1)
    account = Account(
        id="free-changing-windows",
        email="changing@example.com",
        plan_type="free",
        access_token_encrypted=b"a",
        refresh_token_encrypted=b"b",
        id_token_encrypted=b"c",
        last_refresh=now,
    )
    async with SessionLocal() as session:
        session.add(account)
        for window, minutes, offset in [(weekly_slot, 10080, 0), ("monthly", 43200, monthly_lead_seconds)]:
            session.add(
                UsageHistory(
                    account_id=account.id,
                    window=window,
                    window_minutes=minutes,
                    recorded_at=now + timedelta(seconds=offset),
                    used_percent=35,
                    reset_at=naive_utc_to_epoch(now + timedelta(days=3)),
                )
            )
        await session.commit()

    response = await async_client.get("/v1/usage", headers={"Authorization": f"Bearer {plain_key}"})
    assert response.status_code == 200
    assert {limit["limit_window"] for limit in response.json()["upstream_limits"]} == expected_windows
    desktop = await async_client.get("/v1/usage/me", headers={"Authorization": f"Bearer {plain_key}"})
    assert desktop.json()["quota"]["remaining_percent"] == 65
    assert desktop.json()["quota"]["limit_window"] == ("7d" if "7d" in expected_windows else "monthly")


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/v1/usage/me", "/v1/usage/me/"])
@pytest.mark.parametrize("used", [4_000_001, 19_999_999, 20_000_000])
async def test_native_monthly_spend_uses_only_authenticated_key(async_client, path, used):
    key_id, key = await _create_api_key(name="desktop")
    _, other = await _create_api_key(
        name="different-key",
        limits=[LimitRuleInput(limit_type="cost_usd", limit_window="monthly", max_value=99_000_000)],
    )
    end = utcnow().replace(microsecond=0) + timedelta(days=17)
    async with SessionLocal() as session:
        session.add(
            ApiKeyLimit(
                api_key_id=key_id,
                limit_type=LimitType.COST_USD,
                limit_window=LimitWindow.MONTHLY,
                max_value=20_000_000,
                current_value=used,
                reset_at=end,
            )
        )
        await session.commit()
    result = await async_client.get(path, headers={"Authorization": f"Bearer {key}"})
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert result.json() == {
        "reached": used >= 20_000_000,
        "usage_periods": [
            {
                "period": "month",
                "period_start": naive_utc_to_epoch(end - timedelta(days=30)),
                "period_end": naive_utc_to_epoch(end),
                "current_usage_amount": {"amount": f"{used // 1_000_000}.{used % 1_000_000:06d}", "unit": "usd"},
                "effective_usage_limit": {"amount": "20.000000", "unit": "usd"},
            }
        ],
    }
    second = await async_client.get(path, headers={"Authorization": f"Bearer {other}"})
    budget = second.json()["usage_periods"][0]
    assert budget["effective_usage_limit"]["amount"] == "99.000000"
    assert budget["current_usage_amount"]["amount"] == "0.000000"


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/v1/usage/me", "/v1/usage/me/"])
async def test_native_model_only_key_does_not_inherit_the_pool(async_client, path):
    await _seed_upstream_usage(now=utcnow())
    _, key = await _create_api_key(
        name="unavailable",
        limits=[LimitRuleInput("cost_usd", "monthly", 2_000_000, model_filter="gpt-5.4")],
    )
    result = await async_client.get(path, headers={"Authorization": f"Bearer {key}"})
    assert result.status_code == 404
    assert result.json()["error"]["code"] == "usage_unavailable"
    assert result.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("used", "window", "remaining", "reached"),
    [
        (None, "7d", 60, False),
        (0, "5h", 100, False),
        (400, "5h", 60, False),
        (595, "5h", 40.5, False),
        (1100, "5h", 0, True),
    ],
)
async def test_native_key_prefers_five_hours_before_week_and_month(async_client, used, window, remaining, reached):
    await _seed_upstream_usage(now=utcnow())
    key_id, key = await _create_api_key(name="mixed")
    now = utcnow().replace(microsecond=0)
    async with SessionLocal() as session:
        for kind, period, cap, spent, hours in (
            (LimitType.CREDITS, LimitWindow.FIVE_HOURS, 100 * CREDIT_SCALE, (used or 0) * CREDIT_SCALE // 10, 4),
            (LimitType.TOTAL_TOKENS, LimitWindow.SEVEN_DAYS, 2500, 1000, 150),
            (LimitType.COST_USD, LimitWindow.MONTHLY, 20_000_000, 19_000_000, 500),
        ):
            if period == LimitWindow.FIVE_HOURS and used is None:
                continue
            session.add(
                ApiKeyLimit(
                    api_key_id=key_id,
                    limit_type=kind,
                    limit_window=period,
                    max_value=cap,
                    current_value=spent,
                    reset_at=now + timedelta(hours=hours),
                )
            )
        await session.commit()
    headers = {"Authorization": f"Bearer {key}"}
    base = await async_client.get("/v1/usage/me", headers=headers)
    assert base.status_code == 200
    assert "usage_periods" not in base.json()
    assert "display_scale" not in base.json()["quota"]
    assert base.json()["quota"]["remaining_percent"] == remaining
    result = await async_client.get("/v1/usage/me?display=percent", headers=headers)
    assert result.headers["cache-control"] == "no-store"
    data = result.json()
    end = naive_utc_to_epoch(now + timedelta(hours=4 if window == "5h" else 150))
    assert data["reached"] is reached
    assert data["quota"] == {
        "source": "api_key",
        "limit_window": window,
        "limit_type": "credits" if window == "5h" else "total_tokens",
        "remaining_percent": remaining,
        "reset_at": end,
        "display_scale": "percent",
    }
    period = data["usage_periods"][0]
    assert period["period_end"] == end
    assert period["period_start"] == end - (18000 if window == "5h" else 604800)
    assert float(period["current_usage_amount"]["amount"]) == 100 - remaining
    assert period["effective_usage_limit"] == {"unit": "usd", "amount": "100.00"}


async def _desktop_pool_key(assigned: list[str] | None, *, sections: str = "account_pool_usage") -> tuple[str, int]:
    now = utcnow().replace(microsecond=0)
    end = naive_utc_to_epoch(now + timedelta(days=4))
    async with SessionLocal() as session:
        for name, plan, status, used, reset in (
            ("plus", "plus", AccountStatus.ACTIVE, 59, end),
            ("pro", "pro", AccountStatus.ACTIVE, 13, end + 100),
            ("hidden", "pro", AccountStatus.ACTIVE, 100, end - 200),
            ("paused", "pro", AccountStatus.PAUSED, 100, end - 300),
            ("stale", "pro", AccountStatus.ACTIVE, 100, end - 500000),
        ):
            session.add(
                Account(
                    id=name,
                    chatgpt_account_id=name,
                    email=f"{name}@example.com",
                    plan_type=plan,
                    access_token_encrypted=b"a",
                    refresh_token_encrypted=b"b",
                    id_token_encrypted=b"c",
                    last_refresh=now,
                    status=status,
                )
            )
            session.add(
                UsageHistory(
                    account_id=name,
                    recorded_at=now,
                    window="secondary",
                    used_percent=used,
                    reset_at=reset,
                    window_minutes=10080,
                )
            )
        await session.commit()
        service = ApiKeysService(ApiKeysRepository(session))
        created = await service.create_key(
            ApiKeyCreateData(name="scoped", allowed_models=None, assigned_account_ids=assigned, usage_sections=sections)
        )
    return created.key, end


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("assigned", "source", "left"),
    [
        (["plus"], "account", 41),
        (["plus", "pro", "paused", "stale"], "pool", 81),
        (None, "pool", 100 - (59 * 3 + 13 * 20 + 100 * 20) / 43),
    ],
)
async def test_native_scoped_pool_weights_live_capacity_only(async_client, assigned, source, left):
    key, end = await _desktop_pool_key(assigned)
    headers = {"Authorization": f"Bearer {key}"}
    response = await async_client.get("/v1/usage", headers=headers)
    assert response.headers["x-codex-lb-desktop-usage"] == "scoped-v1"
    result = await async_client.get("/v1/usage/me/?display=percent", headers=headers)
    assert result.status_code == 200
    data = result.json()
    assert data["quota"]["source"] == source
    assert data["quota"]["remaining_percent"] == pytest.approx(left)
    assert data["quota"]["limit_window"] == "7d"
    assert data["quota"]["reset_at"] == (end if assigned else end - 200)
    assert float(data["usage_periods"][0]["current_usage_amount"]["amount"]) == pytest.approx(100 - left)
    assert "@example.com" not in result.text


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["visibility", "global", "elapsed", "empty"])
async def test_native_fallback_never_broadens_scope(async_client, reason):
    key, _ = await _desktop_pool_key(
        ["stale"] if reason == "elapsed" else ["plus"],
        sections="upstream_limits" if reason == "visibility" else "account_pool_usage",
    )
    if reason == "global":
        changed = await async_client.put("/api/settings", json={"hideUpstreamQuotaFromApiKeys": True})
        assert changed.status_code == 200
    if reason == "empty":
        async with SessionLocal() as session:
            account = await session.get(Account, "plus")
            account.delete_requested_at = utcnow()
            await session.commit()
    result = await async_client.get("/v1/usage/me?display=percent", headers={"Authorization": f"Bearer {key}"})
    assert result.status_code == 404
    assert result.json()["error"]["code"] == "usage_unavailable"


@pytest.mark.asyncio
async def test_native_pool_caps_each_contribution_and_keeps_fractional_precision(async_client):
    key, end = await _desktop_pool_key(["plus", "pro"])
    async with SessionLocal() as session:
        for name, used in (("plus", 130.0), ("pro", 42.5)):
            session.add(
                UsageHistory(
                    account_id=name,
                    recorded_at=utcnow() + timedelta(seconds=2),
                    window="secondary",
                    used_percent=used,
                    reset_at=end,
                    window_minutes=10080,
                )
            )
        await session.commit()
    result = await async_client.get("/v1/usage/me?display=percent", headers={"Authorization": f"Bearer {key}"})
    # 3:20 capacity ratio. The first account contributes 0% remaining, the second contributes 57.5%.
    assert result.json()["quota"]["remaining_percent"] == 50


@pytest.mark.asyncio
@pytest.mark.parametrize("scope", ["account_assignment_scope_enabled", "source_assignment_scope_enabled"])
async def test_native_empty_scope_never_uses_global_accounts(async_client, scope):
    await _seed_upstream_usage(now=utcnow())
    key_id, key = await _create_api_key(name="no-assignments")
    async with SessionLocal() as session:
        row = await ApiKeysRepository(session).get_by_id(key_id)
        setattr(row, scope, True)
        await session.commit()
    response = await async_client.get("/v1/usage/me?display=percent", headers={"Authorization": f"Bearer {key}"})
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_native_account_selects_active_5h_over_weekly(async_client):
    key, _ = await _desktop_pool_key(["plus"])
    end = naive_utc_to_epoch(utcnow() + timedelta(hours=2))
    async with SessionLocal() as session:
        session.add(
            UsageHistory(
                account_id="plus",
                recorded_at=utcnow(),
                window="primary",
                used_percent=19.25,
                reset_at=end,
                window_minutes=300,
            )
        )
        await session.commit()
    result = await async_client.get("/v1/usage/me?display=percent", headers={"Authorization": f"Bearer {key}"})
    data = result.json()
    assert data["quota"]["remaining_percent"] == 80.75
    assert data["quota"]["limit_window"] == "5h"
    assert data["usage_periods"][0]["period_end"] == end


@pytest.mark.asyncio
@pytest.mark.parametrize("preferred", ["weekly", "monthly", "daily"])
async def test_native_same_window_uses_lowest_remaining_fraction(async_client, preferred):
    key_id, key = await _create_api_key(name="window-priority")
    now = utcnow().replace(microsecond=0)
    async with SessionLocal() as session:
        for period, hours, spent in [("weekly", 150, 10), ("monthly", 600, 75), ("daily", 19, 99)]:
            if preferred == "daily" and period != "daily" or preferred == "monthly" and period == "weekly":
                continue
            session.add(
                ApiKeyLimit(
                    api_key_id=key_id,
                    limit_type=LimitType.TOTAL_TOKENS,
                    limit_window=LimitWindow(period),
                    max_value=100,
                    current_value=spent,
                    reset_at=now + timedelta(hours=hours),
                )
            )
        session.add(
            ApiKeyLimit(
                api_key_id=key_id,
                limit_type=LimitType.INPUT_TOKENS,
                limit_window=LimitWindow(preferred),
                max_value=200,
                current_value=100,
                reset_at=now + timedelta(hours=12),
            )
        )
        await session.commit()
    response = await async_client.get("/v1/usage/me", headers={"Authorization": f"Bearer {key}"})
    quota = response.json()["quota"]
    assert quota["limit_window"] == preferred
    assert quota["remaining_percent"] == {"weekly": 50, "monthly": 25, "daily": 1}[preferred]
