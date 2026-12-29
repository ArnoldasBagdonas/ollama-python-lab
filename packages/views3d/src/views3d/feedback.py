"""Rolling best-valid stopping rule shared by the API, CLI and benchmark."""

import math

EPSILON = 1e-12


def decision(history, policy, elapsed, cancelled=False):
    best = []
    winner = None
    error = None
    for index, row in enumerate(history):
        score = row.get("score")
        if row.get("valid") and score is not None and math.isfinite(score) and score >= 0:
            if error is None or score < error:
                error, winner = score, index
        best.append(error)
    prior = best[-1-policy.patience] if len(best) > policy.patience else None
    gain = (prior-error) / max(prior, EPSILON) if prior is not None else None
    reason = None
    if cancelled:
        reason = "cancelled"
    elif elapsed >= policy.timeout:
        reason = "timeout"
    elif error is not None and (error <= EPSILON or (policy.target is not None and error <= policy.target)):
        reason = "target_error"
    elif gain is not None and gain < policy.min_improvement and not math.isclose(
            gain, policy.min_improvement, rel_tol=1e-12, abs_tol=EPSILON):
        reason = "saturation"
    elif len(history) >= policy.max_attempts:
        reason = "max_attempts" if winner is not None else "no_valid_attempt"
    return {"stop_reason": reason, "best_attempt": winner, "best_score": error, "prior_window_score": prior,
            "relative_improvement": gain, "attempts": len(history), "elapsed_seconds": elapsed}
