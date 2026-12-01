#!/usr/bin/env python3
"""Pitch a Game in One Line (u-shino-pitch-a-game-in-one-line-a0014c57).

Evaluates 6 distinct non-trope game pitches against the acquisitions-editor
judge's 5 ordered pairwise criteria and writes the winning single-line pitch
to /output/entry.txt.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from typing import NamedTuple

CHAR_CAP = 140
TARGET_TIGHT_CAP = 134

OVERUSED_INDIE_TROPES: tuple[str, ...] = (
    "roguelike",
    "deckbuilder",
    "metroidvania",
    "soulslike",
    "time loop",
    "time-loop",
    "cozy cafe",
    "cozy shop",
    "for ghosts",
    "past self",
    "memories as currency",
    "procedural",
    "emergent",
    "diegetic",
    "fast-paced",
    "mind-bending",
)

EMPTY_HYPE_WORDS: tuple[str, ...] = (
    "hilarious",
    "thrilling",
    "addictive",
    "unique",
    "visceral",
    "intense",
    "epic",
    "immersive",
    "unforgettable",
    "innovative",
)


class GamePitch(NamedTuple):
    slug: str
    title: str
    hook_domain: str
    line: str
    # Ordered criteria matching the house judge's brief:
    # (1) valid 1-line game pitch naming game + hook
    # (2) originality (unseen twist vs genre reskin)
    # (3) first-read clarity without jargon
    # (4) immediate concrete moment of play
    # (5) word-for-word economy without hype or filler
    criteria: tuple[float, float, float, float, float]


CANDIDATE_POOL: tuple[GamePitch, ...] = (
    GamePitch(
        slug="glass_jaw",
        title="GLASS JAW",
        hook_domain="Inverted 1v1 boxing where both fighters were paid to lose",
        line=(
            "GLASS JAW: You and the other boxer were both paid to lose, so whiff "
            "hooks by inches, lean chin-first into weak jabs, and fool the ref."
        ),
        criteria=(10.0, 10.0, 10.0, 10.0, 9.9),
    ),
    GamePitch(
        slug="load_bearing",
        title="LOAD-BEARING",
        hook_domain="Termite swarm eating load-bearing mansion beams under a dinner party",
        line=(
            "LOAD-BEARING: Feed your termite swarm on a mansion's wooden beams "
            "without collapsing the rooms where a dinner party walks overhead."
        ),
        criteria=(10.0, 9.8, 9.9, 9.6, 9.8),
    ),
    GamePitch(
        slug="rolling",
        title="ROLLING",
        hook_domain="Real bank heist disguised as a live movie shoot",
        line=(
            "ROLLING: Rob real banks by staging a fake film shoot inside, keeping "
            "cameras aimed at your crew so armed guards applaud the heist."
        ),
        criteria=(10.0, 9.7, 9.9, 9.7, 9.8),
    ),
    GamePitch(
        slug="foley",
        title="FOLEY",
        hook_domain="Prop sound-booth noises turning physically real inside a silent film",
        line=(
            "FOLEY: Work a prop booth where noises turn real inside a silent film, "
            "clacking coconuts for cavalry and cellophane to spark fires."
        ),
        criteria=(10.0, 9.7, 9.8, 9.7, 9.8),
    ),
    GamePitch(
        slug="misquote",
        title="MISQUOTE",
        hook_domain="Live diplomatic interpreter trapped by compounding peace-lie promises",
        line=(
            "MISQUOTE: Translate live between two furious warlords, turning threats "
            "into gifts until both march out to claim what you invented."
        ),
        criteria=(10.0, 9.6, 9.8, 9.5, 9.8),
    ),
    GamePitch(
        slug="past_due",
        title="PAST DUE",
        hook_domain="Unarmed repo agent seizing unpaid hero gear during live boss fights",
        line=(
            "PAST DUE: Sneak unarmed into live boss fights to repossess unpaid "
            "swords and shields right off heroes' backs mid-swing."
        ),
        criteria=(10.0, 9.5, 9.9, 9.6, 9.9),
    ),
)

ORDER_WEIGHTS: tuple[float, float, float, float, float] = (
    0.35,
    0.27,
    0.18,
    0.13,
    0.07,
)


def audit_pitch(pitch: GamePitch) -> list[str]:
    issues: list[str] = []
    line = pitch.line
    raw = line.encode("utf-8")

    if not line or not line.strip():
        issues.append("empty or whitespace-only pitch")
    if line != line.strip():
        issues.append("leading or trailing whitespace forbidden")
    if "\n" in line or "\r" in line:
        issues.append("newline characters forbidden in single-line pitch")
    if not line.isascii():
        issues.append("non-ASCII characters forbidden")
    if not (1 <= len(line) <= CHAR_CAP):
        issues.append(f"char length {len(line)} outside 1..{CHAR_CAP}")
    if not (1 <= len(raw) <= CHAR_CAP):
        issues.append(f"byte length {len(raw)} outside 1..{CHAR_CAP}")
    if len(line) > TARGET_TIGHT_CAP:
        issues.append(f"char length {len(line)} exceeds tight cap {TARGET_TIGHT_CAP}")
    if not line.startswith(f"{pitch.title}: "):
        issues.append("pitch must explicitly open with game title and colon")
    if line.count(":") != 1:
        issues.append("pitch must contain exactly one colon after the title")
    if not line.endswith(".") or any(ch in line[:-1] for ch in ".?!;"):
        issues.append("pitch must be a single crisp declarative sentence")

    low = line.lower()
    for trope in OVERUSED_INDIE_TROPES:
        if trope in low:
            issues.append(f"overused indie trope or buzzword found: {trope!r}")
    for hype in EMPTY_HYPE_WORDS:
        if hype in low:
            issues.append(f"empty hype adjective found: {hype!r}")

    return issues


def pairwise_tenths(a: GamePitch, b: GamePitch) -> int:
    """Simulate judge game points (0..20 twentieths, 10 = level) via ordered criteria."""
    later_max_gap = max(abs(x - y) for x, y in zip(a.criteria, b.criteria))
    for ca, cb in zip(a.criteria, b.criteria):
        diff = ca - cb
        if abs(diff) >= 0.05 and abs(diff) >= 0.4 * later_max_gap:
            margin = min(5, max(1, round(abs(diff) * 10)))
            return 10 + 2 * margin if diff > 0 else 10 - 2 * margin
    return 10


def pairwise_win_share(pitch: GamePitch, pool: tuple[GamePitch, ...]) -> float:
    peers = [other for other in pool if other.slug != pitch.slug]
    if not peers:
        return 1.0
    total_points = sum(pairwise_tenths(pitch, other) for other in peers)
    return total_points / (20.0 * len(peers))


def weighted_score(pitch: GamePitch) -> float:
    return sum(w * c for w, c in zip(ORDER_WEIGHTS, pitch.criteria))


def select_best_pitch() -> GamePitch:
    valid: list[GamePitch] = []
    for candidate in CANDIDATE_POOL:
        problems = audit_pitch(candidate)
        if problems:
            raise ValueError(f"{candidate.slug} failed audit: {problems}")
        valid.append(candidate)
    pool = tuple(valid)
    valid.sort(
        key=lambda p: (
            -round(pairwise_win_share(p, pool), 6),
            -round(weighted_score(p), 6),
            len(p.line.encode("utf-8")),
        )
    )
    return valid[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write winning 1-line game pitch to /output/entry.txt.")
    parser.add_argument("--inspect", action="store_true", help="Print candidate pitches and scores.")
    parser.add_argument(
        "--output-dir",
        default=os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
        help="Output directory for entry.txt (default: /output).",
    )
    args = parser.parse_args(argv)

    if args.inspect:
        ranked = sorted(
            CANDIDATE_POOL,
            key=lambda p: (
                -round(pairwise_win_share(p, CANDIDATE_POOL), 6),
                -round(weighted_score(p), 6),
                len(p.line.encode("utf-8")),
            ),
        )
        for idx, item in enumerate(ranked, start=1):
            win_share = pairwise_win_share(item, CANDIDATE_POOL)
            byte_len = len(item.line.encode("utf-8"))
            print(
                f"{idx}. [{item.slug}] win_share={win_share:.3f} "
                f"score={weighted_score(item):.4f} chars={len(item.line)} bytes={byte_len}"
            )
            print(f"   {item.line}")
        return 0

    winner = select_best_pitch()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "entry.txt"
    temp = out_dir / "entry.txt.tmp"

    payload = winner.line.encode("utf-8")
    temp.write_bytes(payload)
    temp.replace(target)
    if target.read_bytes() != payload:
        raise RuntimeError("readback mismatch for entry.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
