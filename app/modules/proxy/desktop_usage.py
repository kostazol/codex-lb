from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite
from typing import Literal

from app.core import usage as usage_core
from app.core.balancer import reauth_reason_blocks_routing
from app.core.usage.types import UsageWindowRow
from app.core.utils.time import naive_utc_to_epoch
from app.db.models import Account, AccountStatus, LimitWindow, UsageHistory
from app.modules.api_keys.limit_windows import limit_window_delta
from app.modules.api_keys.repository import ApiKeysRepository
from app.modules.api_keys.service import ApiKeyData, ApiKeySelfLimitData
from app.modules.proxy.schemas import DesktopQuotaDetails, DesktopUsageResponse, MonthlySpendPeriod, UsdAmount
from app.modules.usage.mappers import usage_history_to_window_row
from app.modules.usage.repository import UsageRepository


def account_window_rows(
    accounts: list[Account],
    primary_latest: Mapping[str, UsageHistory],
    secondary_latest: Mapping[str, UsageHistory],
    monthly_latest: Mapping[str, UsageHistory],
) -> tuple[list[UsageWindowRow], list[UsageWindowRow], list[UsageWindowRow]]:
    primary_rows = []
    secondary_rows = []
    monthly_rows = []
    for account in accounts:
        primary = primary_latest.get(account.id)
        secondary = secondary_latest.get(account.id)
        monthly = monthly_latest.get(account.id)
        if monthly is not None and usage_core.monthly_usage_is_current(account.plan_type, primary, secondary, monthly):
            monthly_rows.append(usage_history_to_window_row(monthly))
            primary = usage_core.current_usage_with_long_window(primary, monthly)
            secondary = usage_core.current_usage_with_long_window(secondary, monthly)
        if primary is not None:
            primary_rows.append(usage_history_to_window_row(primary))
        if secondary is not None:
            secondary_rows.append(usage_history_to_window_row(secondary))

    primary_rows, secondary_rows = usage_core.normalize_weekly_only_rows(primary_rows, secondary_rows)
    return primary_rows, secondary_rows, monthly_rows


_WINDOW_PRIORITY = {"5h": 0, "7d": 1, "weekly": 1, "monthly": 2, "daily": 3}


@dataclass(frozen=True, slots=True)
class DesktopQuota:
    source: Literal["api_key", "account", "pool"]
    window: str
    metric: str
    used: Decimal
    maximum: Decimal
    reset_at: int
    duration: int

    @property
    def used_percent(self) -> Decimal:
        return min(Decimal(100), max(Decimal(0), self.used * 100 / self.maximum))

    def display_order(self) -> tuple[int, Decimal, int, str, str]:
        return _WINDOW_PRIORITY[self.window], -self.used_percent, self.reset_at, self.metric, self.window

    @property
    def monthly_usd(self) -> bool:
        return self.source == "api_key" and self.window == "monthly" and self.metric == "cost_usd"


def key_quotas(limits: list[ApiKeySelfLimitData]) -> list[DesktopQuota]:
    return [
        DesktopQuota(
            source="api_key",
            window=rule.limit_window,
            metric=rule.limit_type,
            used=Decimal(rule.current_credits) if rule.current_credits is not None else Decimal(rule.current_value),
            maximum=Decimal(rule.max_value),
            reset_at=naive_utc_to_epoch(rule.reset_at),
            duration=int(limit_window_delta(LimitWindow(rule.limit_window)).total_seconds()),
        )
        for rule in limits
        if rule.source == "api_key_limit" and rule.model_filter is None and rule.max_value > 0
    ]


async def pool_quotas(
    key: ApiKeyData, repo: ApiKeysRepository, history: UsageRepository, *, now: int
) -> list[DesktopQuota]:
    # Source-scoped keys route to external sources, not the subscription pool.
    if key.source_assignment_scope_enabled:
        return []
    candidates = (
        await repo.list_accounts_by_ids(key.assigned_account_ids)
        if key.account_assignment_scope_enabled or key.assigned_account_ids
        else await repo.list_all_accounts()
    )
    accounts = [
        account
        for account in candidates
        if account.status not in (AccountStatus.PAUSED, AccountStatus.DEACTIVATED)
        and not reauth_reason_blocks_routing(account.deactivation_reason)
    ]
    if not accounts:
        return []
    account_map = {a.id: a for a in accounts}
    ids = list(account_map)
    primary, secondary, monthly = account_window_rows(
        accounts,
        await history.latest_by_account("primary", account_ids=ids),
        await history.latest_by_account("secondary", account_ids=ids),
        await history.latest_by_account("monthly", account_ids=ids),
    )
    result: list[DesktopQuota] = []
    for slot, window, rows in (
        ("primary", "5h", primary),
        ("secondary", "7d", secondary),
        ("monthly", "monthly", monthly),
    ):
        # Never seed missing or elapsed measurements with a free allowance.
        live: list[UsageWindowRow] = []
        next_reset: int | None = None
        spent = capacity = Decimal(0)
        for row in rows:
            if (
                row.reset_at is None
                or row.reset_at <= now
                or row.used_percent is None
                or not isfinite(row.used_percent)
            ):
                continue
            weight = usage_core.capacity_for_plan(account_map[row.account_id].plan_type, slot)
            if weight is None and len(accounts) == 1:
                # A single measured percentage does not need a plan-to-credit conversion.
                weight = 1
            if not weight or weight <= 0:
                continue
            # Overuse on one account cannot consume another account's remaining allowance.
            fraction = Decimal(str(max(0.0, min(100.0, row.used_percent)))) / 100
            capacity += Decimal(str(weight))
            spent += Decimal(str(weight)) * fraction
            next_reset = row.reset_at if next_reset is None else min(next_reset, row.reset_at)
            live.append(row)
        minutes = usage_core.resolve_window_minutes(slot, live)
        if next_reset is None or not minutes:
            continue
        result.append(
            DesktopQuota(
                source="account" if len(accounts) == 1 else "pool",
                window=window,
                metric="credits",
                used=spent,
                maximum=capacity,
                reset_at=next_reset,
                duration=minutes * 60,
            )
        )
    return result


def desktop_usage_response(quota: DesktopQuota, *, percent: bool) -> DesktopUsageResponse:
    reached = quota.used >= quota.maximum
    details = None
    if quota.monthly_usd:
        current = UsdAmount.from_micros(int(quota.used))
        maximum = UsdAmount.from_micros(int(quota.maximum))
    else:
        details = DesktopQuotaDetails(
            source=quota.source,
            limit_type=quota.metric,
            limit_window=quota.window,
            remaining_percent=float(100 - quota.used_percent),
            reset_at=quota.reset_at,
            display_scale="percent" if percent else None,
        )
        if not percent:
            return DesktopUsageResponse(reached=reached, quota=details)
        # Only the opt-in Desktop adapter uses this display scale. Accounting never consumes it.
        current = UsdAmount(amount=f"{quota.used_percent:.9f}")
        maximum = UsdAmount(amount="100.00")

    return DesktopUsageResponse(
        reached=reached,
        quota=details,
        usage_periods=(
            MonthlySpendPeriod(
                period_start=quota.reset_at - quota.duration,
                period_end=quota.reset_at,
                current_usage_amount=current,
                effective_usage_limit=maximum,
            ),
        ),
    )
