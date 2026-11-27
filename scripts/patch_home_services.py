"""Idempotent: adds the Mobile App Development card to the services grid on index.html."""
import os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from build_site import service_card, SERVICES
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
s = open(ROOT + "/index.html").read()
card = "<!-- mobile-service-card:start -->\n" + service_card(next(x for x in SERVICES if x["slug"] == "mobile-app-development")) + "\n<!-- mobile-service-card:end -->\n"
if "<!-- mobile-service-card:start -->" in s:
    s = re.sub(r"<!-- mobile-service-card:start -->.*?<!-- mobile-service-card:end -->\n", lambda m: card, s, flags=re.S)
else:
    i = s.index('<div class="services-grid">') + len('<div class="services-grid">') + 1
    s = s[:i] + card + s[i:]
open(ROOT + "/index.html", "w").write(s)
print("index.html services updated")
