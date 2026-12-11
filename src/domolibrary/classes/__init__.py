"""Entity-class entrypoints.

This package is the preferred scripting surface for agents and automation.
Import entity modules (for example ``domolibrary.classes.DomoDataset``) rather
than scripting directly against ``domolibrary.routes``.

The exports below intentionally expose high-traffic entity modules used by
scripts while keeping imports lazy to avoid circular-import regressions.
"""
