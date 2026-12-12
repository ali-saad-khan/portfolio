#!/usr/bin/env python3
"""Builds the static pages (about, projects, case studies, services, contact),
sitemap.xml and per-page social images. Run: python3 scripts/make_images.py && python3 scripts/build_site.py
Pass --og to (re)render the 1200x630 social images with headless Chrome."""
import html as _html, json, os, re, shutil, subprocess, sys, tempfile
from content import *  # noqa
from blog_content import POSTS
import certs as C
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TODAY = "2026-12-13"
OLD = "2026-11-03"  # pages untouched since the November redesign keep this lastmod
PMAP = {p["slug"]: p for p in PROJECTS}
SMAP = {s["slug"]: s for s in SERVICES}
BRAND = "Saad Ali Khan"
# Real first-publish dates (from git history). dateModified for posts is TODAY, the last SEO pass.
POST_DATES = {
    "idempotent-payment-webhooks-laravel": "2026-10-13", "wallet-ledger-design-mysql-laravel": "2026-10-13",
    "laravel-rest-api-design-checklist": "2026-10-13", "fix-n-plus-one-queries-laravel": "2026-10-13",
    "how-to-hire-a-laravel-developer": "2026-10-13", "optimistic-ui-react-rollback-laravel": "2026-10-30",
    "kanban-ordering-laravel-transactions": "2026-10-30", "accessible-sortable-table-react": "2026-10-30",
    "react-api-adapters-mock-laravel": "2026-10-30", "ssrf-safe-url-fetching-php": "2026-11-25",
    "single-send-gate-automated-email": "2026-11-25", "symfony-workflow-state-machine-sla-helpdesk": "2026-11-25",
    "deploy-laravel-angular-vps-lemp-runbook": "2026-12-09",
    "youtube-data-api-traps-uploads-playlist-videos-update": "2026-12-10",
    "whatsapp-web-js-sendmessage-returns-undefined": "2026-12-11", "anonymous-auto-closing-whatsapp-polls-whatsapp-web-js": "2026-12-11",
    "keep-whatsapp-web-js-session-alive-vps": "2026-12-11",
    "whatsapp-polls-whatsapp-web-js-complete-guide": "2026-12-12",
    "qr-registration-form-nextjs-google-sheets-apps-script": "2026-12-13",
}


def e(s):
    return _html.escape(s, quote=True)


def _trim(d, limit=160):
    """Search snippets cut meta descriptions at about 160 characters; end on a word boundary instead of mid-word."""
    if len(d) <= limit:
        return d
    cut = d[:limit].rsplit(" ", 1)[0].rstrip(",;:- ")
    return cut + "."


def cover_src(cover):
    """Covers are SVG illustrations, or JPG screenshots for the Shopify showcase stores."""
    return f"/assets/images/covers/{cover}.jpg" if os.path.exists(os.path.join(ROOT, "assets", "images", "covers", cover + ".jpg")) else f"/assets/images/covers/{cover}.svg"


def h(s):
    """Escape text but keep <code> tags from the content files."""
    out = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    out = out.replace("&lt;code&gt;", "<code>").replace("&lt;/code&gt;", "</code>")
    # Internal links only (href must start with "/"), so content files can link to other pages safely.
    out = re.sub(r'&lt;a href="(/[A-Za-z0-9_\-/#.]*)"&gt;', r'<a href="\1">', out)
    return out.replace("&lt;/a&gt;", "</a>")


def plain(s):
    return re.sub(r"<[^>]+>", "", s)


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def crumbs(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + p} for i, (n, p) in enumerate(items)]}


PERSON = {"@type": "Person", "@id": SITE + "/#person", "name": BRAND, "url": SITE + "/", "jobTitle": "Full Stack Software Engineer",
          "worksFor": {"@type": "Organization", "name": "Technyx"}, "email": EMAIL,
          "address": {"@type": "PostalAddress", "addressLocality": "Karachi", "addressCountry": "PK"},
          "sameAs": [GITHUB, LINKEDIN],
          "knowsAbout": ["Laravel", "PHP", "Symfony", "MySQL", "PostgreSQL", "REST APIs", "Payment integrations", "Queues and schedulers", "SSRF-safe URL fetching", "Docker", "PHPUnit", "Pest", "WordPress", "Shopify", "Next.js", "React", "React Native", "Expo", "Mobile app development", "TypeScript", "Node.js", "Tailwind CSS", "n8n", "Workflow automation"]}

NAV = [("Home", "/"), ("About", "/about"), ("Services", "/services"), ("Projects", "/projects"), ("Shopify", "/shopify"), ("Certifications", "/certifications"), ("Blog", "/blog"), ("Contact", "/contact")]


SEO_TITLE = {
    "/blog/how-to-hire-a-laravel-developer": "How to Hire a Freelance Laravel Developer",
    "/blog/idempotent-payment-webhooks-laravel": "Idempotent Payment Webhooks in Laravel",
    "/blog/react-api-adapters-mock-laravel": "React API Adapters: Mock a Laravel Backend",
    "/blog/wallet-ledger-design-mysql-laravel": "Wallet Ledger Design in MySQL and Laravel",
    "/contact": "Hire a Full Stack Developer (React, Laravel, PHP)",
    "/projects": "Projects and Case Studies: Laravel, Symfony, React",
    "/projects/devdesk-symfony-helpdesk": "DevDesk: Symfony 7.4 Helpdesk with SLA Tracking",
    "/projects/freelance-growth-engine-laravel": "Freelance Growth Engine: Queue-Driven Laravel 13",
}


def page(path, title, desc, body, active, schema=(), og=None, robots=None, og_type="website", extra_meta=""):
    og_img = f"{SITE}/assets/images/og/{og}.png" if og else f"{SITE}/assets/images/og-image.png"
    url = SITE + path
    title = SEO_TITLE.get(path, title)
    full = f"{title} | {BRAND}" if len(title) + len(BRAND) + 3 <= 66 else title
    desc = _trim(desc)
    nav = "".join(f'<a href="{u}" class="nav-link{" active" if n == active else ""}">{n}</a>' for n, u in NAV)
    svc = "".join(f'<li><a href="/services/{s["slug"]}">{e(s["name"])}</a></li>' for s in SERVICES)
    cs = "".join(f'<li><a href="/projects/{p["slug"]}">{e(p["short"])}</a></li>' for p in PROJECTS if p["kind"] != "showcase") + '<li><a href="/shopify">Shopify storefronts</a></li>'
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{e(full)}</title>
  <meta name="description" content="{e(desc)}">
  <meta name="author" content="{BRAND}">
  <meta name="theme-color" content="#07080D">
  <link rel="canonical" href="{url}">
  <meta name="google-site-verification" content="9KDuOrVRG-VaSCaI2UogYvvNn2mkYmluYzR9lXaMEKY" />
  <meta name="robots" content="{robots or 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1'}">
  <meta property="og:locale" content="en_US">
  <link rel="alternate" hreflang="en" href="{url}">
  <link rel="alternate" hreflang="x-default" href="{url}">
  <link rel="manifest" href="/site.webmanifest">
  <link rel="alternate" type="application/rss+xml" title="Saad Ali Khan: Engineering Blog" href="/feed.xml">
  <link rel="me" href="https://github.com/ali-saad-khan">
  <link rel="me" href="https://www.linkedin.com/in/saad-ali-khan-01976124a/">
  <meta property="og:type" content="{og_type}">{extra_meta}
  <meta property="og:site_name" content="{BRAND}">
  <meta property="og:title" content="{e(full)}">
  <meta property="og:description" content="{e(desc)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{og_img}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{e(full)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image:alt" content="{e(full)}">
  <meta name="twitter:title" content="{e(full)}">
  <meta name="twitter:description" content="{e(desc)}">
  <meta name="twitter:image" content="{og_img}">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  {''.join(ld(s) for s in schema)}
  <script src="/js/theme-init.js"></script>
  <link rel="stylesheet" href="/css/style.css">
