# TechSEO Risk Lens LibreCrawl Plugin

TechSEO Risk Lens is a dependency-free JavaScript plugin concept for LibreCrawl.

It consumes the same high-level contract used by LibreCrawl exports and plugins:

```json
{
  "urls": [],
  "links": [],
  "issues": [],
  "stats": {}
}
```

## What It Adds

- Health Score
- Indexable Rate
- HTTP Error Rate
- Top technical SEO risks
- Crawlability and indexability checks
- Duplicate title, meta description, and H1 checks
- Hreflang self-reference checks
- Structured data checks
- Slow response and large page checks
- Broken internal link detection

## Browser Usage

If LibreCrawl exposes crawl data as `data`, run:

```js
const result = window.TechSEORiskLens.run(data);
```

The result contains:

```js
{
  summary,
  findings,
  html,
  json
}
```

The `html` property can be injected into a plugin panel.

## Node Smoke Test

```bash
node -e "const p=require('./librecrawl-plugin/techseo-risk-lens.js'); console.log(p.run({urls:[{url:'https://example.com',status_code:200,title:'Home'}],links:[]}));"
```

## Relationship to the Python App

The Python app remains the scheduled monitoring and Grafana layer. This plugin is the native LibreCrawl direction:

```text
LibreCrawl live crawl data -> TechSEO Risk Lens plugin tab
LibreCrawl export data     -> Python audit layer -> Grafana
```

