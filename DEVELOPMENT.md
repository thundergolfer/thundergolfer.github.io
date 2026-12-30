## Development Documentation

This information is only really useful for the site owner.

### Build, Test, Local-Dev

Use Ruby 3.3 or newer and Bundler. From the repository root, run

```bash
bundle install
bundle exec jekyll build
bundle exec jekyll serve
```

The local build uses Jekyll 3.10 with GitHub Flavored Markdown, pagination and sitemap generation. The theme and browser scripts need no separate build step.

### Site images

Commit optimized images directly under `images/` and link to the final filenames.
Compare encoded sizes at the same dimensions before replacing an existing file.
Use lossless WebP for diagrams and text when it saves space.

Cloudflare's `thundergolfer_webp` Bulk Redirect List preserves the 703 legacy
image URLs from the WebP migration. Each entry redirects one old URL to the
same path with a `.webp` extension and preserves the query string. Avoid reusing
those old paths. Publish and verify new images before adding redirects and
removing the originals.

### Web fonts

Cloudflare gives WOFF2 files under `/css/fonts/` a one-year browser cache lifetime.
When changing a font, give it a new filename and update both the `@font-face`
URL in `_sass/_fonts.scss` and any matching preload in `_includes/head.html`.

The homepage uses the Basic Latin and punctuation subset of [Cabin](css/fonts/Cabin-OFL.txt).
Other characters load on demand. Both upright and italic fonts retain variable weights.
To reproduce the checked-in subsets from the original Latin files with FontTools 4.69.1
and Brotli 1.2.1, run this from the repository root.

```bash
for style in normal italic; do
  base="css/fonts/cabin-$style"
  pyftsubset "$base-latin.woff2" --flavor=woff2 --layout-features='*' --no-recalc-timestamp \
    --unicodes='U+0020-007E,U+2000-206F' --output-file="$base-basic.woff2"
  pyftsubset "$base-latin.woff2" --flavor=woff2 --layout-features='*' --no-recalc-timestamp \
    --unicodes='U+0000-001F,U+007F-1FFF,U+2070-FFFF' --output-file="$base-supplement.woff2"
done
```

### Library/Anti-Library

