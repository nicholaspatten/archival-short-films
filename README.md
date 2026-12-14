# archival-short-films

An agent skill that makes wordless, music-driven **archival short films** (60-120 s) from public-domain video, stills and clean music. Give it a theme; it scours 11 open archives, builds a candidate pool, picks shots by contact sheet, cuts to the beat of a clean track, runs a safety/licensing pass and delivers an MP4 plus a provenance CSV.

Sources (all verified with live requests): publicfootagearchive.com, Internet Archive, NASA, Library of Congress, Europeana, Wikimedia Commons, Smithsonian Open Access, The Met, Rijksmuseum, National Gallery of Art, NYPL.

## Install
Copy this folder into your agent's skills directory:
```bash
cp -r archival-film-skill ~/.claude/skills/archival-short-films     # Claude Code (personal)
# or, per project:  .claude/skills/archival-short-films   |   .cursor/skills/archival-short-films
```
The agent reads `SKILL.md` (name + description in the frontmatter trigger it) and calls the helpers in `scripts/`.

## Requirements
- ffmpeg + ffprobe (with libx264, zoompan, minterpolate; any normal build) and python3 (3.9+)
- `pip install -r requirements.txt` (numpy; needed by `beats.py` and `noise_check.sh`)
- Internet access. Disk: a few GB of scratch for raw clips.

## API keys (all optional; defaults work)
| Source | Key | Notes |
|---|---|---|
| publicfootagearchive.com, Internet Archive, NASA, LoC, Wikimedia Commons, The Met, Rijksmuseum, NGA, NYPL | none | NGA/NYPL use GitHub CSV open-data mirrors (cached in ~/.cache/archival-film-skill). NYPL's own API needs a free token; not required here |
| Europeana | `EUROPEANA_KEY` (default demo key `api2demo`) | Demo key is rate-limited; free key at pro.europeana.eu |
| Smithsonian | `SI_API_KEY` (default `DEMO_KEY`) | DEMO_KEY has a tiny quota (HTTP 429); free key at api.data.gov/signup |
Other env: `PFA_IN=spies|stock-shots|iron-curtain` to restrict PFA, `CACHE_DIR` for the CSV cache.

## Helpers
- `scripts/search_sources.py` - one query across all sources into `pool.json`; `download` subcommand.
- `scripts/contact_sheet.sh` - labelled contact sheets for choosing shots.
- `scripts/noise_check.sh` - rejects crackly/noisy music (and writes a spectrogram).
- `scripts/beats.py` - beat grid + beat-aligned splice finder.
- `scripts/build.py` - plan.json -> graded, Ken-Burns'd, beat-cut MP4 + clips.csv with loudness-normalised audio.

Quick check: `python3 scripts/search_sources.py "clock" --type video -n 3 --sources pfa,nasa,ia`.

## Example prompt
> Use the archival-short-films skill. Theme: "time keeps moving, and that's a gift". About 90 seconds, warm and reflective, kid-safe, no text on screen, clean jazz or piano. Search every archive, show me contact sheets of your picks, then build it and give me the MP4, the clips.csv, the music credit and the beat outline.

## Licensing notes
Archive content has its own licences; the skill records source, URL and licence for every clip. Public-domain claims for pre-1923 recordings and US-government works are **US-only**. Check each item page before publishing. The code in this repo is MIT-licensed (see LICENSE).
