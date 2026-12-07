"""Idempotent: syncs the shared header/footer into index.html and (re)writes the Shopify showroom section."""
import re, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from build_site import project_card, PROJECTS
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
s = open(ROOT + "/index.html").read()
about = open(ROOT + "/about.html").read()

hdr = re.search(r"  <header class=\"navbar\">.*?</header>", about, re.S).group(0)
hdr = hdr.replace('class="nav-link active"', 'class="nav-link"').replace('href="/" class="nav-link"', 'href="/" class="nav-link active"')
s = re.sub(r"  <header class=\"navbar\">.*?</header>", lambda m: hdr, s, count=1, flags=re.S)
ftr = re.search(r"  <footer class=\"footer\">.*?</footer>", about, re.S).group(0)
s = re.sub(r"  <footer class=\"footer\">.*?</footer>", lambda m: ftr, s, count=1, flags=re.S)

cards = "\n".join(project_card(p) for p in PROJECTS if p["kind"] == "showcase")
block = f'''<!-- shopify-showroom:start -->
    <section id="shopify" class="section section-alt">
      <div class="container">
        <div class="section-header reveal">
          <span class="section-tag">// SHOPIFY SHOWROOM</span>
          <h2 class="section-title">Five original Shopify storefronts</h2>
          <p class="section-subtitle">Bespoke themes, interactive sections and repeatable store setup, each with its own brand and art direction.</p>
        </div>
        <div class="projects-grid">
{cards}
        </div>
        <p class="section-more reveal"><a href="/shopify" class="btn btn-secondary">See the Shopify showroom &rarr;</a></p>
      </div>
    </section>
    <!-- shopify-showroom:end -->
'''
if "<!-- shopify-showroom:start -->" in s:
    s = re.sub(r"<!-- shopify-showroom:start -->.*?<!-- shopify-showroom:end -->\n", lambda m: block, s, flags=re.S)
else:
    i = s.index('<section id="projects"')
    s = s[:i] + block + "    " + s[i:]
# scroll-buddy-card: featured npm package card at the start of the Featured Engineering Work grid
buddy = next(p for p in PROJECTS if p["slug"] == "scroll-buddy-npm-package")
card = "<!-- scroll-buddy-card:start -->\n" + project_card(buddy) + "\n<!-- scroll-buddy-card:end -->\n"
if "<!-- scroll-buddy-card:start -->" in s:
    s = re.sub(r"<!-- scroll-buddy-card:start -->.*?<!-- scroll-buddy-card:end -->\n", lambda m: card, s, flags=re.S)
else:
    i = s.index('<section id="projects"'); j = s.index('<div class="projects-grid">', i) + len('<div class="projects-grid">') + 1
    s = s[:j] + card + s[j:]
# jamaat-card: the mobile app, first in the Featured Engineering Work grid
jam = next(p for p in PROJECTS if p["slug"] == "jamaat-tracker-mobile-app")
jcard = "<!-- jamaat-card:start -->\n" + project_card(jam) + "\n<!-- jamaat-card:end -->\n"
if "<!-- jamaat-card:start -->" in s:
    s = re.sub(r"<!-- jamaat-card:start -->.*?<!-- jamaat-card:end -->\n", lambda m: jcard, s, flags=re.S)
else:
    i = s.index('<section id="projects"'); j = s.index('<div class="projects-grid">', i) + len('<div class="projects-grid">') + 1
    s = s[:j] + jcard + s[j:]
# oss-cards: versereel and oauth-token-doctor, first in the Featured Engineering Work grid
for _slug, _tag in (("oauth-token-doctor-claude-skill", "otd-card"), ("versereel-poem-video-toolkit", "versereel-card"), ("mcp-ship-check-mcp-server", "shipcheck-card"), ("quote-vetter-mcp-server", "quotevetter-card"), ("yt-preflight-youtube-upload-linter", "ytpreflight-card")):
    _p = next(p for p in PROJECTS if p["slug"] == _slug)
    _c = f"<!-- {_tag}:start -->\n" + project_card(_p) + f"\n<!-- {_tag}:end -->\n"
    if f"<!-- {_tag}:start -->" in s:
        s = re.sub(rf"<!-- {_tag}:start -->.*?<!-- {_tag}:end -->\n", lambda m: _c, s, flags=re.S)
    else:
        i = s.index('<section id="projects"'); j = s.index('<div class="projects-grid">', i) + len('<div class="projects-grid">') + 1
        s = s[:j] + _c + s[j:]
s = s.replace("Two open-source builds you can read line by line, plus production work delivered at Technyx.", "Five free MCP servers and Claude skills on PyPI, an npm package and open-source builds you can read line by line, plus production work delivered at Technyx.")
s = s.replace("Open-source builds and an npm package you can read line by line, a private Laravel platform with 610 passing tests, plus production work delivered at Technyx.", "Five free MCP servers and Claude skills on PyPI, plus open-source builds and an npm package you can read line by line, a private Laravel platform with 610 passing tests, and production work delivered at Technyx.")
open(ROOT + "/index.html", "w").write(s)
print("index.html updated")
