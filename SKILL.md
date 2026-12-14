---
name: archival-short-films
description: Make wordless, music-driven archival short films (60-120 s) from public-domain video, stills and clean music across 11 open archives (publicfootagearchive.com, Internet Archive, NASA, Library of Congress, Europeana, Wikimedia Commons, Smithsonian, The Met, Rijksmuseum, National Gallery of Art, NYPL). Use when asked to scour archives and cut an abstract short film from a theme.
---

# Archival short films (wordless, music-driven, from open archives)

Make a 60-120 second wordless film from public-domain archival video, stills and clean music. The fun is surprise: scour many archives for a theme, find images that rhyme, and cut them into an abstract narrative that the viewer *feels* without any text. Eleven sources are verified below (all tested live; recipes are copy-paste).

## 0. Principles
- No text overlays, titles or captions by default. The picture + music carry the idea. (Credits go in the deliverable message and clips.csv, not on screen, unless asked.)
- Surprise over literalism: map the theme to 4-6 *motifs* (e.g. "time" -> clocks, hourglass, tides, trains, aging hands, moon phases) and let unrelated archives rhyme through shape, motion or gesture.
- Every film gets a deliberately different look (grade, frame treatment, pacing, music genre) from the last one. Do not recycle the previous film's look.
- Clean audio is non-negotiable (section 4). Crackly 78rpm/shellac "static" music ruins a film.
- Prefer the bundled scripts if present (scripts/search_sources.py, contact_sheet.sh, beats.py, noise_check.sh, build.py). Everything they do is also spelled out below so this skill works standalone.

## 1. Intake (ask once, in one message, then proceed; use defaults for anything unanswered)
- Theme / feeling (required). Length: default 60-120 s (aim ~100 s). Mood: default reflective, warm, a touch of wonder. Audience: default **kid-safe** if a child might watch or if unknown; only ask "kid-safe?" when it's genuinely unknown. Music taste: default clean jazz/classical/ambient that fits the mood.
- Defaults: 16:9, 1920x1080, 24 fps, no text overlays, one soundtrack, one clear ending.
- Make a work folder: `project/{raw,seg,sheets,music}`. Keep `pool.json` (candidates) and `clips.csv` (final provenance).

## 2. Source map (verified live)
| Source | Video | Audio | Stills | Key? | License handle | Notes |
|---|---|---|---|---|---|---|
| publicfootagearchive.com (PFA) | yes (576x428 previews) | no | no | none | US gov film, PD | Best for mid-century gov/stock/spy/atomic-age footage; low-res, grade+grain hides it |
| Internet Archive | yes | yes | low-res | none | `licenseurl` often missing; use PD collections (prelinger, nasa, FedFlix, musopen) | Biggest pool; verify on item page |
| NASA | yes | podcasts | yes | none | NASA media: generally PD (no endorsement/likeness) | https only; hrefs contain spaces; some audio is huge |
| Library of Congress | yes | mostly 78rpm shellac | yes | none | read `rights_advisory` per item | National Jukebox = shellac: never as music |
| Europeana | yes | yes | yes | `api2demo` demo key works (get a free key for volume) | `reusability=open` + read `rights` | Download whole files (Range fragments lack the moov atom) |
| Wikimedia Commons | yes (.ogv/.webm) | yes (.ogg) | yes | none | `LicenseShortName` (PD / CC0 / CC-BY needs credit / CC-BY-SA) | Search error arrives as HTTP 200: retry |
| Smithsonian Open Access | no | no | yes | DEMO_KEY (tiny quota); free key at api.data.gov | `media_usage:CC0` | Hit 429 quickly with DEMO_KEY |
| The Met | no | no | yes | none | isPublicDomain (CC0) | v1 search was retired (HTTP 410): use v1.1 |
| Rijksmuseum | no | no | yes (IIIF, huge) | none | open data (CC0/PD) | Linked Art: 4 hops from search to image |
| National Gallery of Art | no | no | yes (IIIF) | none | `openaccess=1` in CSV | Search via GitHub CSV (no live API) |
| NYPL | no | no | yes | API needs free token -> use the PD CSV mirror | NYPL PD list | images.nypl.org needs https; site search is bot-walled |
Stills only (Met, Rijks, NGA, SI, NYPL, most IA images) get a **Ken Burns** move (section 5). Video-capable: PFA, IA, NASA, LoC, Europeana, Commons.

