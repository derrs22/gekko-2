# Private usability test

Prepared 20 October 2026 for `gekko2-private-test-20261020.zip`.
This single ZIP contains the unchanged verified 19 October app plus the participant
brief, blank feedback sheet and observer materials. Give participants **START
HERE.txt** first; keep this observer guide for recording the study. Earlier private
ZIPs remain unchanged.

The next milestone is one understandable daily US-stock paper-research journey.
The universe design and customization remain; broader feature expansion waits
while we establish whether people can complete and understand this journey.

## Give this task to the tester

> Try Gekko on your own computer. Investigate one US stock or ETF you recognize
> using Daily data and Python research. Decide whether the evidence supports
> waiting or reviewing a paper proposal. Find the record of your decision and
> check what remains when you close and reopen Gekko.

This is paper practice with fictional account funds. There is no requirement to
trade, connect AI, pay for a service or sign up for a new account. You may use
your own existing data connection or completed CSV data. If prerequisites or
missing data prevent progress, stop and describe the obstacle. That is useful
feedback; do not change rules or limits just to obtain a qualifying signal.

Use the package's README and Quickstart if needed. Keep API keys, temporary
pairing keys and account details on your own computer. Send back the blank
[feedback sheet](PRIVATE_BETA_FEEDBACK.md) filled with nonsecret observations.

## Observe without coaching

Recruit 3–5 people with mixed software/trading experience, including beginners.
At least one must use a separate computer. Do not exclude people who lack Python,
a data account or API keys; record those prerequisites as setup friction.
Do not contact testers or send files without the maintainer's authorization.

Let the participant work with the shipped guide. Record start/end times, wrong
turns and their own words. If they request help, record the request before giving
any hint. Mark the attempt assisted from that point; a later success cannot be
reported as unassisted. Do not repair their setup silently or coach the desired
answer. Stop if they are uncomfortable sharing their screen or entering a key.

| Task to observe | What to record |
| --- | --- |
| Start the extracted package | Installation requirements, launch errors, pairing and time to a usable workspace |
| Find one stock's Daily chart | Ticker discovery, data/account barriers, source and timestamp understanding |
| Run and understand research | Time to first understandable result, selected rule, blockers versus no signal, next action |
| Decide and find the record | Waiting is valid; inspect a qualifying draft only if available; understand separate approval and simulation |
| Close and reopen | Saved settings/data/records, remembered versus session-only connections, recovery and export discoverability |

After the attempt, ask the tester to explain:

1. Was any real money or broker order involved?
2. Where did the data come from, and how old was it?
3. Did the rule fail to match, or was evidence missing? What is the difference?
4. What would approval do? What separate action would simulate a trade?
5. If a draft was available, what do its shares and planned stop mean? Does that
   stop guarantee the largest possible loss?
6. What useful work did the agents do? Would you return, and for what task?

Do not mark a correct no-trade decision as failure. Conversely, clicking through
without understanding paper authority or risk is not a successful outcome.

## Record evidence honestly

Use one status per task: **unassisted**, **assisted**, **blocked** or **stopped**.
Report participant counts and elapsed-time median/range, with the sample size.
Keep setup failures in the results; do not report only successful users.
An offline fictional lesson offered after a blocked attempt is a separate exercise
and cannot count as successful data onboarding or real-account verification.

If someone later returns voluntarily, record their own explanation and whether
it is self-reported or directly observed. Do not install telemetry or schedule
messages to manufacture a retention result.

## Proposed milestone completion

- At least three people complete and understand the core journey without coaching,
  including a participant on another computer; report every attempted session.
- Critical misconceptions about real-money authority, data freshness or planned
  stops are corrected in the product and the affected task is retested.
- Repeated blockers are ranked by observed impact; fix the top three before
  broadening features. Label retests separately from first attempts.
- Record the useful outcome and remaining failures. Do not use test counts,
  animation quality or simulated profit as substitutes for observed usefulness.

No tester results exist yet for this study. This milestone does not replace the
remaining [release acceptance](RELEASE_ACCEPTANCE.md) checks for real accounts,
paper accounting/recovery, security, redistribution or public release approval.

Keep completed feedback privately outside the repository. Use aliases rather
than names; exclude credentials, browser proofs, account numbers, personal
financial details and screenshots containing secrets. Redact diagnostics before
sharing. The maintainer manually summarizes nonsecret findings into the next work.
