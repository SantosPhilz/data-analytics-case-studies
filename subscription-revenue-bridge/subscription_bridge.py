"""As-of monthly recurring revenue bridge (synthetic sample; no customer records)."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass, fields
from datetime import date, timedelta
from pathlib import Path
import random
import sqlite3

BASE = Path(__file__).resolve().parent
MOVEMENTS = ("new", "reactivation", "expansion", "contraction", "churn", "unchanged")
SCHEMA = """
CREATE TABLE subscription_event (
 event_id TEXT PRIMARY KEY NOT NULL,
 account_id TEXT NOT NULL,
 subscription_id TEXT NOT NULL,
 effective_date TEXT NOT NULL,
 known_on TEXT NOT NULL,
 revision INTEGER NOT NULL CHECK (revision > 0),
 mrr_cents INTEGER NOT NULL CHECK (mrr_cents >= 0),
 UNIQUE(subscription_id, effective_date, revision)
);
CREATE INDEX ix_state ON subscription_event(subscription_id, effective_date, revision);
CREATE INDEX ix_known ON subscription_event(known_on);
"""
QUERY = (BASE / "bridge.sql").read_text(encoding="utf-8")


@dataclass(frozen=True)
class Event:
    event_id: str
    account_id: str
    subscription_id: str
    effective_date: str
    known_on: str
    revision: int
    amount_cents: int
    cadence_months: int

    @property
    def mrr_cents(self) -> int:
        return self.amount_cents // self.cadence_months

    def validate(self) -> None:
        if not all(isinstance(x, str) and x.strip() and x == x.strip()
                   for x in (self.event_id, self.account_id, self.subscription_id)):
            raise ValueError("Nonempty, trimmed identifiers required")
        for value in (self.effective_date, self.known_on):
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError("Dates must be YYYY-MM-DD")
        # A known_on preceding effective_date is permitted (scheduled changes).
        for value in (self.revision, self.amount_cents, self.cadence_months):
            if type(value) is not int:
                raise ValueError("Integer quantities required")
        if self.revision < 1 or self.amount_cents < 0:
            raise ValueError("Invalid revision or negative recurring amount")
        if self.cadence_months not in (1, 12) or self.amount_cents % self.cadence_months:
            raise ValueError("Monthly amount must normalize to integer cents")


def ingest(events: list[Event]) -> tuple[sqlite3.Connection, dict]:
    """Accept an exact retry once. Reject conflicts, rather than choosing an arbitrary winner."""
    by_id, by_revision, owners = {}, {}, {}
    duplicates = 0
    for event in events:
        event.validate()
        if event.event_id in by_id:
            if event != by_id[event.event_id]:
                raise ValueError(f"Conflicting event_id: {event.event_id}")
            duplicates += 1
            continue
        key = (event.subscription_id, event.effective_date, event.revision)
        if key in by_revision:
            raise ValueError(f"Conflicting business revision: {key}")
        if event.subscription_id in owners and owners[event.subscription_id] != event.account_id:
            raise ValueError(f"Subscription owner changed: {event.subscription_id}")
        by_id[event.event_id] = event
        by_revision[key] = event.event_id
        owners[event.subscription_id] = event.account_id
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO subscription_event VALUES (?,?,?,?,?,?,?)", (
        (e.event_id, e.account_id, e.subscription_id, e.effective_date, e.known_on,
         e.revision, e.mrr_cents) for e in by_id.values()
    ))
    stats = {"raw_rows": len(events), "canonical_event_ids": len(by_id),
             "exact_retries": duplicates, "accounts": len(set(owners.values())),
             "subscriptions": len(owners)}
    return db, stats


def next_month(start: str) -> str:
    d = date.fromisoformat(start)
    if d.day != 1 or d.isoformat() != start:
        raise ValueError("Month must be YYYY-MM-01")
    return (date(d.year + (d.month == 12), 1 if d.month == 12 else d.month + 1, 1)
            .isoformat())


def balances(db: sqlite3.Connection, start: str, known_through: str) -> list[dict]:
    end = next_month(start)
    cutoff = date.fromisoformat(known_through)
    if cutoff.isoformat() != known_through or cutoff < date.fromisoformat(end) - timedelta(days=1):
        raise ValueError("Use a complete reporting month, with a cutoff at or after month end")
    return [dict(row) for row in db.execute(
        QUERY, {"start": start, "end": end, "known_through": known_through}
    )]


def summarize(rows: list[dict]) -> dict:
    opening = sum(r["opening_cents"] for r in rows)
    closing = sum(r["closing_cents"] for r in rows)
    amounts = {m: sum(r["movement_cents"] for r in rows if r["movement"] == m) for m in MOVEMENTS}
    counts = {m + "_accounts": sum(r["movement"] == m for r in rows) for m in MOVEMENTS}
    retained = sum(r["closing_cents"] for r in rows if r["opening_cents"] > 0)
    gross_retained = sum(min(r["opening_cents"], r["closing_cents"]) for r in rows
                         if r["opening_cents"] > 0)
    assert opening + sum(amounts.values()) == closing
    assert retained == opening + amounts["expansion"] + amounts["contraction"] + amounts["churn"]
    return {
        "opening_cents": opening, **{m + "_cents": v for m, v in amounts.items()},
        "closing_cents": closing, **counts,
        "opening_accounts": sum(r["opening_cents"] > 0 for r in rows),
        "closing_accounts": sum(r["closing_cents"] > 0 for r in rows),
        "nrr_pct": round(100 * retained / opening, 4) if opening else None,
        "grr_pct": round(100 * gross_retained / opening, 4) if opening else None,
    }


def independent_snapshot(events: list[Event], start: str, cutoff: str) -> list[dict]:
    """Independent Python calculation, used as an audit of SQL window logic.

    Filter by known date, select the largest revision at each effective date, and
    replay each subscription chronologically. Then aggregate account balances.
    Assumes validated input (ingest is the conflict gate).
    """
    end = next_month(start)
    effective = {}
    for e in events:
        if e.known_on <= cutoff and e.effective_date < end:
            key = e.subscription_id, e.effective_date
            if key not in effective or e.revision > effective[key].revision:
                effective[key] = e
    states, before, previous, owners = {}, {}, set(), {}
    sorted_events = sorted(effective.values(), key=lambda e: (e.effective_date, e.subscription_id))
    for e in sorted_events:
        owners[e.subscription_id] = e.account_id
        states[e.subscription_id] = e.mrr_cents
        if e.effective_date < start:
            before[e.subscription_id] = e.mrr_cents
            if e.mrr_cents > 0:
                previous.add(e.account_id)
    accounts = sorted(set(owners.values()))
    out = []
    for account in accounts:
        old = sum(v for s, v in before.items() if owners[s] == account)
        new = sum(v for s, v in states.items() if owners[s] == account)
        if not old and not new:
            continue
        prior = account in previous
        if old == 0:
            kind = "reactivation" if prior else "new"
        elif new == 0:
            kind = "churn"
        elif new > old:
            kind = "expansion"
        elif new < old:
            kind = "contraction"
        else:
            kind = "unchanged"
        out.append(dict(account_id=account, opening_cents=old, closing_cents=new,
                        had_prior_activity=int(prior), movement=kind, movement_cents=new-old))
    return out


def synthetic_events(seed: int = 5107) -> list[Event]:
    """Generate an intentionally late, revised and replayed subscription history.

    Stable customer IDs and plan-price variants are entirely fabricated. Initial
    records include earlier history, allowing reactivation to be distinguished
    from genuinely new accounts.
    """
    rng = random.Random(seed)
    output = []
    live = {}
    plans = (1900, 3900, 7900, 12900, 19900)

    def append(account, subscription, effective, mrr, revision=1, delay=0, annual=None):
        d = date.fromisoformat(effective)
        if annual is None:
            annual = rng.random() < 0.26
        cadence = 12 if annual else 1
        e = Event(f"E{len(output)+1:05d}", account, subscription, effective,
                  (d + timedelta(days=delay)).isoformat(), revision, mrr * cadence, cadence)
        output.append(e)
        live[(account, subscription)] = mrr
        return e

    # Historical state before reporting starts. Some accounts hold add-on subscriptions.
    for i in range(1, 681):
        account = f"A{i:04d}"
        initial = rng.choice(plans)
        append(account, account + "-core", "2024-10-01", initial)
        if rng.random() < 0.30:
            append(account, account + "-addon", "2024-10-05", rng.choice((900, 1500, 2500)))
        if rng.random() < 0.10:
            for a, s in list(live):
                if a == account:
                    append(a, s, "2024-12-14", 0)
    next_id = 681
    for month in range(1, 7):
        # New account arrivals, with varying account composition and individual start days.
        for _ in range(41 + month * 2):
            account = f"A{next_id:04d}"
            next_id += 1
            day = rng.randint(2, 24)
            append(account, account + "-core", f"2025-{month:02d}-{day:02d}",
                   rng.choice(plans), delay=rng.choice((0, 0, 0, 2, 5)))
            if rng.random() < 0.23:
                append(account, account + "-addon", f"2025-{month:02d}-{day:02d}",
                       rng.choice((900, 1500, 2500)))
        accounts = sorted({a for a, s in live})
        for a in accounts:
            keys = sorted(k for k in live if k[0] == a)
            active = [k for k in keys if live[k] > 0]
            day = rng.randint(25, 28)
            effective = f"2025-{month:02d}-{day:02d}"
            draw = rng.random()
            if not active:
                if draw < .14:
                    append(a, a+"-core", effective, rng.choice(plans), delay=1)
                continue
            if draw < .055:
                # A full account loss may cancel multiple subscription lines.
                for k in active:
                    append(*k, effective, 0, delay=rng.choice((0, 0, 1, 7)))
            elif draw < .12:
                k = rng.choice(active)
                append(*k, effective, live[k] + rng.choice((900, 1500, 2400)), delay=1)
            elif draw < .19:
                k = rng.choice(active)
                amount = max(0, live[k] - rng.choice((900, 1500, 2400)))
                append(*k, effective, amount, delay=1)
            elif draw < .21 and (a, a+"-addon") not in active:
                append(a, a+"-addon", effective, 900, delay=1)
        # Corrections apply to selected original events and arrive after month close.
        candidates = [e for e in output if e.effective_date.startswith(f"2025-{month:02d}-")
                      and e.mrr_cents > 0 and e.revision == 1
                      and live[e.account_id, e.subscription_id] == e.mrr_cents]
        for e in rng.sample(candidates, min(5, len(candidates))):
            # Avoid duplicate revision at a key, update current amount for later changes.
            if live[e.account_id, e.subscription_id] != e.mrr_cents:
                continue
            append(e.account_id, e.subscription_id, e.effective_date,
                   e.mrr_cents + 300, revision=2, delay=18, annual=(e.cadence_months == 12))
    output.extend(rng.sample(output, 37))  # exact transport retries
    rng.shuffle(output)                  # processing must not depend on row order
    return output


def save_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError("Empty result would hide schema")
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(output_dir: Path, seed: int = 5107) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    events = synthetic_events(seed)
    db, qa = ingest(events)
    results, revisions, detailed = [], [], []
    frozen_cutoff = "2025-07-31"
    try:
        for i in range(1, 7):
            month = f"2025-{i:02d}-01"
            book_cutoff = (date.fromisoformat(next_month(month)) + timedelta(days=1)).isoformat()
            frozen_rows = balances(db, month, frozen_cutoff)
            booked_rows = balances(db, month, book_cutoff)
            assert frozen_rows == independent_snapshot(events, month, frozen_cutoff)
            assert booked_rows == independent_snapshot(events, month, book_cutoff)
            frozen, booked = summarize(frozen_rows), summarize(booked_rows)
            results.append({"month": month[:7], "known_through": frozen_cutoff, **frozen})
            revisions.append({"month": month[:7], "book_cutoff": book_cutoff,
                              "restatement_cutoff": frozen_cutoff,
                              "booked_closing_cents": booked["closing_cents"],
                              "restated_closing_cents": frozen["closing_cents"],
                              "delta_cents": frozen["closing_cents"]-booked["closing_cents"],
                              "booked_nrr_pct": booked["nrr_pct"],
                              "restated_nrr_pct": frozen["nrr_pct"]})
            detailed.extend({"month": month[:7], **r} for r in frozen_rows)
        assert all(a["closing_cents"] == b["opening_cents"] for a,b in zip(results, results[1:]))
        save_csv(output_dir / "monthly_bridge.csv", results)
        save_csv(output_dir / "restatement_audit.csv", revisions)
        save_csv(output_dir / "account_bridge.csv", detailed)
        save_csv(output_dir / "ingest_audit.csv", [qa])
        save_csv(output_dir / "synthetic_events.csv",
                 [{f.name: getattr(e, f.name) for f in fields(Event)} for e in events])
    finally:
        db.close()
    print("Ingest:", qa)
    for row in results:
        print(row["month"], "MRR", row["closing_cents"], "NRR", row["nrr_pct"],
              "GRR", row["grr_pct"])
    print("SQL and independent snapshots agree for all 12 month/cutoff pairs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=BASE / "results")
    parser.add_argument("--seed", type=int, default=5107)
    args = parser.parse_args()
    run(args.out, args.seed)
