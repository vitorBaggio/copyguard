"""Core rules. Pure functions, standard library only."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

DASHES = {"\u2014": "em dash", "\u2013": "en dash"}

NUMBER_WORDS = (
    "a an one two three four five six seven eight nine ten eleven twelve fifteen twenty "
    "thirty forty fifty sixty seventy eighty ninety hundred half and"
).split()
_QTY = r"(?:\d+(?:[.,]\d+)?|" + "|".join(NUMBER_WORDS) + r")"
# "real" (singular BRL) is left out on purpose: "a real deal" would be a false positive
_UNITS = r"cents?|dollars?|bucks?|reais|euros?"
PRICE = re.compile(
    r"(?<![a-z0-9])(?:(?:us|r)?\$ ?\d+(?:[.,]\d+)?|(?:" + _QTY + r" )+(?:" + _UNITS + r"))(?![a-z0-9])"
)
UNIT = re.compile(r"(?<![a-z0-9])(?:" + _UNITS + r")(?![a-z0-9])|\$")

BUILTIN_PACKS: dict[str, list[str]] = {
    "health-claims": [
        "cure", "cures", "heal", "healing", "weight loss", "lose weight", "burn fat",
        "fat burning", "belly fat", "detox", "inflammation", "anti-inflammatory",
        "blood sugar", "blood pressure", "cholesterol", "diabetes", "treatment",
        "remedy", "remedies", "pain relief", "immune", "metabolism", "miracle",
        "guaranteed results",
    ],
    "health-claims-pt": [
        "cura", "curar", "emagrecer", "emagrecimento", "diabete", "diabetes",
        "remedio", "desinchar", "queima gordura", "milagre", "resultado garantido",
    ],
}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str
    message: str

    def __str__(self) -> str:
        loc = f"{self.path}:{self.line}" if self.line else self.path
        return f"{loc}: [{self.rule}] {self.message}"


@dataclass
class Config:
    banned: list[str] = field(default_factory=list)
    check_dashes: bool = True
    price_hedge: str | None = None  # e.g. "about": every price must follow this word
    max_line_words: int | None = None


def normalize(text: str) -> str:
    """Lowercase, strip accents (NFKD) and collapse hyphens/underscores/slashes/whitespace."""
    s = unicodedata.normalize("NFKD", text.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[-_/\s]+", " ", s).strip()


def _term_regex(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z0-9])" + re.escape(normalize(term)) + r"(?![a-z0-9])")


def load_terms(path: Path) -> list[str]:
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        t = raw.strip()
        if t and not t.startswith("#"):
            out.append(t)
    return out


def load_config(packs: list[str] | None = None, wordlists: list[Path] | None = None,
                **kwargs) -> Config:
    terms: list[str] = []
    for p in packs or []:
        if p not in BUILTIN_PACKS:
            raise ValueError(f"unknown pack '{p}', available: {', '.join(sorted(BUILTIN_PACKS))}")
        terms += BUILTIN_PACKS[p]
    for w in wordlists or []:
        terms += load_terms(Path(w))
    seen, unique = set(), []
    for t in terms:
        k = normalize(t)
        if k and k not in seen:
            seen.add(k)
            unique.append(t)
    return Config(banned=unique, **kwargs)


def unhedged_prices(text: str, hedge: str) -> list[str]:
    """Prices not immediately preceded by `hedge` (e.g. 'about $3'), and money units with no value."""
    norm = normalize(text)
    mark = normalize(hedge) + " "
    errors, covered = [], set()
    for m in PRICE.finditer(norm):
        covered.update(range(m.start(), m.end()))
        if not norm[: m.start()].endswith(mark):
            errors.append(f"price '{m.group(0)}' without '{hedge}' before it")
    for m in UNIT.finditer(norm):
        if m.start() not in covered:
            errors.append(f"money unit '{m.group(0)}' without an estimated value")
    return errors


def check_text(text: str, config: Config, path: str = "<text>") -> list[Finding]:
    findings: list[Finding] = []
    rules = [(t, _term_regex(t)) for t in config.banned]
    lines = text.splitlines()
    for n, line in enumerate(lines, 1):
        norm = normalize(line)
        for term, rx in rules:
            if rx.search(norm):
                findings.append(Finding(path, n, "banned-term", f"'{term}'"))
        if config.check_dashes:
            for ch, name in DASHES.items():
                if ch in line:
                    findings.append(Finding(path, n, "dash", f"{name} (U+{ord(ch):04X}) reads as AI-written"))
        if config.price_hedge:
            for err in unhedged_prices(line, config.price_hedge):
                findings.append(Finding(path, n, "price", err))
        if config.max_line_words and len(line.split()) > config.max_line_words:
            findings.append(Finding(path, n, "length",
                                    f"{len(line.split())} words (max {config.max_line_words})"))
    # a banned phrase split across two lines ("weight" / "loss")
    whole = normalize(text)
    for term, rx in rules:
        per_line = sum(len(rx.findall(normalize(l))) for l in lines)
        if len(rx.findall(whole)) > per_line:
            findings.append(Finding(path, 0, "banned-term", f"'{term}' split across lines"))
    return findings
