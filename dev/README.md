# Scripts in dev/

Run them from the project root as modules, for example `python -m dev.test_board`.

Every test below that touches the database asks for the database owner's password (hidden input), creates and removes its own throwaway accounts, and refuses to run against a database without this schema. They do not touch real accounts or the real budgets. Do not run them against a database that holds real data.

## Application tests

| Script | What it covers |
|---|---|
| `test_schema.py` | The database itself: limits, grants, triggers, views and the pledge race |
| `test_roles.py`, `test_admin.py` | Role separation, CSRF tokens, the admin page |
| `test_requesters.py` | Sign-up limits, posting a need, my needs, withdrawing a need |
| `test_verifiers.py` | The review queue, the two checks, the guarded public text, decisions that race |
| `test_board.py` | The public board, a need's page, the map data, the rate limit |
| `test_supporters.py` | Pledging, account visibility, marking as sent, cancelling |
| `test_receipts.py` | Confirming and disputing a pledge, settling disputes |
| `test_suggestion.py` | The suggested amount and when it hides |
| `test_friendly_errors.py` | Readable error pages for browsers, plain statuses for everything else |
| `test_polish.py` | Error lists, IBAN wrapping, plain funding wording, receipt heading, the small-cell warning |
| `test_notices.py` | The bank-transfer notices on the pledge form, the need page and the post form |
| `test_header.py` | The board header for visitors, signed-in users and bad sessions |
| `test_stats.py` | The front-page stats view and its line on the board |
| `test_withdrawal_reason.py` | The text guard on a withdrawal reason |
| `test_analytics_engine.py`, `test_analytics_routes.py` | The private counts and the analyst pages |
| `test_item_schema.py` | Item needs and offers in the database: constraints, triggers, views, grants |
| `test_item_posting.py`, `test_item_verify.py`, `test_item_board.py` | Posting an item need, the verifier's review of it, and its board and need pages |
| `test_item_claims.py`, `test_item_handover.py`, `test_item_chase.py` | Offering units, release and decline, handover, confirming and disputing, settling, and the verifier nudge |
| `test_item_stats.py`, `test_item_analytics.py` | The front-page item figures and the item groupings in the analytics |
| `test_pledge_code.py` | The transfer reference code on money pledges: format, who sees it and when, grants, backfill |
| `test_notifications.py` | The in-app notices written by triggers, who gets which, the banner, the history page, the grants |
| `test_account_delete.py` | Account deletion: the blocker list, the password check, the anonymizing, the rows that stay |
| `test_account_menu.py` | The account menu on every signed-in page: who sees which items, one sign-out form per page, the unread count, signing out from the menu |
| `test_notice_clear.py` | Notices marked read when a pledge moves on: donor and requester, dispute and settlement, two pledges at once, self-cancel and expiry |
| `test_approve_link.py` | After approving, the verifier's queue links to the need's public page; other outcomes do not. It only reads the database |
| `test_signin_polish.py` | The sign-in prompts on the board and need pages for visitors, supporters and other roles. It only reads the database |
| `test_empty_hint.py` | The board's empty-state message: no matches for the filters, no needs at all, a page past the end. It only reads the database |
| `test_admin_params.py` | The admin audit log shows query parameters as a sentence, not as a Python dict. It only reads the database |
| `test_event_names.py` | Readable event names in the verifier's pledge history. It reads source only and cannot render the page, so look at one pledge's history in a browser |

To run them in turn:

```powershell
foreach ($t in "test_schema","test_roles","test_admin","test_requesters","test_verifiers","test_board","test_supporters","test_receipts","test_suggestion","test_friendly_errors","test_polish","test_notices","test_header","test_stats","test_analytics_engine","test_analytics_routes","test_withdrawal_reason","test_item_schema","test_item_posting","test_item_verify","test_item_board","test_item_claims","test_item_handover","test_item_chase","test_item_stats","test_item_analytics","test_pledge_code","test_notifications","test_account_delete","test_account_menu","test_notice_clear","test_approve_link","test_signin_polish","test_empty_hint","test_admin_params","test_event_names") {
  "=== $t"
  python -m dev.$t 2>&1 | Select-String "^FAIL|PASS|Traceback|AssertionError"
}
```

## Other scripts

| Script | What it is |
|---|---|
| `test_dp_statistical.py`, `test_engine_dp.py` | Statistical checks that the noise matches its epsilon, with deliberately wrong controls. They take a few minutes |
| `test_ratelimit.py`, `test_ratelimit_expiry.py` | The login lockout. Run the second at least five minutes after the first. Both print their expected values; they do not assert them |
| `attack_sim.py` | A simulation of an analyst averaging away noise by repeating a query. It uses no database |
| `check_failures.py` | A helper that lists the failed logins used by the lockout tests |

Scripts of the earlier design (the beneficiary engine, the query builder, the old forms and the old handover flow) were removed. They are kept at the tag `demo-old-schema`.
