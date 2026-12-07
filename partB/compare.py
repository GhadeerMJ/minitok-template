"""Part B — compare the Part-A regex/DFA tokenizer with tiktoken (cl100k_base).

Run from the repo root:

    pip install tiktoken
    python partb/compare.py

Prints the numbers you need for report.pdf and also writes them to
partb/results.md. tiktoken is used ONLY in this file (README §Part B).
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import tiktoken  # noqa: E402  (Part B only)

from minitok.automata import ScanError, Token, build_token_dfa, scan  # noqa: E402
from minitok.bpe_from_scratch import encode as bpe_encode  # noqa: E402
from minitok.bpe_from_scratch import train_bpe  # noqa: E402
from minitok.spec import load_spec  # noqa: E402

HERE = Path(__file__).resolve().parent
CORPUS = (HERE / "corpus.txt").read_text(encoding="utf-8")
SPEC = load_spec(HERE / "spec.json")
DFA = build_token_dfa(SPEC)
ENC = tiktoken.get_encoding("cl100k_base")

# The code part ends at the first prose paragraph.
SPLIT_AT = CORPUS.index("Tokenizers sit quietly")
PARTS = {"code": CORPUS[:SPLIT_AT], "prose": CORPUS[SPLIT_AT:], "all": CORPUS}

PROBES = {
    "common word": "language",
    "rare word": "floccinaucinihilipilification",
    "long identifier": "InternationalizationConfigurationManager",
    "snake_case identifier": "compute_average_token_length",
    "integer": "3141592653589793",
    "year": "2026",
    "float": "12.75",
    "emoji": "🚀",
    "emoji (ZWJ sequence)": "👩‍💻",
    "Arabic": "مرحبا",
}

BPE_MERGES = 200

out_lines: list[str] = []


def emit(line: str = "") -> None:
    print(line)
    out_lines.append(line)


# ---------------------------------------------------------------- Part A side
def minitok_tokens(text: str) -> tuple[list[Token], list[tuple[int, str]]]:
    """Scan with the Part-A DFA. On ScanError, record the offending character
    as UNKNOWN, skip it, and keep scanning (so one emoji doesn't stop us)."""
    tokens: list[Token] = []
    unknown: list[tuple[int, str]] = []
    offset = 0
    while offset < len(text):
        try:
            for t in scan(DFA, SPEC, text[offset:]):
                tokens.append(Token(t.type, t.lexeme, t.position + offset))
            break
        except ScanError as exc:
            # tokens before the error are lost by scan(); rescan just that prefix
            bad = offset + exc.position
            if exc.position > 0:
                for t in scan(DFA, SPEC, text[offset:bad]):
                    tokens.append(Token(t.type, t.lexeme, t.position + offset))
            unknown.append((bad, text[bad]))
            offset = bad + 1
    return tokens, unknown


def minitok_pieces(word: str) -> list[str]:
    toks, unk = minitok_tokens(word)
    pieces = [f"{t.type}:{t.lexeme}" for t in toks]
    pieces += [f"UNKNOWN:{c}" for _, c in unk]
    return pieces


# ---------------------------------------------------------------- tiktoken side
def tiktoken_pieces(text: str) -> list[str]:
    pieces = []
    for tid in ENC.encode(text):
        raw = ENC.decode_single_token_bytes(tid)
        try:
            pieces.append(raw.decode("utf-8"))
        except UnicodeDecodeError:
            pieces.append(f"<bytes {raw.hex(' ')}>")  # partial UTF-8 sequence
    return pieces


# ---------------------------------------------------------------- report
def main() -> None:
    emit("# Part B results")
    emit()
    emit(f"Corpus: {len(CORPUS.encode('utf-8'))} bytes, {len(CORPUS)} characters, "
         f"{CORPUS.count(chr(10))} lines")
    emit()

    emit("## 1. Vocabulary size")
    emit()
    all_toks, all_unknown = minitok_tokens(CORPUS)
    emit(f"- minitok: {len(SPEC.tokens)} token classes "
         f"({', '.join(t.name for t in SPEC.tokens)}); "
         f"{len({(t.type, t.lexeme) for t in all_toks})} distinct (class, lexeme) "
         "pairs seen in the corpus (unbounded in principle: every new identifier "
         "is a new lexeme)")
    emit(f"- tiktoken cl100k_base: {ENC.n_vocab} fixed token ids; "
         f"{len(set(ENC.encode(CORPUS)))} distinct ids used in the corpus")
    emit()

    emit("## 2. Tokens per corpus")
    emit()
    emit("| Part | chars | minitok tokens (skip removed) | minitok UNKNOWN chars | "
         "tiktoken tokens | chars/token minitok | chars/token tiktoken |")
    emit("|---|---|---|---|---|---|---|")
    for name, text in PARTS.items():
        toks, unk = minitok_tokens(text)
        n_tik = len(ENC.encode(text))
        n_min = len(toks) + len(unk)
        emit(f"| {name} | {len(text)} | {len(toks)} | {len(unk)} | {n_tik} | "
             f"{len(text) / max(n_min, 1):.2f} | {len(text) / max(n_tik, 1):.2f} |")
    emit()
    emit("minitok token classes in the corpus: "
         + ", ".join(f"{k}={v}" for k, v in Counter(t.type for t in all_toks).most_common()))
    if all_unknown:
        emit("Characters minitok could not tokenize: "
             + " ".join(sorted({c for _, c in all_unknown})))
    emit()

    emit("## 3. Case studies (word tokenized on its own, and after a space for tiktoken)")
    emit()
    emit("| Case | Input | minitok | tiktoken | tiktoken (leading space) |")
    emit("|---|---|---|---|---|")
    for case, word in PROBES.items():
        m = " · ".join(minitok_pieces(word))
        t = " · ".join(repr(p) for p in tiktoken_pieces(word))
        ts = " · ".join(repr(p) for p in tiktoken_pieces(" " + word))
        emit(f"| {case} | `{word}` | {m} | {t} | {ts} |")
    emit()

    emit(f"## 4. Bonus: scratch BPE ({BPE_MERGES} merges trained on the corpus) vs tiktoken")
    emit()
    merges = train_bpe(CORPUS, BPE_MERGES)
    emit("First 20 merges learned: "
         + ", ".join(f"{a!r}+{b!r}" for a, b in merges[:20]))
    emit()
    emit("Note: our BPE is character-level and trained on ~2 KB; cl100k_base is "
         "byte-level, trained on a huge corpus, and pre-splits text with a regex "
         "before merging, so merges never cross word boundaries.")
    emit()
    emit("| Part | scratch BPE tokens | tiktoken tokens |")
    emit("|---|---|---|")
    for name, text in PARTS.items():
        emit(f"| {name} | {len(bpe_encode(text, merges))} | {len(ENC.encode(text))} |")
    emit()
    emit("| Case | scratch BPE | tiktoken |")
    emit("|---|---|---|")
    for case, word in PROBES.items():
        b = " · ".join(repr(p) for p in bpe_encode(word, merges))
        t = " · ".join(repr(p) for p in tiktoken_pieces(word))
        emit(f"| {case} | {b} | {t} |")

    (HERE / "results.md").write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    print(f"\n(wrote {HERE / 'results.md'})")


if __name__ == "__main__":
    main()
