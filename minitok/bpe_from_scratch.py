"""Bonus: a small deterministic character-level BPE implementation."""
from __future__ import annotations
from collections import Counter


def train_bpe(corpus: str, num_merges: int) -> list[tuple[str, str]]:
    if num_merges <= 0 or not corpus:
        return []
    symbols = list(corpus)
    merges: list[tuple[str, str]] = []
    for _ in range(num_merges):
        pairs = Counter(zip(symbols, symbols[1:]))
        if not pairs:
            break
        highest = max(pairs.values())
        pair = min(pair for pair, count in pairs.items() if count == highest)
        merges.append(pair)
        merged: list[str] = []
        i = 0
        while i < len(symbols):
            if i + 1 < len(symbols) and (symbols[i], symbols[i + 1]) == pair:
                merged.append(symbols[i] + symbols[i + 1])
                i += 2
            else:
                merged.append(symbols[i])
                i += 1
        symbols = merged
    return merges


def encode(text: str, merges: list[tuple[str, str]]) -> list[str]:
    symbols = list(text)
    for left, right in merges:
        merged: list[str] = []
        i = 0
        while i < len(symbols):
            if i + 1 < len(symbols) and symbols[i] == left and symbols[i + 1] == right:
                merged.append(left + right)
                i += 2
            else:
                merged.append(symbols[i])
                i += 1
        symbols = merged
    return symbols


def decode(tokens: list[str]) -> str:
    return "".join(tokens)
