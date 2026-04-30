/*
 * TechSEO Risk Lens for LibreCrawl
 *
 * This plugin expects LibreCrawl-style data:
 * { urls: [], links: [], issues: [], stats: {} }
 *
 * It is intentionally dependency-free so the same logic can be pasted into
 * LibreCrawl's browser plugin surface or adapted into web/static/plugins.
 */
(function () {
  const plugin = {
    id: "techseo-risk-lens",
    name: "TechSEO Risk Lens",
    version: "0.1.0",
    description: "Senior technical SEO risk scoring for LibreCrawl exports.",
    run(data) {
      const payload = normalizePayload(data || {});
      const findings = evaluate(payload);
      const summary = summarize(payload, findings);
      return {
        summary,
        findings,
        html: render(summary, findings),
        json: { summary, findings },
      };
    },
  };

  function normalizePayload(data) {
    return {
      urls: (data.urls || []).map(normalizeUrl),
      links: (data.links || []).map(normalizeLink),
      issues: data.issues || [],
      stats: data.stats || {},
    };
  }

  function normalizeUrl(page) {
    const url = page.url || "";
    return {
      ...page,
      url,
      domain: page.domain || domainFromUrl(url),
      status_code: toNumber(page.status_code),
      title: page.title || "",
      meta_description: page.meta_description || "",
      h1: page.h1 || "",
      canonical_url: page.canonical_url || "",
      robots: page.robots || "",
      lang: page.lang || "",
      response_time: toNumber(page.response_time),
      size: toNumber(page.size),
      word_count: toNumber(page.word_count),
      hreflang: page.hreflang || [],
      json_ld: page.json_ld || "",
      schema_org: page.schema_org || [],
    };
  }

  function normalizeLink(link) {
    return {
      ...link,
      source_url: link.source_url || "",
      target_url: link.target_url || "",
      target_status: toNumber(link.target_status),
      is_internal: Boolean(link.is_internal),
      placement: link.placement || "",
      anchor_text: link.anchor_text || "",
    };
  }

  function evaluate(payload) {
    const findings = [];
    const titleCounts = countBy(payload.urls, "title");
    const metaCounts = countBy(payload.urls, "meta_description");
    const h1Counts = countBy(payload.urls, "h1");

    payload.urls.forEach((page) => {
      const robots = String(page.robots || "").toLowerCase();
      if (page.status_code >= 400) {
        add(findings, "status_error", page, "error", "Crawlability", "HTTP error status", `Status code is ${page.status_code}.`, "Fix the URL, redirect target, or server response.");
      }
      if (page.status_code === 200 && !page.canonical_url) {
        add(findings, "missing_canonical", page, "warning", "Indexability", "Missing canonical URL", "The page does not declare a canonical URL.", "Add a self-referencing canonical or the intended canonical target.");
      }
      if (page.canonical_url && stripSlash(page.canonical_url) !== stripSlash(page.url)) {
        add(findings, "canonical_different", page, "warning", "Indexability", "Canonical points elsewhere", `Canonical target is ${page.canonical_url}.`, "Verify whether the page should be indexable or consolidated.");
      }
      if (robots.includes("noindex")) {
        add(findings, "noindex", page, "error", "Indexability", "Noindex present", "The robots directive includes noindex.", "Remove noindex from pages that should rank.");
      }
      if (robots.includes("nofollow")) {
        add(findings, "nofollow", page, "warning", "Crawlability", "Nofollow present", "The robots directive includes nofollow.", "Confirm whether link discovery should be blocked.");
      }
      if (page.status_code === 200 && !page.title) {
        add(findings, "missing_title", page, "error", "Content", "Missing title", "The page has no title tag.", "Add a descriptive unique title.");
      }
      if (isDuplicate(page.title, titleCounts)) {
        add(findings, "duplicate_title", page, "warning", "Duplication", "Duplicate title", "The title is shared by multiple URLs.", "Make the title unique or consolidate duplicate pages.");
      }
      if (isDuplicate(page.meta_description, metaCounts)) {
        add(findings, "duplicate_meta_description", page, "warning", "Duplication", "Duplicate meta description", "The meta description is shared by multiple URLs.", "Make the description unique or remove unnecessary duplicate pages.");
      }
      if (isDuplicate(page.h1, h1Counts)) {
        add(findings, "duplicate_h1", page, "warning", "Duplication", "Duplicate H1", "The H1 is shared by multiple URLs.", "Use page-specific H1s where pages target different intents.");
      }
      if (page.word_count !== null && page.word_count < 250) {
        add(findings, "thin_content", page, "warning", "Content", "Thin content candidate", `Word count is ${page.word_count}.`, "Review whether the page answers its target intent.");
      }
      if (page.hreflang.length && !hreflangSelfReferences(page)) {
        add(findings, "missing_hreflang_self_reference", page, "error", "International SEO", "Missing hreflang self-reference", "The hreflang group does not appear to include the current URL.", "Add a self-referencing hreflang entry and verify return tags.");
      }
      if (page.status_code === 200 && !hasStructuredData(page)) {
        add(findings, "missing_structured_data", page, "warning", "Structured Data", "Missing structured data", "No JSON-LD/schema.org markup was detected.", "Add schema.org markup appropriate to the page type.");
      }
      if (page.response_time && page.response_time > 2000) {
        add(findings, "slow_response", page, "warning", "Performance", "Slow response time", `Response time is ${Math.round(page.response_time)} ms.`, "Investigate server, CDN, caching, and rendering bottlenecks.");
      }
      if (page.size && page.size > 1000000) {
        add(findings, "large_page", page, "warning", "Performance", "Large page size", `Page size is ${page.size} bytes.`, "Review HTML weight, inlined assets, and template bloat.");
      }
    });

    payload.links.forEach((link) => {
      if (link.is_internal && link.target_status >= 400) {
        findings.push({
          rule_id: "broken_internal_link",
          url: link.source_url,
          severity: "error",
          category: "Architecture",
          title: "Broken internal link",
          detail: `Internal link points to ${link.target_url} with status ${link.target_status}.`,
          recommendation: "Update, remove, or redirect the broken target.",
          evidence: { target_url: link.target_url, target_status: link.target_status, anchor_text: link.anchor_text, placement: link.placement },
        });
      }
    });
    return findings.sort((a, b) => severityRank(a.severity) - severityRank(b.severity) || b.category.localeCompare(a.category));
  }

  function summarize(payload, findings) {
    const errors = findings.filter((item) => item.severity === "error").length;
    const warnings = findings.filter((item) => item.severity === "warning").length;
    const categories = groupCounts(findings, "category");
    const rules = groupCounts(findings, "rule_id");
    const healthScore = Math.max(0, Math.min(100, Math.round(100 - (errors * 8 + warnings * 3) / Math.max(payload.urls.length, 1))));
    const indexable = payload.urls.filter((page) => page.status_code >= 200 && page.status_code < 300 && !String(page.robots || "").toLowerCase().includes("noindex")).length;
    const httpErrors = payload.urls.filter((page) => page.status_code >= 400).length;
    return {
      totals: {
        urls: payload.urls.length,
        links: payload.links.length,
        findings: findings.length,
        errors,
        warnings,
        health_score: healthScore,
        indexable_rate: percent(indexable, payload.urls.length),
        http_error_rate: percent(httpErrors, payload.urls.length),
      },
      categories,
      rules,
    };
  }

  function render(summary, findings) {
    const topFindings = findings.slice(0, 50);
    const nonce = getNonce();
    return `
      <section class="techseo-risk-lens">
        <style nonce="${escapeHtml(nonce)}">
          .techseo-risk-lens { font-family: Inter, system-ui, sans-serif; color: #111827; padding: 16px; }
          .techseo-grid { display: grid; grid-template-columns: repeat(5, minmax(120px, 1fr)); gap: 12px; margin-bottom: 16px; }
          .techseo-card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 12px; background: #fff; }
          .techseo-label { font-size: 12px; color: #6b7280; }
          .techseo-value { font-size: 28px; font-weight: 700; margin-top: 4px; }
          .techseo-table { width: 100%; border-collapse: collapse; font-size: 13px; }
          .techseo-table th, .techseo-table td { border-bottom: 1px solid #e5e7eb; padding: 8px; text-align: left; vertical-align: top; }
          .techseo-pill { border-radius: 999px; padding: 2px 8px; font-weight: 600; }
          .techseo-error { background: #fee2e2; color: #991b1b; }
          .techseo-warning { background: #fef3c7; color: #92400e; }
        </style>
        <div class="techseo-grid">
          ${metricCard("Health", summary.totals.health_score)}
          ${metricCard("URLs", summary.totals.urls)}
          ${metricCard("Findings", summary.totals.findings)}
          ${metricCard("Indexable", `${summary.totals.indexable_rate}%`)}
          ${metricCard("HTTP Errors", `${summary.totals.http_error_rate}%`)}
        </div>
        <h2>Top Technical SEO Risks</h2>
        <table class="techseo-table">
          <thead><tr><th>Severity</th><th>Category</th><th>Rule</th><th>URL</th><th>Recommendation</th></tr></thead>
          <tbody>
            ${topFindings.map((item) => `
              <tr>
                <td><span class="techseo-pill techseo-${escapeHtml(item.severity)}">${escapeHtml(item.severity)}</span></td>
                <td>${escapeHtml(item.category)}</td>
                <td>${escapeHtml(item.rule_id)}</td>
                <td>${escapeHtml(item.url)}</td>
                <td>${escapeHtml(item.recommendation)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </section>
    `;
  }

  function metricCard(label, value) {
    return `<div class="techseo-card"><div class="techseo-label">${escapeHtml(label)}</div><div class="techseo-value">${escapeHtml(String(value))}</div></div>`;
  }

  function add(findings, ruleId, page, severity, category, title, detail, recommendation) {
    findings.push({ rule_id: ruleId, url: page.url, severity, category, title, detail, recommendation, evidence: {} });
  }

  function countBy(items, field) {
    return items.reduce((counts, item) => {
      const value = String(item[field] || "").trim();
      if (value) counts[value] = (counts[value] || 0) + 1;
      return counts;
    }, {});
  }

  function groupCounts(items, field) {
    return Object.entries(items.reduce((counts, item) => {
      const value = item[field] || "Unknown";
      counts[value] = (counts[value] || 0) + 1;
      return counts;
    }, {})).sort((a, b) => b[1] - a[1]).map(([name, count]) => ({ name, count }));
  }

  function domainFromUrl(url) {
    try {
      const host = new URL(url).hostname.toLowerCase();
      return host.startsWith("www.") ? host.slice(4) : host;
    } catch {
      return "";
    }
  }

  function toNumber(value) {
    if (value === null || value === undefined || value === "") return null;
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }

  function isDuplicate(value, counts) {
    const key = String(value || "").trim();
    return Boolean(key && counts[key] > 1);
  }

  function hasStructuredData(page) {
    if (Array.isArray(page.schema_org) && page.schema_org.length) return true;
    if (Array.isArray(page.json_ld) && page.json_ld.length) return true;
    return Boolean(String(page.json_ld || "").trim() && !String(page.json_ld).trim().startsWith("0"));
  }

  function hreflangSelfReferences(page) {
    const current = stripSlash(page.url);
    return page.hreflang.some((item) => {
      const target = typeof item === "string" ? item : item.href || item.url || item.link || "";
      return stripSlash(target) === current;
    });
  }

  function stripSlash(value) {
    return String(value || "").replace(/\/+$/, "");
  }

  function severityRank(severity) {
    return { error: 0, warning: 1, info: 2 }[severity] ?? 9;
  }

  function percent(part, total) {
    return total ? Math.round((part * 10000) / total) / 100 : 0;
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  }

  if (typeof window !== "undefined") {
    window.TechSEORiskLens = plugin;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = plugin;
  }
})();