</head>
<body>
  <div class="aurora" aria-hidden="true"><span></span><span></span><span></span></div>
  <div class="scroll-progress" id="scroll-progress" aria-hidden="true"></div>
  <a class="skip-link" href="#main-content">Skip to content</a>

  <header class="navbar">
    <div class="container nav-container">
      <a href="/" class="nav-brand" aria-label="Saad Ali Khan Portfolio Home"><span class="brand-mark" aria-hidden="true">SK</span><span class="brand-name">Saad Ali Khan</span></a>
      <div class="nav-right">
        <nav class="nav-menu" id="nav-menu" aria-label="Main Navigation">{nav}</nav>
        <button id="theme-toggle" class="theme-toggle" aria-label="Toggle Light and Dark Mode">
          <svg class="icon-svg icon-moon" viewBox="0 0 24 24"><path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z"/></svg>
          <svg class="icon-svg icon-sun" viewBox="0 0 24 24"><path d="M12 7a5 5 0 100 10 5 5 0 000-10zM2 13h2a1 1 0 100-2H2a1 1 0 100 2zm18 0h2a1 1 0 100-2h-2a1 1 0 100 2zm-9 8h2a1 1 0 100-2h-2a1 1 0 100 2zm0-18h2a1 1 0 100-2h-2a1 1 0 100 2zM5.636 19.778l1.414-1.414a1 1 0 10-1.414-1.414L4.222 18.364a1 1 0 101.414 1.414zm14.142-14.142l-1.414 1.414a1 1 0 001.414 1.414l1.414-1.414a1 1 0 00-1.414-1.414zM4.222 5.636l1.414 1.414a1 1 0 001.414-1.414L5.636 4.222a1 1 0 00-1.414 1.414zm14.142 14.142l1.414-1.414a1 1 0 00-1.414-1.414l-1.414 1.414a1 1 0 001.414 1.414z"/></svg>
        </button>
        <a href="/contact" class="btn btn-primary btn-sm nav-cta">Hire Me</a>
        <button class="mobile-toggle" aria-label="Toggle Mobile Navigation" aria-expanded="false"><span></span><span></span><span></span></button>
      </div>
    </div>
  </header>

  <main id="main-content">
{body}
  </main>

  <footer class="footer">
    <div class="container">
      <div class="footer-grid">
        <div class="footer-about">
          <div class="footer-brand"><span class="brand-mark" aria-hidden="true">SK</span>Saad Ali Khan</div>
          <p>Laravel &amp; PHP engineer in Karachi, Pakistan. I build secure backends, REST APIs, payment systems and e-commerce platforms for clients worldwide.</p>
          <a href="mailto:{EMAIL}" class="footer-link">{EMAIL}</a>
        </div>
        <div><h4 class="footer-heading">Pages</h4><ul>{''.join(f'<li><a href="{u}">{n}</a></li>' for n, u in NAV)}</ul></div>
        <div><h4 class="footer-heading">Services</h4><ul>{svc}</ul></div>
        <div><h4 class="footer-heading">Case studies</h4><ul>{cs}</ul></div>
      </div>
      <div class="footer-bottom">
        <div class="copyright">&copy; <span id="current-year">2026</span> {BRAND}. All rights reserved.</div>
        <div class="footer-links">
          <a href="{GITHUB}" target="_blank" rel="noopener noreferrer" class="footer-link">GitHub</a>
          <a href="{LINKEDIN}" target="_blank" rel="noopener noreferrer" class="footer-link">LinkedIn</a>
        </div>
      </div>
    </div>
  </footer>

  <script src="/js/script.js"></script>
</body>
</html>
'''


def breadcrumb_html(items):
    parts = []
    for i, (n, p) in enumerate(items):
        parts.append(f'<span aria-current="page">{e(n)}</span>' if i == len(items) - 1 else f'<a href="{p}">{e(n)}</a>')
    return '<nav class="breadcrumb" aria-label="Breadcrumb">' + '<span class="sep">/</span>'.join(parts) + "</nav>"


def hero(items, tag, title, lead, cover=None, alt="", actions="", meta_chips=()):
    chips = "".join(f'<span class="badge badge-cyan">{e(c)}</span>' for c in meta_chips)
    art = (f'<figure class="cover-frame reveal"><img src="{cover_src(cover)}" width="1200" height="675" alt="{e(alt)}" fetchpriority="high"></figure>' if cover else "")
    return f'''    <section class="page-hero">
      <div class="container">
        {breadcrumb_html(items)}
        <div class="page-hero-grid{' no-art' if not cover else ''}">
          <div class="page-hero-text">
            <span class="section-tag">{e(tag)}</span>
            <h1 class="page-title">{e(title)}</h1>
            <p class="page-lead">{h(lead)}</p>
            {f'<div class="chip-row">{chips}</div>' if chips else ''}
            {actions}
          </div>
          {art}
        </div>
      </div>
    </section>'''


def cta(title="Have a project like this in mind?", text="Tell me what you're building. I'll reply by email with questions or a suggested approach."):
    return f'''    <section class="section cta-section">
      <div class="container">
        <div class="cta-band reveal">
          <h2>{e(title)}</h2>
          <p>{e(text)}</p>
          <div class="hero-actions" style="justify-content:center">
            <a href="/contact" class="btn btn-primary">Start a Project</a>
            <a href="mailto:{EMAIL}?subject=Project%20inquiry" class="btn btn-secondary">Email Me</a>
          </div>
        </div>
      </div>
    </section>'''


def project_card(p, size=""):
    badge = {"open": '<span class="badge badge-green">Open Source</span>', "showcase": '<span class="badge badge-green">Shopify Showcase</span>'}.get(p["kind"], '<span class="badge badge-cyan">Production · Private</span>')
    if p.get("badge"):
        badge = f'<span class="badge badge-cyan">{e(p["badge"])}</span>'
    code = p["kind"] == "open"
    npm_btn = f'<a href="{p["npm"]}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-sm">npm package</a>' if p.get("npm") else ""
    npm_btn = npm_btn or (f'<a href="{p["pypi"]}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-sm">PyPI package</a>' if p.get("pypi") else "")
    return f'''<article class="project-card media-card reveal">
  <a class="card-media" href="/projects/{p["slug"]}" tabindex="-1" aria-hidden="true"><img src="{cover_src(p["cover"])}" width="1200" height="675" loading="lazy" decoding="async" alt=""></a>
  <div class="project-top">
    <div class="project-meta"><span class="project-category">{e(p["cat"])}</span>{badge}</div>
    <h3 class="project-title"><a href="/projects/{p["slug"]}">{e(p["title"])}</a></h3>
    <p class="project-description">{h(p["lead"])}</p>
  </div>
  <div class="project-bottom">
    <a href="/projects/{p["slug"]}" class="btn btn-primary btn-sm">Read case study</a>
    {f'<a href="{p["repo"]}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-sm">View code</a>' if code else ''}
    {f'<a href="{p["store"]}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-sm">View store</a>' if p.get("store") else ''}
    {npm_btn}
    {f'<p class="store-pass">Store password: <code>{p["store_pw"]}</code></p>' if p.get("store_pw") else ''}
    {f'<a href="{p["demo"]}" class="btn btn-secondary btn-sm">{"See it live" if p.get("npm") else "Live demo"}</a>' if p.get("demo") else ''}
  </div>
