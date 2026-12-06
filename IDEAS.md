# Ideas for later (out of pilot scope)

- Record the `/goal` evaluator's verdict trail (`goal_status` met/reason) per run, and measure how often the evaluator says "met" while the hidden checker fails (evaluator false-accept rate).
- Add an arm that pins the `/goal` evaluator model via `ANTHROPIC_DEFAULT_HAIKU_MODEL`, to compare evaluator strength.
- Log `rate_limit_event` five-hour utilization deltas per run → a cost-per-run model for planning the full grid.
- A stronger blank-render check for B3 than gray std > 10 (e.g. foreground pixel fraction).
