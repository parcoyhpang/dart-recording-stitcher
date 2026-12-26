# Contributing

Thanks for helping out.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e . pytest ruff
pytest -q && ruff check .
```

You also need ffmpeg with the `ftr` decoder for real recordings.

## Pull requests

- Keep changes focused, and describe what you changed and how you tested it.
- Add or update tests in `tests/` for scanner, naming or ffmpeg logic.
- Never commit real court recordings or anything derived from them. Use
  `scripts/make_sample_data.sh` for test and demo data.

## Bug reports

Include steps to reproduce, expected vs actual behaviour, your OS version, Python and
ffmpeg versions (`ffmpeg -version`), and whether `ffmpeg -decoders | grep ftr` finds the decoder.