</article>'''


def service_card(s):
    return f'''<article class="service-card media-card reveal">
  <a class="card-media" href="/services/{s["slug"]}" tabindex="-1" aria-hidden="true"><img src="{cover_src(s["cover"])}" width="1200" height="675" loading="lazy" decoding="async" alt=""></a>
  <h3 class="service-title"><a href="/services/{s["slug"]}">{e(s["name"])}</a></h3>
  <p class="service-description">{h(s["short"])}</p>
  <a href="/services/{s["slug"]}" class="card-link">Learn more &rarr;</a>
</article>'''


# ---------------------------------------------------------------- pages
def build_case_study(p):
    path = f"/projects/{p['slug']}"
    items = [("Home", "/"), ("Projects", "/projects"), (p["short"], path)]
    badge_text = {"open": "Open source", "showcase": "Original Shopify showcase"}.get(p["kind"], "Production work (private code)")
    badge_text = p.get("badge") or badge_text
    actions = ""
    if p["kind"] == "showcase":
        code = f'<a href="{p["store"]}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">View store</a>' if p.get("store") else ""
        pwn = f'<p class="store-pass">The store opens on a Shopify password page. Password: <code>{p["store_pw"]}</code></p>' if p.get("store_pw") else ""
        actions = f'<div class="hero-actions">{code}<a href="/shopify" class="btn btn-primary">All Shopify storefronts</a><a href="/contact" class="btn btn-secondary">Start a Project</a></div>{pwn}'
    elif p["kind"] == "open":
        demo = f'<a href="{p["demo"]}" class="btn btn-primary">{"See it in use" if p.get("npm") else "Live demo"}</a>' if p.get("demo") else ""
        npmb = f'<a href="{p["npm"]}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">View on npm</a>' if p.get("npm") else ""
        npmb = npmb or (f'<a href="{p["pypi"]}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">View on PyPI</a>' if p.get("pypi") else "")
        apkb = f'<a href="{p["apk"]}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">Download the Android APK</a>' if p.get("apk") else ""
        listb = f'<a href="{p["listing"]}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary">Listed in the MCP directory</a>' if p.get("listing") else ""
        actions = f'<div class="hero-actions">{apkb}{npmb}{demo}<a href="{p["repo"]}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">View code on GitHub</a>{listb}<a href="/contact" class="btn btn-secondary">Start a Project</a></div>'
    else:
        actions = '<div class="hero-actions"><a href="/contact" class="btn btn-primary">Start a Project</a><a href="/projects" class="btn btn-secondary">All case studies</a></div>'
    facts = "".join(f'<div class="stat-card"><div class="stat-number" style="font-size:1.6rem">{e(a)}</div><div class="stat-label">{e(b)}</div></div>' for a, b in p["facts"])
    approach = "".join(f'<li class="approach-item"><span class="approach-num">{i+1:02d}</span><div><h3>{e(a)}</h3><p>{h(b)}</p></div></li>' for i, (a, b) in enumerate(p["approach"]))
    did = "".join(f"<li>{h(x)}</li>" for x in p["did"])
    proves = "".join(f"<li>{h(x)}</li>" for x in p["proves"])
    tradeoffs = ""
    if p.get("tradeoffs"):
        tradeoffs = '<h2>Deliberate trade-offs</h2><ul class="check-list">' + "".join(f"<li>{h(x)}</li>" for x in p["tradeoffs"]) + "</ul>"
    note = f'<div class="callout">{h(p["note"])}</div>' if p.get("note") else ""
    stack = "".join(f'<span class="project-tag">{e(x)}</span>' for x in p["stack"])
    rel = "".join(project_card(PMAP[r]) for r in p["related"][:2])
    svcs = "".join(f'<li><a href="/services/{s}">{e(SMAP[s]["name"])}</a></li>' for s in p["services"])
    media = ""
    if p.get("media"):
        media = '<section class="section tight"><div class="container"><div class="media-pair reveal" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(' + str(220 if len(p["media"]) >= 4 else 300) + 'px,1fr));gap:1.5rem">' + "".join(
            f'<figure style="margin:0"><img src="{e(src)}" alt="{e(alt)}" loading="lazy" decoding="async" style="width:100%;height:auto;border:1px solid var(--border);border-radius:var(--radius-md)"><figcaption class="section-subtitle" style="margin-top:.6rem;font-size:.9rem">{e(cap)}</figcaption></figure>' for src, alt, cap in p["media"]) + "</div></div></section>"
    body = hero(items, "// CASE STUDY", p["title"], p["lead"], p["cover"], f"Illustration of the {p['short']} project", actions, [badge_text, p["cat"].split(" / ")[0]])
    body += f'''
    <section class="section tight">
      <div class="container">
        <div class="fact-grid reveal">{facts}</div>
      </div>
    </section>
    {media}
    <section class="section tight">
      <div class="container article-grid">
        <article class="prose">
          <h2>The challenge</h2>
          {''.join(f"<p>{h(x)}</p>" for x in p["challenge"])}
          <h2>How I approached it</h2>
          <ol class="approach-list">{approach}</ol>
          {tradeoffs}
          <h2>What I built</h2>
          <ul class="check-list">{did}</ul>
          {note}
          <h2>What this project demonstrates</h2>
          <ul class="check-list">{proves}</ul>
        </article>
        <aside class="side-card-wrap">
          <div class="side-card"><h3>Tech stack</h3><div class="project-tags">{stack}</div></div>
          <div class="side-card"><h3>Related services</h3><ul class="link-list">{svcs}</ul></div>
          <div class="side-card side-cta"><h3>Need something similar?</h3><p>I take on freelance and contract projects.</p><a href="/contact" class="btn btn-primary btn-sm">Get in touch</a></div>
        </aside>
      </div>
    </section>
    <section class="section section-alt">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// MORE WORK</span><h2 class="section-title">Related case studies</h2></div>
        <div class="projects-grid">{rel}</div>
      </div>
    </section>
{cta()}'''
    schema = [crumbs(items),
              {"@context": "https://schema.org", "@type": "Article", "headline": p["title"], "description": p["meta"],
               "image": f"{SITE}/assets/images/og/{p['slug']}.png", "author": PERSON, "datePublished": TODAY, "dateModified": TODAY,
               "mainEntityOfPage": SITE + path, "publisher": PERSON}]
    if p["kind"] == "open" or (p["kind"] == "showcase" and SHOWROOM_REPO_LIVE):
        schema.append({"@context": "https://schema.org", "@type": "SoftwareSourceCode", "name": p["short"], "codeRepository": p["repo"],
                       "author": PERSON, "description": p["lead"], "programmingLanguage": p["stack"][0], "url": SITE + path})
    return path, page(path, p["title"], p["meta"], body, "Projects", schema, og=p["slug"])


def build_service(s):
    path = f"/services/{s['slug']}"
    items = [("Home", "/"), ("Services", "/services"), (s["name"], path)]
    body = hero(items, "// SERVICE", s["title"], s["lead"], s["cover"], f"Illustration for {s['name']}",
                '<div class="hero-actions"><a href="/contact" class="btn btn-primary">Get a Quote</a><a href="/projects" class="btn btn-secondary">See my work</a></div>')
    pts = "".join(f"<li>{h(x)}</li>" for x in s["points"])
    cases = "".join(project_card(PMAP[c]) for c in s["cases"][:2])
    faqs = "".join(f'<details class="faq-item"><summary>{e(q)}</summary><p>{h(a)}</p></details>' for q, a in s["faqs"])
    others = "".join(f'<li><a href="/services/{o["slug"]}">{e(o["name"])}</a></li>' for o in SERVICES if o["slug"] != s["slug"])
    body += f'''
    <section class="section tight">
      <div class="container article-grid">
        <article class="prose">
          {''.join(f"<p>{h(x)}</p>" for x in s["body"])}
          <h2>What you get</h2>
          <ul class="check-list">{pts}</ul>
          <h2>Frequently asked questions</h2>
          <div class="faq">{faqs}</div>
        </article>
        <aside class="side-card-wrap">
          <div class="side-card side-cta"><h3>Let's talk about your project</h3><p>Freelance and contract work, remote and worldwide. Based in Karachi, Pakistan.</p><a href="/contact" class="btn btn-primary btn-sm">Start a Project</a></div>
          <div class="side-card"><h3>Other services</h3><ul class="link-list">{others}</ul></div>
        </aside>
      </div>
    </section>
    <section class="section section-alt">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// PROOF</span><h2 class="section-title">Related case studies</h2><p class="section-subtitle">Real projects behind this service.</p></div>
        <div class="projects-grid">{cases}</div>
      </div>
    </section>
{cta("Ready to get started?", "Send a short description of what you need and I'll reply by email.")}'''
    schema = [crumbs(items),
              {"@context": "https://schema.org", "@type": "Service", "name": s["name"], "description": s["meta"], "url": SITE + path,
               "serviceType": s["name"], "areaServed": "Worldwide", "provider": {"@type": "ProfessionalService", "name": BRAND, "url": SITE + "/", "email": EMAIL}},
              {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                  {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in s["faqs"]]}]
    return path, page(path, s["title"], s["meta"], body, "Services", schema, og=s["slug"])


def build_projects_index():
    path = "/projects"
    items = [("Home", "/"), ("Projects", path)]
    TOOLS = ["mcp-ship-check-mcp-server", "yt-preflight-youtube-upload-linter", "quote-vetter-mcp-server", "versereel-poem-video-toolkit", "oauth-token-doctor-claude-skill"]
    by_slug = {p["slug"]: p for p in PROJECTS}
    tools = "".join(project_card(by_slug[t]) for t in TOOLS if t in by_slug)
    openp = "".join(project_card(p) for p in PROJECTS if p["kind"] == "open" and p["slug"] not in TOOLS)
    priv = "".join(project_card(p) for p in PROJECTS if p["kind"] not in ("open", "showcase"))
    shop = "".join(project_card(p) for p in PROJECTS if p["kind"] == "showcase")
    body = hero(items, "// PROJECTS & CASE STUDIES", "Full Stack Case Studies: React, Laravel & E-commerce",
                "Five free MCP servers and Claude Code skills on PyPI and GitHub, open-source builds you can read line by line (React, Next.js, Laravel and n8n), five original Shopify storefronts, and production work delivered at Technyx. Each case study explains the problem, the decisions and the result.",
                None)
    body += f'''
    <section class="section tight">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// MCP SERVERS &amp; CLAUDE SKILLS</span><h2 class="section-title">Free tools for AI developers and creators</h2><p class="section-subtitle">Five MIT-licensed tools I built and ship on PyPI: a checker for MCP servers, a YouTube upload linter, a quote and public-domain vetter, a poem-video generator and a Google OAuth fixer. Each has tests, CI and a case study, and I fixed the bugs that testing them on real data exposed. <a href="https://github.com/ali-saad-khan">See them on GitHub</a>.</p></div>
        <div class="projects-grid">{tools}</div>
      </div>
    </section>
    <section class="section section-alt">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// OPEN SOURCE</span><h2 class="section-title">Code you can audit</h2><p class="section-subtitle">Public repositories with tests and architecture docs.</p></div>
        <div class="projects-grid">{openp}</div>
      </div>
    </section>
    <section class="section section-alt">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// SHOPIFY SHOWROOM</span><h2 class="section-title">Five original Shopify storefronts</h2><p class="section-subtitle">Custom themes with demo brands and generated artwork. <a href="/shopify">See the showroom</a>.</p></div>
        <div class="projects-grid">{shop}</div>
      </div>
    </section>
    <section class="section">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// PRODUCTION WORK</span><h2 class="section-title">Delivered at Technyx</h2><p class="section-subtitle">Client and employer code is private, so these case studies describe the problem and approach without exposing anything confidential.</p></div>
        <div class="projects-grid">{priv}</div>
      </div>
    </section>
{cta()}'''
    schema = [crumbs(items),
              {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Projects and case studies", "url": SITE + path,
               "mainEntity": {"@type": "ItemList", "itemListElement": [
                   {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/projects/{p['slug']}", "name": p["title"]} for i, p in enumerate(PROJECTS)]}}]
    return path, page(path, "Full Stack Case Studies: React, Next.js & Laravel",
                      "Full stack case studies: a React and TypeScript dashboard, a Next.js store, an open-source Laravel wallet ledger API, WordPress, Shopify and payment integrations.",
                      body, "Projects", schema, og="projects")


def build_shopify():
    path = "/shopify"
    items = [("Home", "/"), ("Shopify", path)]
    shop = [p for p in PROJECTS if p["kind"] == "showcase"]
    cards = "".join(project_card(p) for p in shop)
    rows = "".join(f'''<li class="approach-item"><span class="approach-num">{i+1:02d}</span><div><h3>{e(p["short"])}</h3><p>{h(p["lead"])}</p></div></li>''' for i, p in enumerate(shop))
    body = hero(items, "// SHOPIFY STOREFRONTS", "Custom Shopify Themes: Five Original Storefronts",
                "A showroom of five bespoke stores I built end to end: design system, custom Liquid sections, interactive components, product data and imagery. Each is a different brand and a different art direction, built on the same reusable theme architecture.",
                None, "", '<div class="hero-actions"><a href="/contact" class="btn btn-primary">Start a Shopify project</a><a href="/projects/shopify-store-customization" class="btn btn-secondary">Production Shopify work</a></div>', ["Online Store 2.0", "Liquid", "No apps"])
    body += f'''
    <section class="section tight">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// THE SHOWROOM</span><h2 class="section-title">Pick a brand, see the build</h2><p class="section-subtitle">Click through for the full case study of each storefront.</p></div>
        <div class="projects-grid">{cards}</div>
      </div>
    </section>
    <section class="section section-alt">
      <div class="container article-grid">
        <article class="prose">
          <h2>What these stores demonstrate</h2>
          <ol class="approach-list">{rows}</ol>
          <h2>How they are built</h2>
          <ul class="check-list">
            <li>Online Store 2.0 JSON templates with schema-driven sections, so everything is editable in the theme editor.</li>
            <li>Vanilla JavaScript and the AJAX Cart API instead of apps, including multi-item cart builders and quick-add.</li>
            <li>Products, variants, collections, menus and content created by repeatable Admin GraphQL scripts.</li>
            <li>Original artwork generated procedurally in Python, so there are no licensing issues.</li>
            <li>Checked with theme-check and deployed with Shopify CLI.</li>
          </ul>
          <div class="callout">These are original demo brands with sample content, not client work. The storefronts run on Shopify development stores. Shopify protects development stores with a storefront password, so each card shows the password to enter after you click View store. I am happy to walk through one on a call.</div>
        </article>
        <aside class="side-card-wrap">
          <div class="side-card side-cta"><h3>Need a store like this?</h3><p>Custom themes, migrations and storefront features for Shopify merchants.</p><a href="/contact" class="btn btn-primary btn-sm">Get in touch</a></div>
          <div class="side-card"><h3>Related services</h3><ul class="link-list"><li><a href="/services/ecommerce-development">{e(SMAP["ecommerce-development"]["name"])}</a></li><li><a href="/services/frontend-development">{e(SMAP["frontend-development"]["name"])}</a></li></ul></div>
        </aside>
      </div>
    </section>
{cta("Want a storefront with this level of polish?", "Tell me about your brand and your catalogue. I will reply by email with questions or a suggested approach.")}'''
    schema = [crumbs(items),
              {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Shopify storefronts", "url": SITE + path,
               "mainEntity": {"@type": "ItemList", "itemListElement": [
                   {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/projects/{p['slug']}", "name": p["title"]} for i, p in enumerate(shop)]}}]
    return path, page(path, "Custom Shopify Theme Development: Showroom of Five Storefronts",
                      "A showroom of five original custom Shopify storefronts with bespoke Liquid sections, interactive components, Cart API features and repeatable Admin API setup.",
                      body, "Shopify", schema, og="shopify")


def cert_card(c, eager=False):
    w, hgt = Image.open(os.path.join(ROOT, "assets", "images", "certificates", c["slug"] + ".webp")).size
    meta = [c["issued"]] + ([f'{c["lessons"]} lessons · final exam passed'] if c["lessons"] else [])
    cid = f'<div class="cert-id">Credential ID <code>{c["cid"]}</code></div>' if c["cid"] else ""
    badge = "badge-green" if c["issuer"] == "n8n Academy" else "badge-accent"
    chips = "".join(f'<span class="project-tag">{e(x)}</span>' for x in c["skills"])
    alt = f'{c["title"]} certificate of completion from {c["issuer"]} awarded to Saad Ali Khan'
    return f'''<article class="cert-card cert-card-img reveal" id="{c["slug"]}">
  <a class="cert-thumb" href="{c["url"]}" target="_blank" rel="noopener noreferrer" aria-label="Verify {e(c["title"])} certificate on {e(c["issuer"])}"><img src="/assets/images/certificates/{c["slug"]}.webp" width="{w}" height="{hgt}" {"" if eager else 'loading="lazy" '}decoding="async" alt="{e(alt)}"></a>
  <div class="cert-body">
    <span class="badge {badge}">{e(c["issuer"])}</span>
    <h3>{e(c["title"])}</h3>
    <p>{e(c["desc"])}</p>
    <div class="project-tags">{chips}</div>
    <div class="cert-meta"><span>{e(" · ".join(meta))}</span><a href="{c["url"]}" target="_blank" rel="noopener noreferrer">Verify certificate &rarr;</a></div>
    {cid}
  </div>
