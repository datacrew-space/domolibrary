# 1. Record decisions and observed Domo behaviour

Domo's API is mostly undocumented, and feature switches make instances behave
differently. What was learned by probing gets lost unless it is written where the
next change will look.

- A decision that is hard to reverse, surprising, and a real trade-off gets a
  record in `docs/adr/`.
- Observed API behaviour goes in the docstring of the route or method that relies
  on it, and in the topic's record. Say what was observed and on how much; mark
  anything unproved "observed, unverified".
- Records use no instance names, customer IDs or other real identifiers.