Both scripts use the Python 3 standard library. The cover downloader also uses [cwebp](https://developers.google.com/speed/webp/download) when available. On macOS you can install it with `brew install webp`.

#### Updating Book Data

The library and anti-library pages are powered by data files:
- `_data/library.yaml` - Books you've read
- `_data/antilibrary.yaml` - Books you want to read

To update these files, run:

```bash
python3 tools/update_books_data.py
```

This script reads from `_data/goodreads_library_export.csv` and generates the library/antilibrary YAML files.

#### Book Covers

After refreshing the reading lists, fetch missing covers and commit the new files under `images/book-covers/`.

```bash
python3 tools/download_book_covers.py
```

The downloader skips ISBNs with a cached WebP or JPEG. It saves new covers as WebP when the encoder is available and the result is smaller, otherwise it keeps the JPEG. The bookshelf and annual reading posts resolve the filenames at build time via `_includes/book_cover_url.html`. If a local image fails to load, the bookshelf tries Open Library and then `/images/placeholder-book-cover.webp`.

### Site stats

The [daily workflow](.github/workflows/stats.yml) reads Cloudflare Logpush files from a **private** R2 bucket at 03:17 UTC. It writes only `history.jsonl` (daily aggregates) and `report.json` (the dashboard) to a separate public `stats-data` branch. GitHub Pages still builds from `main`. The browser fetches the report from GitHub without credentials. Until it exists, `/stats/` shows the writing archive.

#### Connect Cloudflare

1. The account-level [HTTP Requests Logpush job to R2](https://developers.cloudflare.com/logs/logpush/logpush-job/enable-destinations/r2/#custom-setup) is named `thundergolfer-stats`. If recreating it, select **Filtered logs** and set `ClientRequestHost` **equals** `thundergolfer.com` before submitting. Use a dedicated bucket, a bucket-scoped Object Read & Write key, default jurisdiction and daily folders under `http/`. Keep full sampling, exclude detected DDoS traffic and use newline-delimited JSON. Check [Logpush usage pricing](https://developers.cloudflare.com/logs/logpush/pricing/) and [R2 pricing](https://developers.cloudflare.com/r2/pricing/) before enabling exports.
2. Check the job's [HTTP request fields](https://developers.cloudflare.com/logs/logpush/logpush-job/datasets/zone/http_requests/). For a custom job, use these fields and RFC3339 timestamps.

   ```text
   EdgeStartTimestamp, RayID, ClientIP, ClientRequestHost, ClientRequestSource,
   ClientRequestMethod, ClientRequestPath, ClientRequestProtocol, ClientRequestUserAgent,
   ClientRequestReferer, EdgeColoCode, EdgeResponseStatus, EdgeResponseContentType,
   EdgeResponseBytes, CacheCacheStatus, EdgeTimeToFirstByteMs
   ```

   Keep raw logs outside the repository. Set a [14-day expiration rule](https://developers.cloudflare.com/r2/buckets/object-lifecycles/) on the log prefix to limit retention of IPs, user agents and referrers. The workflow only reads the bucket.
3. Create an [R2 Object Read only key](https://developers.cloudflare.com/r2/api/tokens/) restricted to that bucket. Use [repository secrets](https://github.com/thundergolfer/thundergolfer.github.io/settings/secrets/actions) named `CLOUDFLARE_ACCOUNT_ID`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, and `R2_SECRET_ACCESS_KEY`. Alternatively, store just those four `KEY=value` lines in a private file outside the repo and run `gh secret set --env-file ~/.config/thundergolfer/stats.env`. Set the **Actions variable** `R2_PREFIX` to `http/`, including the trailing slash.
4. Once `main` is published and logs have arrived, run **Daily site stats** from Actions or wait for the schedule. Verify that `/stats/catalog.json` lists the public URLs and `/stats/` shows the latest UTC date. The workflow needs permission to push to `stats-data`.

Logpush starts when enabled. The initial run looks for the previous seven UTC dates. If the only requests are from today, the page shows a clearly labeled partial day until tomorrow's run. This snapshot stays out of the archive. Later runs reprocess the latest saved date for late arrivals, then catch up through yesterday. To include older available logs, supply `since` (YYYY-MM-DD) on a manual run. A day without logs leaves a gap. After the first run, if yesterday has no matching requests, the job fails and retains the previous report.

#### Before Logpush

The [Cloudflare snapshot](https://github.com/thundergolfer/thundergolfer.github.io/blob/stats-data/cloudflare.json) on `stats-data` covers November 30 through December 29, 2026 (UTC). The daily workflow reads this file without modifying it. Keep it separate from `history.jsonl`, which controls the next Logpush import. No Analytics token is needed for daily updates.

The snapshot uses [sampled GraphQL data](https://developers.cloudflare.com/analytics/graphql-api/sampling/) from `httpRequestsAdaptiveGroups`, queried in six-hour windows for `clientRequestHTTPHost = thundergolfer.com` and `requestSource = eyeball`. It sums request counts, cache hits (`cacheStatus = hit`), response bytes and Cloudflare visits. Page views count GET requests with status 200, 206 or 304 to paths in the public catalog, including their directory and HTML aliases. Only the six most viewed pieces retain individual daily series.

Only page views, requests, hit rate and bytes extend the corresponding Logpush charts. A partial preview stays out of those charts. Logged dates take precedence over overlapping estimates. The visitor categories, human rankings and referrers all use Logpush alone. To reproduce locally, copy `cloudflare.json` alongside `history.jsonl` in the output directory before running the update.

#### Test locally

Use Python 3.11 or newer. The unit tests and local file reader use the standard library.

```bash
python3 -m unittest discover -s tools/stats -v
bundle exec jekyll build
python3 tools/stats/update.py --catalog _site/stats/catalog.json \
  --logs /path/to/private/logs --since 2026-01-01 --output /tmp/site-stats
```

For live R2, install the version of `boto3` pinned in the workflow, export the four settings and omit `--logs`. To preview a generated report, run the following commands from the repository root.

```bash
echo 'stats_url: /stats-report.json' > /tmp/stats-config.yml
bundle exec jekyll build --config _config.yml,/tmp/stats-config.yml
cp /tmp/site-stats/report.json _site/stats-report.json
python3 -m http.server 4000 --bind 127.0.0.1 --directory _site
```

The [catalog](stats/catalog.json) excludes hidden and redirected posts. Only known site paths, fixed referrer and bot labels, Cloudflare edge codes and aggregate numbers are retained. The map uses [Cloudflare locations](https://www.cloudflarestatus.com/), [OurAirports](https://ourairports.com/data/) coordinates and [Natural Earth land](https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/). Each entry in `_data/stats_edges.json` gives a city and its projected SVG coordinates. For Equal Earth (EPSG:8857) coordinates in metres, use `x = 450 + easting / 39000` and `y = 220 - northing / 39000`.