</article>'''


def cert_ld(c):
    return {"@type": "EducationalOccupationalCredential", "name": c["title"], "description": c["desc"], "credentialCategory": "certificate",
            "url": c["url"], "image": f'{SITE}/assets/images/certificates/{c["slug"]}.webp',
            "recognizedBy": {"@type": "Organization", "name": c["issuer"]},
            "about": ", ".join(c["skills"]), "dateCreated": "2026-11-03" if c["issuer"] != "n8n Academy" else "2026-10-29"}


def build_certifications():
    path = "/certifications"
    items = [("Home", "/"), ("Certifications", path)]
    body = hero(items, "// CERTIFICATIONS", f"{C.TOTAL} Verified Certifications: AI Agents, Claude Code, RAG & n8n",
                f"{C.TOTAL} certificates with public verification links: AI agents in Python and TypeScript, Claude Code, MCP, RAG with vector databases, prompt and context engineering, AI security and n8n workflow automation. I use them to build AI features into full stack Laravel, React and Next.js products.",
                None, actions='<div class="hero-actions"><a href="/contact" class="btn btn-primary">Hire me for AI features</a><a href="/projects" class="btn btn-secondary">See case studies</a></div>',
                meta_chips=[f"{C.TOTAL} certificates", f"{C.LESSONS}+ lessons", "Issued 2026", "Verifiable online"])
    nav = "".join(f'<a href="#{k}" class="chip-link">{e(n)}</a>' for k, n, _ in C.CATEGORIES)
    body += f'''
    <section class="section tight">
      <div class="container">
        <nav class="cert-jump" aria-label="Certification categories">{nav}</nav>
      </div>
    </section>'''
    first = True
    for i, (k, name, blurb) in enumerate(C.CATEGORIES):
        cs = [c for c in C.CERTS if c["cat"] == k]
        cards = "".join(cert_card(c, eager=(first and j < 2)) for j, c in enumerate(cs))
        first = False
        body += f'''
    <section class="section{' section-alt' if i % 2 else ' tight'}" id="{k}">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// {len(cs)} CERTIFICATE{"S" if len(cs) != 1 else ""}</span><h2 class="section-title">{e(name)}</h2><p class="section-subtitle">{e(blurb)}</p></div>
        <div class="cert-grid">{cards}</div>
      </div>
    </section>'''
    body += f'''
    <section class="section tight">
      <div class="container article-grid">
        <article class="prose">
          <h2>Why these certifications matter for your project</h2>
          <p>Learning is part of the job. These certificates show I keep my skills current in the tools that are changing how software gets built. They complement three years of shipping Laravel, PHP and React in production, and six open-source projects with tests you can read.</p>
          <ul class="check-list">
            <li><strong>AI features that ship:</strong> RAG search, agents and MCP integrations added to existing Laravel or Next.js products.</li>
            <li><strong>Faster, safer delivery:</strong> Claude Code, spec-driven development and AI code review used inside a disciplined engineering process.</li>
            <li><strong>Automation:</strong> n8n workflows with authentication, retries and error handling instead of fragile happy paths.</li>
            <li><strong>Responsible AI:</strong> data privacy, hallucination checks and security awareness built in from the start.</li>
          </ul>
          <p>Certificates show learning, not client delivery. For proof of shipped work, read the <a href="/projects">case studies</a> and public repositories. Every certificate above links to its public verification page, so you can confirm it yourself.</p>
        </article>
        <aside class="side-card-wrap">
          <div class="side-card"><h3>At a glance</h3><ul class="link-list plain"><li><strong>{C.TOTAL}</strong> verified certificates</li><li><strong>{C.FA_COUNT}</strong> from FreeAcademy.ai</li><li><strong>4</strong> from n8n Academy</li><li><strong>{C.LESSONS}+</strong> lessons completed</li></ul></div>
          <div class="side-card"><h3>Related</h3><ul class="link-list"><li><a href="/about">About Saad</a></li><li><a href="/services/workflow-automation">Workflow automation service</a></li><li><a href="/projects/n8n-automation-showcase">n8n showcase project</a></li><li><a href="/services/laravel-development">Laravel development</a></li></ul></div>
        </aside>
      </div>
    </section>
{cta("Need AI or automation in your product?", "Tell me what you want to build. I'll reply by email with questions or a suggested approach.")}'''
    schema = [crumbs(items),
              {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"Certifications of Saad Ali Khan ({C.TOTAL})", "url": SITE + path,
               "about": PERSON, "mainEntity": {"@type": "ItemList", "numberOfItems": C.TOTAL, "itemListElement": [
                   {"@type": "ListItem", "position": i + 1, "item": cert_ld(c)} for i, c in enumerate(C.CERTS)]}}]
    return path, page(path, f"{C.TOTAL} AI, Claude Code & n8n Certifications",
                      f"{C.TOTAL} verified certifications: AI agents (Python, TypeScript), Claude Code, MCP, RAG, vector databases, prompt engineering, AI security and n8n automation, each with a public verification link.",
                      body, "Certifications", schema, og="certifications")


def build_services_index():
    path = "/services"
    items = [("Home", "/"), ("Services", path)]
    body = hero(items, "// SERVICES", "Full Stack Development Services: React, Laravel & APIs",
                "End-to-end engineering for businesses that need software to stay correct: React and Next.js front ends, Laravel applications, REST APIs, payment integrations, database work, WordPress and e-commerce.", None)
    body += f'''
    <section class="section tight">
      <div class="container">
        <div class="services-grid">{''.join(service_card(s) for s in SERVICES)}</div>
      </div>
    </section>
    <section class="section section-alt">
      <div class="container">
        <div class="section-header reveal"><span class="section-tag">// PROCESS</span><h2 class="section-title">How a project runs</h2></div>
        <div class="approach-steps reveal">
          <div class="step-card"><span class="step-number">01</span><h3 class="step-title">Understand</h3><p class="step-description">Requirements, existing systems, data flows and constraints before any code.</p></div>
          <div class="step-card"><span class="step-number">02</span><h3 class="step-title">Design</h3><p class="step-description">Schemas, API payloads, relationships and system architecture.</p></div>
          <div class="step-card"><span class="step-number">03</span><h3 class="step-title">Build</h3><p class="step-description">Clean, readable, maintainable backend logic and responsive frontend.</p></div>
          <div class="step-card"><span class="step-number">04</span><h3 class="step-title">Test</h3><p class="step-description">Edge cases, database constraints, input validation and end-to-end flows.</p></div>
          <div class="step-card"><span class="step-number">05</span><h3 class="step-title">Deploy &amp; Maintain</h3><p class="step-description">Production deployment, server configuration, monitoring and root-cause debugging.</p></div>
        </div>
      </div>
    </section>
{cta()}'''
    schema = [crumbs(items), {"@context": "https://schema.org", "@type": "ProfessionalService", "name": BRAND, "url": SITE + "/", "email": EMAIL,
              "areaServed": "Worldwide", "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Development services", "itemListElement": [
                  {"@type": "Offer", "itemOffered": {"@type": "Service", "name": s["name"], "url": f"{SITE}/services/{s['slug']}"}} for s in SERVICES]}}]
    return path, page(path, "Full Stack Development Services: React, Laravel & APIs",
                      "Freelance full stack developer services: React and Next.js front ends, Laravel and PHP back ends, REST APIs, payment gateway integration, MySQL, WordPress, Shopify and n8n automation.",
                      body, "Services", schema, og="services")


def build_about():
    path = "/about"
    items = [("Home", "/"), ("About", path)]
    body = hero(items, "// ABOUT ME", "Saad Ali Khan: Full Stack Engineer in Karachi",
                "I build the whole product: React and Next.js interfaces on top of secure Laravel APIs, payment flows and wallet systems that stay correct under load. Software Engineer at Technyx, available for freelance and contract projects.",
                "about", "Illustration with the initials SK, stack tags and a developer profile",
                '<div class="hero-actions"><a href="/contact" class="btn btn-primary">Work With Me</a><a href="/projects" class="btn btn-secondary">See case studies</a></div>',
                ["Karachi, Pakistan", "Remote · worldwide"])
    certs = (f'<h2>Certifications</h2><p>I keep learning in public. I hold <strong>{C.TOTAL} verified certificates</strong>: {C.FA_COUNT} from <strong>FreeAcademy.ai</strong> (AI agents, Claude Code, MCP, RAG, vector databases, prompt and context engineering, AI security) and four from <strong>n8n Academy</strong> (workflow automation and API integrations). Every certificate has a public verification link.</p><ul class="check-list">'
             + "".join(f'<li><strong>{e(t)}</strong>: {e(d)}</li>' for _, t, d in C.CATEGORIES)
             + '</ul><p><a href="/certifications">See all %d certifications with verification links &rarr;</a></p>' % C.TOTAL)
    body += f'''
    <section class="section tight">
      <div class="container article-grid">
        <article class="prose">
          <h2>Who I am</h2>
          <p>I'm a <strong>Software Engineer at Technyx</strong> in Karachi, working across the full stack: React, Next.js and TypeScript on the front end, and PHP, Laravel and MySQL on the back end. I enjoy building practical software that solves real business requirements rather than over-engineering simple problems.</p>
          <p><strong>I'm a full stack developer with a backend core.</strong> On the front end I build responsive, accessible interfaces with React, TypeScript and Tailwind CSS, as in my <a href="/projects/pulseboard-react-dashboard">Pulseboard dashboard</a>. On the back end I work extensively with PHP and the Laravel framework, modeling relational database schemas, engineering RESTful APIs and implementing business logic for applications with complex user flows, subscription plans, wallets and delivery operations.</p>
          <h2>What I work on day to day</h2>
          <p>Beyond custom web applications, I maintain enterprise <strong>WordPress installations</strong> (ACF, Elementor, Custom Post Types) and customize <strong>Shopify</strong> stores. I'm comfortable on Linux servers (Apache, Nginx, PHP-FPM, Caddy), managing deployments and troubleshooting production bugs under pressure.</p>
          <h2>How I think about software</h2>
          <p>I treat development as a full lifecycle: understand the business requirement, plan the database relationships, build clean backend and frontend code, validate data integrity, deploy securely and debug root causes instead of symptoms.</p>
          <blockquote class="pull-quote">"Good software isn't just code that works. It's code that remains understandable, testable and maintainable when the requirements change."</blockquote>
          <ul class="check-list">
            <li>Keep business logic explicit and centralized.</li>
            <li>Protect data integrity with database constraints and transactions.</li>
            <li>Validate all user and API inputs strictly.</li>
            <li>Handle boundary cases and unexpected failures gracefully.</li>
            <li>Understand the database execution plan, not just the ORM syntax.</li>
            <li>Keep production systems reliable, fast and secure.</li>
          </ul>
          <h2>Experience</h2>
          <p><strong>Software Engineer, Technyx (Karachi, Pakistan), January 2024 to present</strong> (joined as a Software Engineer Intern in August 2023). Developing and maintaining Laravel and PHP backends for production applications; designing MySQL schemas including user accounts, meal plans and transactional ledgers; building REST APIs for web, mobile and external integrations; integrating payment gateways with request signing and webhook verification; restructuring a 800+ page WordPress site; customizing Shopify themes; and troubleshooting production servers.</p>
          {certs}<h2>Don't take my word for it</h2>
          <p>Most of my projects are public with tests and docs, and several have live demos: <a href="/projects/fincore-wallet-ledger-api">FinCore</a> (Laravel ledger API), <a href="/projects/devdesk-symfony-helpdesk">DevDesk</a> (Symfony helpdesk), <a href="/projects/my-store-ecommerce-platform">my-store</a> (Next.js store), <a href="/projects/taskflow-laravel-react-app">TaskFlow</a> (Laravel + React), <a href="/projects/pulseboard-react-dashboard">Pulseboard</a> (React dashboard), <a href="/projects/launchpad-nextjs-saas">Launchpad</a> (Next.js SaaS) and the <a href="/projects/n8n-automation-showcase">n8n workflows</a>. My largest project, the <a href="/projects/freelance-growth-engine-laravel">Freelance Growth Engine</a>, is private but documented in a case study and two articles on its scanner and send gate. Read the code before you decide to hire me.</p>
        </article>
        <aside class="side-card-wrap">
          <div class="side-card"><h3>At a glance</h3>
            <ul class="link-list plain"><li><strong>3+</strong> years professional experience</li><li><strong>800+</strong> WordPress pages restructured</li><li><strong>150+</strong> automated tests in public projects</li><li><strong>{len([q for q in PROJECTS if q["kind"] == "open"])}</strong> open-source case studies</li><li><strong>610</strong> tests in my largest project</li><li><strong>{C.TOTAL}</strong> verified certificates</li></ul></div>
          <div class="side-card"><h3>Core stack</h3><div class="project-tags">{''.join(f'<span class="project-tag">{x}</span>' for x in ["React", "Next.js", "React Native", "Expo", "TypeScript", "Tailwind CSS", "PHP", "Laravel", "Symfony", "MySQL", "REST APIs", "PostgreSQL", "Docker", "Node.js", "n8n", "WordPress", "Shopify", "Linux", "Nginx"])}</div></div>
          <div class="side-card"><h3>Services</h3><ul class="link-list">{''.join(f'<li><a href="/services/{s["slug"]}">{e(s["name"])}</a></li>' for s in SERVICES)}</ul></div>
          <div class="side-card side-cta"><h3>Let's work together</h3><p>Freelance and contract projects, remote.</p><a href="/contact" class="btn btn-primary btn-sm">Contact me</a></div>
        </aside>
      </div>
    </section>
{cta("Want a backend you can trust?")}'''
    schema = [crumbs(items), {"@context": "https://schema.org", "@type": "ProfilePage", "url": SITE + path, "name": "About Saad Ali Khan", "mainEntity": PERSON}]
    return path, page(path, "About Saad Ali Khan: Full Stack Engineer",
                      "Saad Ali Khan is a full stack Software Engineer at Technyx in Karachi: React, Next.js and TypeScript on the front end, Laravel, PHP and MySQL on the back end. Available for freelance projects.",
                      body, "About", schema, og="about")


def build_contact():
    path = "/contact"
    items = [("Home", "/"), ("Contact", path)]
    body = hero(items, "// CONTACT", "Hire a Full Stack Developer (React, Laravel & PHP)",
                "Tell me about your project: what you're building, the problem you're stuck on, and any deadlines. I reply by email, usually with questions or a suggested approach.", None)
    body += f'''
    <section class="section tight">
      <div class="container">
        <div class="contact-grid">
          <div class="contact-info reveal">
            <div class="contact-card"><div class="contact-icon"><svg class="icon-svg" viewBox="0 0 24 24"><path d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg></div><div class="contact-details"><span class="contact-label">Direct Email</span> <a class="contact-value" href="mailto:{EMAIL}">{EMAIL}</a></div></div>
            <div class="contact-card"><div class="contact-icon"><svg class="icon-svg" viewBox="0 0 24 24"><path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z"/></svg></div><div class="contact-details"><span class="contact-label">GitHub Profile</span> <a class="contact-value" href="{GITHUB}" target="_blank" rel="noopener noreferrer">Saad Ali Khan</a></div></div>
            <div class="contact-card"><div class="contact-icon"><svg class="icon-svg" viewBox="0 0 24 24"><path d="M19 3a2 2 0 012 2v14a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h14m-.5 15.5v-5.3a3.26 3.26 0 00-3.26-3.26c-.85 0-1.84.52-2.28 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 011.4 1.4v4.93h2.75M6.88 8.56a1.68 1.68 0 001.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 00-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77z"/></svg></div><div class="contact-details"><span class="contact-label">LinkedIn Profile</span> <a class="contact-value" href="{LINKEDIN}" target="_blank" rel="noopener noreferrer">Saad Ali Khan</a></div></div>
            <div class="side-card"><h3>What helps me reply faster</h3><ul class="check-list"><li>What the project or problem is</li><li>Your current stack (if any)</li><li>Timeline and rough budget</li><li>Links to the site or repository</li></ul></div>
          </div>
          <div class="contact-form-container reveal">
            <form id="contact-form" class="contact-form" method="POST" novalidate>
              <div class="form-group" style="position:absolute;left:-9999px;" aria-hidden="true"><label for="website">Leave this empty</label><input type="text" id="website" name="website" tabindex="-1" autocomplete="off"></div>
              <div class="form-group"><label for="name" class="form-label">Your Name</label><input type="text" id="name" name="name" class="form-input" placeholder="e.g. John Doe" autocomplete="name" required></div>
              <div class="form-group"><label for="email" class="form-label">Email Address</label><input type="email" id="email" name="email" class="form-input" placeholder="e.g. john@example.com" autocomplete="email" required></div>
              <div class="form-group"><label for="message" class="form-label">Project Details / Message</label><textarea id="message" name="message" class="form-textarea" placeholder="Tell me about your project requirements or technical problem..." required></textarea></div>
              <button type="submit" class="btn btn-primary" style="width: 100%;">Send Message <svg class="icon-svg" viewBox="0 0 24 24"><path d="M14 5l7 7m0 0l-7 7m7-7H3" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg></button>
              <div id="form-status" class="form-status" role="alert"></div>
            </form>
          </div>
        </div>
      </div>
    </section>'''
    schema = [crumbs(items), {"@context": "https://schema.org", "@type": "ContactPage", "url": SITE + path, "mainEntity": PERSON}]
    return path, page(path, "Hire a Full Stack Developer: React, Laravel & PHP",
                      "Contact Saad Ali Khan to hire a freelance full stack developer: React and Next.js front ends, Laravel and PHP back ends, APIs, payments, WordPress or e-commerce. Remote, based in Karachi.",
                      body, "Contact", schema, og="contact")


def _month(d):
    y, m, _ = d.split("-")
    return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(m) - 1] + " " + y


def post_card(b):
    return f'''<article class="project-card media-card reveal">
  <a class="card-media" href="/blog/{b["slug"]}" tabindex="-1" aria-hidden="true"><img src="/assets/images/covers/{b["cover"]}.svg" width="1200" height="675" loading="lazy" decoding="async" alt=""></a>
  <div class="project-top">
    <div class="project-meta"><span class="project-category">{e(b["tag"])}</span><span class="badge badge-cyan">{b["read"]} min read</span></div>
    <h3 class="project-title"><a href="/blog/{b["slug"]}">{e(b["title"])}</a></h3>
    <p class="project-description">{h(b["lead"])}</p>
  </div>
  <div class="project-bottom"><a href="/blog/{b["slug"]}" class="btn btn-primary btn-sm">Read article</a></div>
