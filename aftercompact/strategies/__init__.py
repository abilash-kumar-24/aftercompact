from . import baselines, structured

# Report order. none/full are floor/ceiling reference points, not contenders.
STRATEGIES = {
    "none": baselines.none,
    "truncate": baselines.truncate,
    "naive": baselines.naive,
    "strong_baseline": baselines.strong_baseline,
    "structured_nocheck": structured.compact_nocheck,
    "structured": structured.compact,
    "full": baselines.full,
}
