# xkvd

xkcd-style stick-figure comics, auto-generated from my Letterboxd reviews.

## How it works

1. A Python script fetches `https://letterboxd.com/<user>/rss/`.
2. For every entry that has actual review text, it draws an original pen-and-ink SVG strip. Film and review themes guide the scene: rewatch loops, orbital detours, tangled theories, emotional baggage, and more. Your review supplies the dialogue; small illustrated asides supply a second joke.
3. Each comic becomes a Jekyll document under `_comics/`; the SVG goes in `assets/comics/`.
4. Jekyll builds the site (xkcd-style header with Prev / Random / Next / Latest / Archive).
5. A daily GitHub Action redraws the entire saved archive, fetches new reviews, and commits any changed or new strips. Renderer improvements apply to older comics too.

## Local development

```sh
# generate comics from the Letterboxd feed
python scripts/build_comics.py

# redraw the existing archive without fetching or changing IDs / URLs
python scripts/build_comics.py --redraw

# renderer and archive regression checks (stdlib only)
python -m unittest discover -s scripts -p 'test_*.py'

# build the site
bundle install
bundle exec jekyll serve
```

## Configuration

Artwork embeds the bundled [Patrick Hand](assets/fonts/OFL.txt) font so it stays
handwritten when loaded as an image. Desktop strips read across two columns;
phone versions stack the panels with full-size lettering. SVG metadata retains
the source review for lossless future redraws. The first redraw of legacy SVGs
can only recover their visible dialogue: text cut off by the old renderer is
not present in those files.

`_config.yml`:
- `letterboxd_username`: handle to fetch from `letterboxd.com/<handle>/rss/`.

## Deploy on Vercel

`vercel.json` is preconfigured with the Jekyll framework preset (`bundle exec jekyll build` → `_site`). Import the repo in Vercel and it should just work.
