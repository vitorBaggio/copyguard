# copyguard

Lint short-form social media copy (Reels/TikTok scripts, captions, bios) before it goes out.

When you produce a lot of content with AI, a few mistakes keep coming back and they are expensive:
a "cures" or "burns belly fat" gets a post or an ad taken down, a price stated as a fact goes stale,
and an em dash makes the text read as AI-written. `copyguard` catches those in a CI step or a
pre-publish check, with zero dependencies.

## What it checks

| Rule | What it flags |
|---|---|
| `banned-term` | Terms from built-in packs or your own wordlists. Whole-word, case and accent insensitive, hyphen/underscore tolerant, and also catches a phrase split across two lines. |
| `dash` | Em dash and en dash (optional: `--allow-dashes`). |
| `price` | Prices not preceded by a hedge word (`--price-hedge about` wants "about $3"), and money units with no value ("a few dollars"). |
| `length` | Lines longer than N words (`--max-line-words`), handy for hooks and on-screen text. |

JSON files are walked recursively and every string is checked, so scripts stored as JSON work out of the box.

## Install

```bash
pip install git+https://github.com/vitorBaggio/copyguard
```

## Usage

```bash
copyguard caption.txt script.json -p health-claims --price-hedge about
copyguard posts/*.md -p health-claims-pt -w my_brands.txt --json
```

Exit codes: `0` clean, `1` findings, `2` usage error. Example output:

```
caption.txt:3: [banned-term] 'belly fat'
caption.txt:5: [dash] em dash (U+2014) reads as AI-written
script.json#4: [price] price '$3' without 'about' before it
3 finding(s) in 2 file(s), 24 banned terms
```

Built-in packs: `health-claims` (English) and `health-claims-pt` (Portuguese). A wordlist is one term per line, `#` starts a comment.

## As a library

```python
from copyguard import check_text, load_config

cfg = load_config(["health-claims"], price_hedge="about")
for finding in check_text("This tea burns belly fat for $2", cfg):
    print(finding)
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Background

This started as the pre-publish checker for a set of AI-generated cooking and home-tips channels,
where every script and caption had to pass before a video was rendered. It is extracted here as a
general tool. Contributions with new term packs (other languages, finance claims, platform policy terms) are welcome.

## License

MIT
