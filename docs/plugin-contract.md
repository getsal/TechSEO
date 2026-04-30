# LibreCrawl Plugin Contract

TechSEO Intelligence Hub is implemented as an external audit app first, but its input and output are intentionally close to the LibreCrawl browser plugin API.

## Input Contract

The audit engine accepts a single JSON object with the same top-level collections LibreCrawl passes to plugins:

```json
{
  "urls": [],
  "links": [],
  "issues": [],
  "stats": {}
}
```

### `urls`

Each URL item should include the fields LibreCrawl already exports where available:

- `url`
- `status_code`
- `title`
- `meta_description`
- `h1`
- `canonical_url`
- `robots`
- `lang`
- `hreflang`
- `json_ld`
- `schema_org`
- `response_time`
- `size`
- `word_count`
- `depth`
- `internal_links`
- `external_links`
- `linked_from`

The Python adapter adds `domain` during normalization. A future JavaScript plugin can compute the same value in-browser.

### `links`

Each link item should include:

- `source_url`
- `target_url`
- `target_domain`
- `target_status`
- `is_internal`
- `placement`
- `anchor_text`

### `issues`

Imported LibreCrawl issues are preserved as:

- `url`
- `type`
- `category`
- `issue`
- `details`

## Output Contract

The external app exports `plugin-compatible-output.json`:

```json
{
  "input_contract": {
    "urls": [],
    "links": [],
    "issues": [],
    "stats": {}
  },
  "techseo_intelligence": {
    "summary": {},
    "findings": []
  }
}
```

Each finding has:

- `rule_id`
- `url`
- `severity`: `error`, `warning`, or `info`
- `category`
- `title`
- `detail`
- `recommendation`
- `evidence`

## Health Score

The MVP score is intentionally simple and portable:

```text
health_score = 100 - ((errors * error_weight + warnings * warning_weight) / url_count)
```

Default weights:

- error: `8`
- warning: `3`
- info: `1`

Scores are clamped to `0..100`.

## Future LibreCrawl Plugin Surface

The future `web/static/plugins/techseo-intelligence.js` tab should show:

- Health Score
- Top Issues
- Internal Link Risk
- Hreflang Alerts
- Schema Alerts

The plugin can reuse this contract by calling the JavaScript equivalent of the rule engine over LibreCrawl's live `data.urls`, `data.links`, `data.issues`, and `data.stats`.

An MVP implementation is available at:

```text
librecrawl-plugin/techseo-risk-lens.js
```
