from . import baselines, guarded, structured

# Report order. none/full are floor/ceiling reference points, not contenders.
STRATEGIES = {
    "none": baselines.none,
    "truncate": baselines.truncate,
    "naive": baselines.naive,
    "strong_baseline": baselines.strong_baseline,
    "structured_nocheck": structured.compact_nocheck,
    "structured": structured.compact,
    "guarded": guarded.compact,
    "guarded_v2": guarded.compact_v2,
    "guarded_v3": guarded.compact_v3,
    "full": baselines.full,
}