## 3. Recipes (curl, tested). Always send a User-Agent; use `-L` and `--retry 2`.
Set `Q=clock` (URL-encode spaces as %20 or +).

### 3.1 publicfootagearchive.com (first-class source)
- Search JSON (all collections): `curl -s "https://publicfootagearchive.com/api/search?q=$Q"` . Restrict to a collection with `in=`: `spies`, `stock-shots`, `iron-curtain` (same as the site URLs `/search/?in=spies`). Returns an array of *shots*: `{id, caption, from, length, levels:[t,e], ...}`. `from`/`length` are seconds inside the film file; `levels` is a brightness/contrast hint (feed to build.py "levels").
- Media: `https://publicfootagearchive.com/media/<id>.mp4` (576x428 preview of that shot; `-L`). Human page: `https://publicfootagearchive.com/search/?shot=<id>` (use as the clip's source URL).
- Download: ```bash
curl -sL -o raw/pfa_<id>.mp4 "https://publicfootagearchive.com/media/<id>.mp4"
```
- Grade it (grain + levels + crop 4 px edges) and use short shots (1-4 s); the previews are small, so don't hold them long full-screen without grain.
- License: US-government films (NARA) = public domain in the US. Still run the safety pass: many shots are war, weapons, bodies, or smoking.

### 3.2 Internet Archive
```bash
# video search (PD collections or explicit PD licenseurl); change mediatype to audio / image
curl -s "https://archive.org/advancedsearch.php?q=(clock)+AND+mediatype:movies+AND+(licenseurl:*publicdomain*+OR+licenseurl:*zero*+OR+collection:(prelinger+OR+nasa+OR+FedFlix))&fl[]=identifier&fl[]=title&fl[]=licenseurl&rows=10&output=json&sort[]=downloads+desc"
# files for an item, then download the smallest mp4 (derivative) - originals can be GBs
curl -s "https://archive.org/metadata/<identifier>" | python3 -c "import sys,json;[print(f['name'],f.get('size'),f.get('length')) for f in json.load(sys.stdin)['files'] if f['name'].endswith(('.mp4','.ogv','.mp3'))]"
curl -sL -o raw/ia.mp4 "https://archive.org/download/<identifier>/<file.mp4>"
```
Gotchas: `licenseurl` is frequently absent even for PD items - open `https://archive.org/details/<identifier>` and confirm. Image items are thumbnail quality. Music: Musopen collection is Public Domain Mark (section 4).

### 3.3 NASA (no key)
```bash
curl -s "https://images-api.nasa.gov/search?q=moon&media_type=video&page_size=10"   # media_type: video|audio|image
curl -s "https://images-api.nasa.gov/asset/<nasa_id>"      # list of hrefs; pick ~medium.mp4 / ~small.mp4 / ~large.jpg / ~128k.mp3
curl -sL -o raw/nasa.mp4 "https://assets.nasa.gov/video/<id>/<id>~medium.mp4"   # replace http:// with https:// and %20 for spaces
```
Gotchas: `http://` links return "Empty reply"; some "audio" items are 80 MB podcasts. NASA content is generally PD but astronauts/logos carry non-endorsement rules - fine for art, don't imply endorsement.

### 3.4 Library of Congress (no key)
```bash
curl -s "https://www.loc.gov/search/?q=clock&fa=online-format:video&fo=json&c=10"   # also online-format:audio|image
curl -s "https://www.loc.gov/item/<id>/?fo=json"     # item JSON: .resources[].files[][] has {mimetype,url,size}; .item.rights_advisory = rights
curl -sL -o raw/loc.mp4 "<url of the video/mp4 file>"
```
Item JSON can take 10-60 s: fetch in parallel with a long timeout. Rights vary item by item - read `rights_advisory`. Audio from the National Jukebox is 78rpm shellac: not usable as film music.

### 3.5 Europeana (demo key `api2demo`)
```bash
curl -s "https://api.europeana.eu/record/v2/search.json?wskey=api2demo&query=clock&qf=TYPE:VIDEO&reusability=open&rows=10&profile=standard"   # TYPE: VIDEO|SOUND|IMAGE
# each item: .edmIsShownBy[0] = media URL, .rights[0] = license URI, .guid = page
curl -sL -o raw/eu.mp4 "<edmIsShownBy>"      # download the WHOLE file; a Range/partial mp4 has no moov atom and won't decode
```
Rights: prefer `publicdomain/mark` and `publicdomain/zero`; CC-BY needs credit; avoid `-nc`/`-nd`. Demo key is rate-limited: get a free key (pro.europeana.eu) for heavy use.

### 3.6 Wikimedia Commons (no key)
```bash
curl -s -G "https://commons.wikimedia.org/w/api.php" --data-urlencode "gsrsearch=filetype:video clock" \
  -d action=query -d generator=search -d gsrnamespace=6 -d gsrlimit=20 -d prop=imageinfo \
  --data-urlencode "iiprop=url|mime|size|extmetadata" -d iiextmetadatafilter=LicenseShortName -d format=json
```
`filetype:` values: `video`, `audio`, `bitmap`. Gotcha: when busy it answers **HTTP 200** with `{"error":{"code":"cirrussearch-too-busy-error"}}` - sleep 2-10 s and retry up to 6 times. `.ogv`/`.ogg` report mime `application/ogg`. License in `extmetadata.LicenseShortName.value` (use "Public domain", "CC0"; CC-BY needs credit). Download `imageinfo[0].url` directly; ffmpeg reads ogv/webm fine.

### 3.7 Smithsonian Open Access (stills; DEMO_KEY)
```bash
curl -s "https://api.si.edu/openaccess/api/v1.0/search?api_key=DEMO_KEY&q=clock+AND+online_media_type:Images+AND+media_usage:CC0&rows=10"
# image: .response.rows[].content.descriptiveNonRepeating.online_media.media[0].content  (ids.si.edu URL) + "&max=2400"
curl -sL -o raw/si.jpg "https://ids.si.edu/ids/deliveryService?id=<ID>&max=2400"
```
DEMO_KEY has a tiny hourly quota (HTTP 429): batch your searches or use a free api.data.gov key (`SI_API_KEY`). No video/audio.

### 3.8 The Met (stills, no key)
```bash
curl -s "https://collectionapi.metmuseum.org/public/collection/v1.1/search?q=clock&hasImages=true&isPublicDomain=true&limit=20"   # v1 /search is gone (410)
curl -s "https://collectionapi.metmuseum.org/public/collection/v1/objects/<objectID>"   # .primaryImage (full), .objectURL, .title
```

### 3.9 Rijksmuseum (stills, no key; Linked Art)
```bash
H='Accept: application/ld+json'
curl -s -H "$H" "https://data.rijksmuseum.nl/search/collection?title=clock&imageAvailable=true"      # .orderedItems[].id
curl -s -H "$H" "<object id>"                      # .shows[0].id   (VisualItem)
curl -s -H "$H" "<VisualItem id>"                  # .digitally_shown_by[0].id (DigitalObject)
curl -s -H "$H" "<DigitalObject id>"               # .access_point[0].id = IIIF image URL
curl -sL -o raw/rijks.jpg "<IIIF base>/full/2400,/0/default.jpg"                          # request a width; full is enormous
```

### 3.10 National Gallery of Art (stills; CSV open data)
```bash
curl -sL -o nga_images.csv "https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data/published_images.csv"   # ~100 MB, cache it
# filter in python: openaccess==1 and viewtype=="primary" and keywords in assistivetext; image = iiifurl + "/full/!2400,2400/0/default.jpg"
```
Page: `https://www.nga.gov/collection/art-object-page.<depictstmsobjectid>.html`. No live search API; the CSV is the key-free route.

### 3.11 NYPL (stills; PD CSV mirror)
```bash
curl -sL -o nypl_pd.csv "https://raw.githubusercontent.com/NYPL-publicdomain/data-and-utilities/master/items/pd_items_1.csv"
# filter: Resource Type == "still image" and keywords in Title/Subject Topical/Description; image id is in the "First Image" column (id=...)
curl -sL -o raw/nypl.jpg "https://images.nypl.org/index.php?id=<imageID>&t=g"      # t=g full res (can be 9000 px); t=w ~760 px. https only
```
The official API (api.repo.nypl.org) needs a free token and the site search is bot-walled, hence the CSV route.

## 4. Music (the part that makes or breaks it)
- **Clean recordings only.** Hard rule: no crackly 78rpm / shellac / early-acoustic transfers (LoC National Jukebox, most pre-1930 jazz). A user rejected one such film as "all static noise".
- Good sources: US-government military bands on Internet Archive (e.g. US Navy/Army/Air Force band recordings), the Musopen Collection on IA (Public Domain Mark; modern performances of classical works), CC0 libraries (Pixabay Music, Free Music Archive CC0, Wikimedia Commons `Category:Music` CC0/PD), and modern recordings released as CC0 (including AI-generated CC0 tracks: clean, but flag them as AI-made in the credit).
- **Verify the license on the item page** (not just a search flag). Record: title, artist, URL, license. The pre-1923-recording-is-public-domain rule is a **US-only** statement; mention that for non-US release. CC-BY needs on-screen/description credit.
- **Noise-floor check** before building: `scripts/noise_check.sh track.mp3`, or by hand:
```bash
ffmpeg -y -i track.mp3 -lavfi "showspectrumpic=s=1200x360:legend=0:scale=log" spec.png    # look at it
ffmpeg -i track.mp3 -af astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level -f null - 2>&1 | grep RMS | sort -t= -k2 -n | head   # quietest windows
```
 Method: in the quietest ~2% of frames compare 6-10 kHz to 100-1000 Hz energy. Reference: noisy 1922 78rpm transfer **+1.4 dB (reject)**; clean band recording **-13 to -22 dB (accept)**. Spectrogram of noise = a bright flat haze across all frequencies between the notes. When in doubt, listen to a 10 s quiet passage.
- Pick music **first** if the film is rhythm-driven; picture is cut to it.

## 5. Creative process
1. **Motifs per beat.** Write a 5-8 beat outline (setup, build, turn, release, end) and 3-6 search keywords per beat plus visual rhymes (circles, hands, doors, crowds, water, light).
2. **Search wide.** Run every keyword against all sources: `python3 scripts/search_sources.py "clock" --type video -n 8 -o pool.json` (video), then again with `--type image`. Aim for a 60-150 candidate pool. Download candidates with `search_sources.py download URL -o raw/x.mp4` or the curl recipes. Keep `pool.json` metadata (source, page URL, license) - it feeds clips.csv.
3. **Look before you choose.** Contact sheets, never blind picks:
```bash
scripts/contact_sheet.sh sheets raw/*.mp4 raw/*.jpg     # sheets/S00.png ... 8 files/sheet, 4 frames each, labelled
# manual: ffmpeg -i clip.mp4 -vf "fps=4/DUR,scale=240:180,tile=4x1" -frames:v 1 strip.png
```
 View every sheet. Reject anything blurry, with burned-in text/logos, unsafe, or off-theme. For long clips scrub for the best 2-4 s window (extra sheets at `ffmpeg -ss T`).
4. **Match cuts.** Prefer cuts where shape/motion/direction rhymes: clock face -> moon -> wheel; hand reaching -> hand reaching; falling -> rising. Alternate scale (wide/close), direction (left/right), still/moving.
5. **A look per film** (change it every film): pick one of `bw_punch` (high-contrast silver B&W), `sepia` (warm + vignette), `warm` (colour, gentle), or invent: tint, duotone, heavy grain, letterbox, 4:3 pillarbox, slow-mo only, flash frames. Apply the SAME grade to every shot so mixed sources feel like one film.
6. **Pacing.** Cut on beats of the music: 2-4 beats per shot on the build, 1 beat for flurries, 8+ beats on a held image at the turn/release. Slow-mo (see 6) to stretch a short clip across a beat.
7. **Ending.** End on a *musical* ending (the track's real final chord/cadence), with a held final image and a slow fade to black, not a fade-out mid-phrase.

## 6. Edit recipes (ffmpeg; all tested)
Per shot, render a normalized segment (same size/fps/codec) then concat. `W=1920 H=1080 FPS=24`.
```bash
# fit 16:9 by CROP (fills frame; y anchor 0.0 top .. 1.0 bottom keeps heads in frame)
-vf "crop=w='min(iw,ih*16/9)':h='min(ih,iw*9/16)':x='(iw-ow)/2':y='(ih-oh)*0.5',scale=1920:1080:flags=lanczos"
# or PAD (pillarbox/letterbox in black; best for 4:3 you want to keep whole)
-vf "scale=1920:1080:force_original_aspect_ratio=decrease:flags=lanczos,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black"
# strip junk film edges first: crop=iw-8:ih-8     # PFA levels hint [t,e]: lutyuv=y='clip(((val/255*B-0.5)*C+0.5)*255,16,235)' with C=1+2*e*t, B=e/C
# looks:
bw_punch: hue=s=0,curves=master='0/0 0.18/0.10 0.5/0.5 0.82/0.92 1/1',format=rgb24,colorchannelmixer=rr=0.96:gg=0.99:bb=1.04,unsharp=5:5:0.6
sepia:    hue=s=0,format=rgb24,colorchannelmixer=rr=1.0:gg=0.93:bb=0.80,vignette=PI/5,unsharp=5:5:0.4
# slow-mo to fill a beat when the usable clip is shorter than the cut (factor S>1; interpolates, no stutter):
-vf "...,minterpolate=fps=$((24*S)):mi_mode=mci:mc_mode=aobmc:me_mode=bidir,setpts=S*PTS,fps=24"
# still image -> Ken Burns (zoompan on a 2x canvas; N = frames = dur*FPS; y = vertical focus 0..1)
-vf "scale=3840:2160:force_original_aspect_ratio=increase,crop=3840:2160:(iw-ow)/2:(ih-oh)*0.5,zoompan=z='1+0.22*on/N':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*0.5':d=N:s=1920x1080:fps=24"
# segment encode (visually lossless, per-shot):  -an -c:v libx264 -crf 14 -preset fast -pix_fmt yuv420p -r 24 -frames:v N seg/003.mp4
```
Use exact frame counts (round(end_time*FPS) differences) so segments concatenate without drift. Join and finish in one pass (grain + fade + mux):
```bash
printf "file '%s'\n" $PWD/seg/*.mp4 > list.txt
ffmpeg -y -f concat -safe 0 -i list.txt -i music.wav \
  -vf "fade=t=out:st=T_END-1.6:d=1.6,tpad=stop_mode=add:stop_duration=6:color=black,noise=alls=7:allf=t+u,format=yuv420p" \
  -map 0:v -map 1:a -c:v libx264 -crf 21 -preset slow -profile:v high -c:a aac -b:a 192k -shortest -movflags +faststart film.mp4
```
**Audio edit.**
- Beat tracking: `python3 scripts/beats.py beats track.mp3 -o beats.json` (onset envelope -> tempo autocorrelation -> DP beat tracker -> +-3-beat smoothing). Cut picture on those beat times (live bands drift +-50 ms; the smoothed grid fixes it).
- Shorten/extend a track by a **splice at the beat**: jump from beat i1 to beat i2 where (i2 - i1) is a multiple of 16 (4 bars), chosen by spectral similarity: `python3 scripts/beats.py splice track.mp3 beats.json --a 60 85 --b 128 152 --end 178.6 --len 100 116`. Join with a short crossfade:
```bash
ffmpeg -y -i track.mp3 -filter_complex "[0:a]atrim=0:T1,asetpts=PTS-STARTPTS[a];[0:a]atrim=T2:END,asetpts=PTS-STARTPTS[b];[a][b]acrossfade=d=0.08:c1=tri:c2=tri[m]" -map "[m]" spliced.wav
```
 (add half the fade to each side). **Listen to the join.**
- Loudness: target about **-16 LUFS integrated, true peak <= -1 dBFS**. Measure `ffmpeg -i x.wav -af loudnorm=I=-16:TP=-1.5:print_format=json -f null -`, then apply one linear `volume=<gain>dB` (keeps dynamics) + `alimiter=limit=0.89`. Don't use single-pass loudnorm on short music (it pumps).
- End on a real musical ending: choose `--end` at the track's final cadence; fade only the last 1-1.5 s of tail.

## 7. Safety and licensing pass (before you call it done)
1. **Frame per cut**: extract the mid-frame of every shot into a sheet (`ffmpeg -ss <mid> -i seg/NNN.mp4 -frames:v 1` then `contact_sheet.sh`) and look at each one at full size.
2. **No text/watermarks**: no burned-in captions, logos, URLs, channel bugs, slates, or credits visible at any frame (check first and last 5 frames of each shot; crop/trim them out or drop the shot).
3. **Kid-safety checklist** (default on): no violence, weapons being used, war/combat, blood, injuries, bodies, nudity, smoking/drinking as the focus, or disturbing/frightening imagery; no humiliation; death/loss only gentle and symbolic (candles, autumn leaves, sunsets, waves). Gov/military archives are full of hazards: the clip must be safe on its own, not just "usually".
4. **Licensing**: every clip has a source, page URL, license (PD / CC0 / CC-BY...) in `clips.csv`; CC-BY needs credit in the deliverable; no NC/ND; recognisable private individuals in stills are fine for art, but avoid commercial implication. Music license verified (section 4). Note US-only PD claims.
5. `clips.csv` columns: order, beat, source, shot_id, page_url, media_url, license, title, source_in_s, source_out_s, slow_factor, timeline_in_s, timeline_out_s (build.py writes it from plan.json `meta`).

## 8. Build with build.py (optional shortcut)
`python3 scripts/build.py plan.json` renders segments (video + Ken Burns stills + look + levels + slow-mo), concat, grain, fade, music splice + loudnorm, mux and `clips.csv`. Plan format is at the top of build.py (shots with `src, in, dur|beats, y, levels, slow, motion, meta`; `music.file/end/splice/length/fade_out_*`; `beats` list from beats.py). Segments are cached in `work/seg` and re-rendered when their parameters change; `--force` rebuilds all.

## 9. Verification (do all, report results)
```bash
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate -of compact film.mp4   # 1920x1080, 24 fps, h264+aac, duration in range
ffmpeg -hide_banner -i film.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak"                 # about -16 LUFS (short films with fades read slightly lower), peak <= -1 dBFS
ffmpeg -y -i film.mp4 -vf "fps=1/4,scale=480:270,tile=4x4" -frames:v 1 final_sheet.png                    # look at it end to end
```
Check: duration within target; audio/video lengths equal; no black gaps; last frame is the intended end; no text in any frame; **flag the splice points** (timestamp in the result where the music was spliced, so a human can listen) and any slow-mo shots.

## 10. Deliverable (final message)
- Path to the MP4 (and `clips.csv`, plan.json). Duration, resolution.
- Music credit and license (title, artist, URL, license, any AI-generated/US-only caveat, CC-BY credit line).
- Beat outline: one line per beat with timestamps and what the viewer sees.
- Gaps and caveats: sources that failed or rate-limited, low-res clips (PFA previews), splice time(s), clips that needed manual attention.
- Offer 2-3 alternate looks/themes for the next film, since the fun is in the surprise.

## Bundled helpers (this package's scripts/)
Run from the skill folder. All need ffmpeg + python3; `beats.py` and `noise_check.sh` need numpy (`pip install -r requirements.txt`).
- `python3 scripts/search_sources.py "QUERY" [--sources ia,nasa,...] [--type video|audio|image] [-n 6] [--pd-only] -o pool.json` - queries all 11 sources in parallel into one candidate pool (title, media_url, page_url, license, pd flag). `python3 scripts/search_sources.py download URL -o raw/x.mp4` downloads (https fix for NASA). Env: EUROPEANA_KEY, SI_API_KEY, PFA_IN=spies|stock-shots|iron-curtain.
- `scripts/contact_sheet.sh OUT_DIR files...` - labelled contact sheets.
- `scripts/noise_check.sh track.mp3 [prefix]` - CLEAN / BORDERLINE / NOISY verdict + spectrogram.
- `python3 scripts/beats.py beats|splice ...` - beat grid and beat-aligned splice finder.
- `python3 scripts/build.py plan.json` - render the film + clips.csv.