</article>'''


def build_blog_index():
    path = "/blog"
    items = [("Home", "/"), ("Blog", path)]
    body = hero(items, "// BLOG", "Full Stack Engineering Notes: Laravel, Symfony, APIs & Security",
                "Practical, original write-ups on building secure PHP backends and the interfaces on top: payment webhooks, wallet ledgers, REST API design, SSRF-safe fetching, safe automated email and Symfony workflows. Written by me, with code from projects I built.", None)
    body += f'''
    <section class="section tight">
      <div class="container"><div class="projects-grid">{"".join(post_card(b) for b in POSTS)}</div></div>
    </section>
{cta("Need this built properly?", "If one of these topics is what your project needs, send me a short description and I'll reply by email.")}'''
    schema = [crumbs(items),
              {"@context": "https://schema.org", "@type": "Blog", "name": "Saad Ali Khan: Full Stack Engineering Blog", "url": SITE + path,
               "author": {"@id": SITE + "/#person"}, "inLanguage": "en",
               "blogPost": [{"@type": "BlogPosting", "headline": b["title"], "url": f"{SITE}/blog/{b['slug']}"} for b in POSTS]}]
    return path, page(path, "Engineering Blog: Laravel, Symfony, APIs & Security",
                      "Original articles on payment webhooks, wallet ledgers, REST API design, SSRF-safe fetching, safe automated email, Symfony workflows and hiring a Laravel developer.",
                      body, "Blog", schema, og="blog")


def build_post(b):
    path = f"/blog/{b['slug']}"
    items = [("Home", "/"), ("Blog", "/blog"), (b["tag"], path)]
    items[2] = (b["title"], path)
    body = hero(items[:2] + [(b["tag"] + " article", path)], "// " + b["tag"].upper(), b["title"], b["lead"], b["cover"], b["title"],
                "", meta_chips=(f"{b['read']} min read", "By Saad Ali Khan", _month(POST_DATES[b["slug"]])))
    svc, case = SMAP[b["related_service"]], PMAP[b["related_case"]]
    others = "".join(f'<li><a href="/blog/{o["slug"]}">{e(o["title"])}</a></li>' for o in POSTS if o["slug"] != b["slug"])
    body += f'''
    <section class="section tight">
      <div class="container article-grid">
        <article class="prose">
{b["body"]}
          <p class="post-note">Original article written by Saad Ali Khan. Code samples are illustrative and free to adapt in your own projects.</p>
        </article>
        <aside class="side-card-wrap">
          <div class="side-card side-cta"><h3>Need help with this?</h3><p>Freelance full stack development (React, Laravel and PHP), remote and worldwide.</p><a href="/contact" class="btn btn-primary btn-sm">Start a Project</a></div>
          <div class="side-card"><h3>Related</h3><ul class="link-list"><li><a href="/services/{svc["slug"]}">{e(svc["name"])}</a></li><li><a href="/projects/{case["slug"]}">Case study: {e(case["short"])}</a></li></ul></div>
          <div class="side-card"><h3>More articles</h3><ul class="link-list">{others}</ul></div>
        </aside>
      </div>
    </section>
{cta("Want this done right in your project?", "Send a short description and I'll reply by email with questions or a suggested approach.")}'''
    img = f"{SITE}/assets/images/og/blog-{b['slug']}.png"
    schema = [crumbs(items),
              {"@context": "https://schema.org", "@type": "BlogPosting", "headline": b["title"], "description": b["meta"],
               "url": SITE + path, "mainEntityOfPage": SITE + path, "image": {"@type": "ImageObject", "url": img, "width": 1200, "height": 630}, "inLanguage": "en",
               "datePublished": POST_DATES[b["slug"]], "dateModified": TODAY, "articleSection": b["tag"],
               "wordCount": len(plain(b["body"]).split()), "keywords": ", ".join([b["tag"], "Laravel" if "laravel" in b["slug"] else "PHP", "Saad Ali Khan"]),
               "author": PERSON, "publisher": {"@id": SITE + "/#person"},
               "copyrightHolder": {"@id": SITE + "/#person"}, "copyrightYear": 2026, "isPartOf": {"@type": "Blog", "url": SITE + "/blog"}}]
    art = (f'\n  <meta property="article:published_time" content="{POST_DATES[b["slug"]]}">\n  <meta property="article:modified_time" content="{TODAY}">'
           f'\n  <meta property="article:author" content="{SITE}/about">\n  <meta property="article:section" content="{e(b["tag"])}">')
    return path, page(path, b["title"], b["meta"], body, "Blog", schema, og="blog-" + b["slug"], og_type="article", extra_meta=art)


# ---------------------------------------------------------------- output
def write(path, content):
    f = os.path.join(ROOT, path.lstrip("/") + ".html")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w") as fh:
        fh.write(content)
    return f


FRESH = {"/blog/ssrf-safe-url-fetching-php", "/blog/single-send-gate-automated-email", "/blog/symfony-workflow-state-machine-sla-helpdesk",
         "/projects/devdesk-symfony-helpdesk", "/projects/freelance-growth-engine-laravel"}


def sitemap(paths):
    prio = {"/": "1.0", "/about": "0.8", "/projects": "0.9", "/shopify": "0.9", "/services": "0.9", "/contact": "0.7", "/blog": "0.8", "/certifications": "0.9"}
    rows = "".join(f"  <url>\n    <loc>{SITE}{p if p != '/' else '/'}</loc>\n    <lastmod>{TODAY if p in FRESH or p in ("/", "/about", "/projects", "/blog") or p.startswith("/blog/") else OLD}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>{prio.get(p, '0.8')}</priority>\n  </url>\n" for p in paths)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.w3.org/2000/svg">\n'.replace("http://www.w3.org/2000/svg", "http://www.sitemaps.org/schemas/sitemap/0.9") + rows + "</urlset>\n"


def feed():
    import email.utils, datetime
    def rfc(d):
        return email.utils.format_datetime(datetime.datetime.fromisoformat(d + "T08:00:00+00:00"))
    items = "".join(f"""  <item>
    <title>{e(b["title"])}</title>
    <link>{SITE}/blog/{b["slug"]}</link>
    <guid isPermaLink="true">{SITE}/blog/{b["slug"]}</guid>
    <pubDate>{rfc(POST_DATES[b["slug"]])}</pubDate>
    <category>{e(b["tag"])}</category>
    <description>{e(b["meta"])}</description>
  </item>
""" for b in sorted(POSTS, key=lambda b: POST_DATES[b["slug"]], reverse=True))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>Saad Ali Khan: Engineering Blog</title>
  <link>{SITE}/blog</link>
  <atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>
  <description>Original articles on Laravel, Symfony, React, payments, APIs and security.</description>
  <language>en</language>
  <lastBuildDate>{rfc(TODAY)}</lastBuildDate>
{items}</channel>
</rss>
"""


def render_og(slug, title, cover):
    out = os.path.join(ROOT, "assets", "images", "og", slug + ".png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cov = os.path.join(ROOT, "assets", "images", "covers", cover + (".jpg" if os.path.exists(os.path.join(ROOT, "assets", "images", "covers", cover + ".jpg")) else ".svg"))
    doc = f'''<html><body style="margin:0;width:1200px;height:630px;background:linear-gradient(135deg,#0B0D18,#1A1240);font-family:Inter,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#fff;position:relative;overflow:hidden">
