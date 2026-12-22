"""
Random clip order in which the two clips of a matched pair are kept apart.

Method: shuffle all clips and reject the order if two clips of a pair are too close (rejection sampling), so every
valid order is equally likely. The seed is the participant ID: a returning rater gets the same order again, and the
spacing also holds across sessions once the clips already rated are removed from the front.
"""
import random


def _violations(order, pair_of, min_gap):
    """Number of pairs with fewer than min_gap other clips between their two clips."""
    last_seen, count = {}, 0
    for i, clip in enumerate(order):
        pair = pair_of.get(clip)
        if pair is None:
            continue
        if pair in last_seen and i - last_seen[pair] - 1 < min_gap:
            count += 1
        last_seen[pair] = i
    return count


def spaced_order(clips, pair_of, min_gap, seed, max_attempts=10000):
    """
    Return the clips in random order with at least min_gap other clips between the two clips of a pair.

    Parameters:
    - clips: clip names (their input order does not matter)
    - pair_of: dict clip name -> pair id; clips without an entry are placed freely
    - min_gap: minimum number of clips in between (0 = plain shuffle)
    - seed: any string; the same clips and seed give the same order
    - max_attempts: afterwards the order with the fewest violations is returned (only happens if there are
      too few pairs for the gap, e.g. 1 or 2 pairs with min_gap 2)
    """
    rng = random.Random(str(seed))
    order = sorted(clips)
    best, best_violations = list(order), None
    for _ in range(max_attempts):
        rng.shuffle(order)
        violations = _violations(order, pair_of, min_gap)
        if violations == 0:
            return list(order)
        if best_violations is None or violations < best_violations:
            best, best_violations = list(order), violations
    print(f"[WARNING] No clip order with {min_gap} clips between paired clips found; {best_violations} pair(s) are closer")
    return best
