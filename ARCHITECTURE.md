# Architecture and metric contracts

## Lifecycle and command contract

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> AUTHORIZED: authorize requested cents
    CREATED --> DECLINED: decline
    AUTHORIZED --> VOIDED: void
    AUTHORIZED --> CAPTURED: capture at most requested
    CAPTURED --> CAPTURED: refund or chargeback within remaining net
    CAPTURED --> SETTLED: settle exact net
```

The Java engine validates transition, cents and idempotency key before changing state. Reusing the same key and payload returns the original event, while a changed payload rejects the request. A failed operation does not reserve a key. This protection is limited to the life of one engine instance. Event sequence is strictly increasing. Python independently replays the event sequence, then compares final states and integer amounts to the Java payment records.

## Analytical grains

- Payment: one synthetic attempted payment; unique ID; requested/captured/refunded/disputed/settled EUR cents.
- Event: one successful simulated command, with unique event ID and sequence; idempotent repeats do not create an event.
- Statement: one external-style synthetic statement line; unique statement reference; payment references may deliberately be absent, incorrect or duplicated.
- Reconciliation: one payment reference with expected or actual settlement activity, including orphan references.
- Daily mart: payment date × merchant × channel; aggregate amounts and counts.
- Journal: one account posting per monetary event and account; two accounts in this teaching ledger.

## Invariants

1. `0 <= refund + dispute <= captured <= requested`.
2. `net = captured - refunded - disputed` and `outstanding = net - settled >= 0`.
3. Independent replay exactly matches all payment states and amounts.
4. Sum of daily marts equals payment-level totals and source counts.
5. Every expected settlement and every statement amount is included in reconciliation, even when mismatched.
6. Every monetary journal event has equal debit and credit. Capture debits clearing asset and credits merchant payable; refund, chargeback and expected settlement reverse those entries. Ending clearing asset and opposite merchant liability equal outstanding net. This is a simplified expected-settlement journal, not actual bank accounting.

## Settlement controls

`MATCHED`: exactly one statement line with correct amount. `MISSING`: expected settled payment without statement. `DUPLICATE`: more than one line (takes precedence over mismatch). `AMOUNT_MISMATCH`: single line, different amount. `ORPHAN`: unknown payment reference. `UNEXPECTED`: statement line for payment that is not settled (covered by unit test; not present in the default fixture). `NOT_DUE`: no expected settlement or statement; excluded from reconciliation register. Signed difference is actual minus expected. Absolute exception exposure is the sum of absolute differences for filtered exception rows, not financial loss. Statement lines are grouped by payment reference, not bank date.

## Metrics and privacy

Approval rate uses all authorized attempts, including later voids. Refund and chargeback rates count affected captured payments / captured payments, not card network ratios. Merchant/month scope uses payment date. Orphans have no payment date or merchant. The canonical renderer independently regenerates the fixture and rejects any changed snapshot. No actual account information or payment instruments are accepted; the read-only API generates only the fixture. The committed HTML contains an embedded verified snapshot and does not send records to an external API. GitHub Actions publishes static reporting only, never the API or Java service.