<img src="file://{cov}" style="position:absolute;right:-60px;top:70px;width:640px;border-radius:24px;border:1px solid rgba(255,255,255,.15);box-shadow:0 30px 80px rgba(139,124,255,.45)">
<div style="position:absolute;left:64px;top:64px;font:600 22px ui-monospace,Menlo,monospace;color:#22D3EE">&lt;SAAD/&gt; saadconsulting.tech</div>
<div style="position:absolute;left:64px;top:190px;width:560px;font-size:56px;line-height:1.08;font-weight:800;letter-spacing:-0.03em">{e(title)}</div>
<div style="position:absolute;left:64px;bottom:64px;font-size:26px;color:#B6BCCB">Saad Ali Khan · Laravel &amp; PHP Developer</div>
<div style="position:absolute;left:0;right:0;bottom:0;height:8px;background:linear-gradient(90deg,#8B7CFF,#22D3EE,#F472B6)"></div></body></html>'''
    tmp = tempfile.mkdtemp()
    f = os.path.join(tmp, "og.html")
    open(f, "w").write(doc)
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--window-size=1200,630",
                    f"--screenshot={out}", "file://" + f], check=True, capture_output=True)


def main():
    pages = [build_about(), build_certifications(), build_projects_index(), build_shopify(), build_services_index(), build_contact(), build_blog_index()]
    pages += [build_post(b) for b in POSTS]
    pages += [build_case_study(p) for p in PROJECTS] + [build_service(s) for s in SERVICES]
    for path, content in pages:
        write(path, content)
    with open(os.path.join(ROOT, "sitemap.xml"), "w") as fh:
        fh.write(sitemap(["/"] + [p for p, _ in pages]))
    with open(os.path.join(ROOT, "feed.xml"), "w") as fh:
        fh.write(feed())
    print("built", len(pages), "pages")
    if "--og" in sys.argv:
        jobs = [("certifications", f"{C.TOTAL} Verified AI, Claude Code & n8n Certifications", "certifications"), ("about", "About Saad Ali Khan", "about"), ("projects", "Projects & Case Studies", "fincore-ledger"),
                ("services", "Laravel, API & E-commerce Services", "rest-api"), ("shopify", "Custom Shopify Storefronts: Five Original Themes", "shopify-pith"), ("contact", "Hire a Laravel & PHP Developer", "laravel-code")]
        jobs += [("blog", "Full Stack Engineering Blog: Laravel, APIs & Payments", "laravel-code")] + [("blog-" + b["slug"], b["title"], b["cover"]) for b in POSTS]
        jobs += [(p["slug"], p["title"], p["cover"]) for p in PROJECTS] + [(s["slug"], s["title"], s["cover"]) for s in SERVICES]
        for j in jobs:
            render_og(*j)
        print("rendered", len(jobs), "social images")


if __name__ == "__main__":
    main()
