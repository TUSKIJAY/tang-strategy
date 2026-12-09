# MCP Session Window Recovery

- Lifecycle schema: `operating-modes-v1`
- Status: Active
- Plan slug: `2026-12-09-tang-strategy-mcp-session-window-recovery-plan`
- Revision: `v1-proposed-2026-12-09`
- Design reviews: review-001.md
- Latest design verdict: approve
- Review independence: attested
- Activation evidence: user-instruction:2026-12-09-repair-and-republish
- Current phase: phase-1
- Phase state: in-progress
- Phase entry gate: design-approved
- Next gate: production-acceptance
- Implementation review: implementation-review-001.md@accept
- Final disposition: none
- Verified implementation commit: e330927ba94937d080051465ec8bcb971a029864
- Lifecycle reconciliation commit: none

## Outcome and authority

The user explicitly requested repair and republication of the failed December 8
Tang publication, followed by deletion of its failure notifications only after
verified success. This authorizes the necessary scoped repair, deployment,
ordinary main fast-forward, data publication and exact notification cleanup.
After independent design approval, the same instruction authorizes activation
and execution. Preserve unrelated development work and all existing gates.

## Observed blocker

Git and Discord transport recovery is deployed in the runner. The production
TradingView readiness passed on its third probe, but actual pair fetching then
failed on TLS transport and the transaction rolled back. A separate 30-second
probe also failed with TLS EOF; direct access failed hostname verification.
Do not disable TLS verification or change global proxy settings.

The existing explicit IBKR MCP fallback has four complete raw responses for
the exact US SPY and QQQ stock contracts. The API includes overnight bars even
when a primary exchange is supplied. `_rows` rejects valid target-date bars
outside 04:00–20:00 ET, so a complete historical day cannot be recovered after
midnight. Diagnostic selection of that declared window yields 960/192 bars per
symbol, 390/78 RTH bars, and passing native 1m/5m comparison. This diagnostic
does not authorize import and does not modify the raw package.

Evidence remains outside Git in the incident receipt folder
`/Users/neowang/.openclaw/state/tang-publisher/receipts/recovery-20261209-git-transport/`.

## Scoped change

Normalize every source row through the existing shape, numeric, OHLC, timezone,
alignment and global order checks first. Select only rows whose New York date
matches the authorized day and whose local time is in [04:00, 20:00). Count
excluded rows, including extra dates and extra session hours, and expose those
counts in the existing per-symbol MCP diagnostics. Preserve all four raw tool
responses and their hashes unchanged. No synthetic bars, clipping, resampling,
provider mixing, volume scaling or alteration of native 5m prices is allowed.

Keep calendar-aware RTH completeness, cross-frame comparison, zero-volume
handling, source provenance, approximate VWAP labeling, immutable package
storage, candidate DB acceptance, history preservation, Release verification,
Pages identity, Discord ordering and readback unchanged. Limit product edits
to the MCP parser, focused tests and its recovery documentation.

## Verification and deployment

1. Test extra same-day hours and other dates, exact 04:00/20:00 boundaries,
   preserved raw bytes, excluded counts, malformed/duplicate/out-of-order
   excluded rows, RTH gaps and native 1m/5m mismatch rejection. Run the full
   backend suite and governance checks using existing project runtimes.
2. Validate the unchanged real four-response package with the actual helper.
   Exercise existing atomic pair acceptance in an isolated copy of the verified
   database; prove prior dates remain, integrity/FK pass, and July 17 assembly
   retains nonempty 1m/5m bars. Leave production DB untouched during review.
3. Obtain independent implementation acceptance. Wait for the existing TV run
   and its lease to finish and for Pages to be idle before any main push.
   Deploy only the reviewed fast-forward; preserve the exact enabled cron.
   If TV already published December 8, do not import or resend that date.
4. Otherwise use the existing explicit MCP package production command for
   December 8. Preserve source-bound pending-transaction recovery and renderer
   SHA requirements. Verify finalized transaction, exact Release/Pages hashes,
   screenshots and ordered Discord content before claiming success or deleting
   the verified bot failure messages. Record real IDs and final cron/circuit.

Failure preserves raw evidence and completed transaction stages. It never
permits force pushing, resetting delivery history, weakening quality gates or
changing the default TradingView source. The unrelated previous plan remains
outside this repair; its historical record is preserved.
