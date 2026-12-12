"""The complete WhatsApp poll case study and setup guide. Written from a real, running daily group poll; no group name,
member, number or question content is included."""
import html as _h


def C(s):
    return "<pre><code>" + _h.escape(s.strip("\n"), quote=False) + "</code></pre>"


REPO = "https://github.com/ali-saad-khan/whatsapp-web-js-bridges"

POSTS = [
    dict(
        slug="whatsapp-polls-whatsapp-web-js-complete-guide",
        title="Automated WhatsApp Polls with whatsapp-web.js: The Complete Case Study and Setup Guide",
        meta="A start-to-finish case study and guide: schedule anonymous, auto-closing WhatsApp group polls with whatsapp-web.js, from setup and systemd to retries, monitoring and troubleshooting.",
        lead="One page with everything: why I automated a daily group poll, how it is built, how to set it up yourself, how to keep it running, what broke and how to fix it, and the honest limits of the approach.",
        cover="whatsapp-bridges", tag="Guide", read=14,
        related_service="whatsapp-automation", related_case="whatsapp-web-js-outreach-and-poll-bridges",
        body="""
<h2>The case in one minute</h2>
<p>A private WhatsApp group runs a daily check-in. Every evening, at a fixed time, it needs three short polls. Posting them by hand every day is the kind of task people forget, and the answers needed two properties WhatsApp's own apps support but automation libraries do not:</p>
<ul>
<li><strong>Anonymous.</strong> Members see counts, not who voted for what.</li>
<li><strong>Time-limited.</strong> Votes count only until a set time the next morning.</li>
</ul>
<p>The result: three polls are posted by a small server at the same time every day, anonymous and closing at 05:00 local time, exactly once even when the job retries, with a two-hour retry window if the session needs attention. It runs on a small free-tier cloud VM and has been posting daily for weeks.</p>
<p>This page is the whole story in one place. Each part has a deeper article if you want the code-level detail:</p>
<ul>
<li><a href="/blog/anonymous-auto-closing-whatsapp-polls-whatsapp-web-js">How the anonymous and auto-closing options were found and patched</a></li>
<li><a href="/blog/keep-whatsapp-web-js-session-alive-vps">Keeping the session alive on a server (and the outage that taught me how)</a></li>
<li><a href="/blog/whatsapp-web-js-sendmessage-returns-undefined">The sendMessage() bug behind the sender half of the project</a></li>
<li><a href=\"""" + REPO + """\" rel="noopener">The open-source code (MIT)</a></li>
</ul>
<h2>Is this the right approach for you?</h2>
<p>Read this before you build anything. The approach uses <a href="https://github.com/wwebjs/whatsapp-web.js" rel="noopener">whatsapp-web.js</a>, an unofficial library that drives a real, logged-in WhatsApp Web session in headless Chrome.</p>
<ul>
<li><strong>Good fit:</strong> your own community, team, class or habit group; internal check-ins; low volume; people who expect the messages.</li>
<li><strong>Poor fit:</strong> marketing blasts, cold outreach at scale, anything that depends on a guarantee. For a business messaging customers at volume, the official WhatsApp Business Platform is the right tool and costs money.</li>
<li><strong>The risk is real:</strong> automating a personal account is against WhatsApp's terms and the number can be restricted. Use a number you can afford to lose, keep the volume tiny and never message people who did not ask for it.</li>
</ul>
<h2>Architecture</h2>
<p>Four small parts, each doing one thing:</p>
""" + C("""
systemd timer (daily, fixed hour)
      |
poll-send.sh  --reads-->  polls.json   (what to post, to whom, when it closes)
      |  HTTP, token, 127.0.0.1 only
poll bridge (Node.js)  --drives-->  headless Chrome + WhatsApp Web  -->  the group
      |
sent.json   (one key per group + question + day: the "already posted" memory)
""") + """
<ul>
<li><strong>The bridge</strong> holds the one linked WhatsApp session. It exposes three endpoints: <code>/status</code>, <code>/groups</code> and <code>/poll</code>. It listens on <code>127.0.0.1</code> only and requires a token on every request.</li>
<li><strong>The script</strong> reads a list of polls and posts each one, retrying until it succeeds or two hours have passed.</li>
<li><strong>The timer</strong> starts the script at a fixed time.</li>
<li><strong>The patch</strong> teaches the library two things it cannot do: hide voter names and set an end time.</li>
</ul>
<p>I run it on a separate small VM from my other applications, so a polling problem can never touch anything else.</p>
<h2>Setup guide</h2>
<h3>1. Prepare a server</h3>
<p>Any small Linux VM works. You need a current Node.js LTS, Google Chrome (<code>/usr/bin/google-chrome</code>), <code>curl</code> and <code>jq</code>. Keep it modest: the bridge sets <code>MemoryHigh=700M</code>.</p>
<h3>2. Get the code and install</h3>
""" + C("""
git clone https://github.com/ali-saad-khan/whatsapp-web-js-bridges.git
cd whatsapp-web-js-bridges/poll-bridge
cp .env.example .env     # set POLL_BRIDGE_TOKEN (32+ random characters) and POLL_TZ (e.g. Europe/London)
npm install              # postinstall runs patch-wwebjs.js, which adds anonymous votes and end time
""") + """
<p>If <code>patch-wwebjs.js</code> prints "patch target not found", the library version changed. That is deliberate: it refuses to produce polls without the settings you asked for. Pin <code>whatsapp-web.js</code> to the version in <code>package.json</code> or check the open pull requests that add these options upstream.</p>
<h3>3. Link the WhatsApp session</h3>
<p>Run <code>node index.js</code>. The first start has no session, so the status becomes <code>qr</code>. Fetch the code from the local bridge (the token goes in the header or as <code>?t=</code>) and scan it in WhatsApp under <strong>Linked devices</strong>:</p>
""" + C("""
curl -s -H "x-bridge-token: $TOKEN" localhost:3200/status
# {"state":"qr","number":null,...}
# open  http://127.0.0.1:3200/qr?t=$TOKEN  through an SSH tunnel and scan it
# when linked:  {"state":"ready","number":"<your number>"}
""") + """
<p>Alternatively set <code>PAIR_PHONE</code> in <code>.env</code> to link with a pairing code instead of a QR code. Never expose the bridge port to the internet; use an SSH tunnel (<code>ssh -L 3200:127.0.0.1:3200 server</code>) when you need to reach it from your laptop.</p>
<h3>4. Find the exact group name</h3>
""" + C("""
curl -s -H "x-bridge-token: $TOKEN" localhost:3200/groups
# {"groups":["Team check-in", ...]}
""") + """
<p>Targets are written as <code>group:&lt;exact name&gt;</code> and matched case-insensitively. A personal chat is just the phone number in digits.</p>
<h3>5. Test with a throwaway group first</h3>
<p>Create a group with only yourself, put a copy of your polls in <code>polls.test.json</code> pointing at it, and run the sender against that file:</p>
""" + C("""
POLL_FILE=polls.test.json ./poll-send.sh
tail poll-send.log      # poll 1/3 attempt 1 http 200
""") + """
<p>Open WhatsApp and check three things on the phone: the poll is there, voter names are hidden, and the end time shows. Use <code>endsInMinutes: 2</code> on a test poll and confirm it shows as ended once the time passes.</p>
<h3>6. Write the real polls</h3>
<p>One entry per poll. All fields except <code>endsAt</code> and <code>endsInMinutes</code> are required:</p>
""" + C("""
[
  {
    "to": "group:Team check-in",
    "question": "How did today go?",
    "options": ["Great", "Okay", "Rough"],
    "multi": false,
    "anonymous": true,
    "endsAt": "05:00"
  }
]
""") + """
<table class="spec-table">
<thead><tr><th>Field</th><th>Meaning</th></tr></thead>
<tbody>
<tr><td><code>to</code></td><td><code>group:&lt;exact name&gt;</code> or a phone number in digits</td></tr>
<tr><td><code>question</code>, <code>options</code></td><td>The poll text and 2 to 12 options</td></tr>
<tr><td><code>multi</code></td><td><code>true</code> lets members choose several options</td></tr>
<tr><td><code>anonymous</code></td><td><code>true</code> hides voter names (group chats only)</td></tr>
<tr><td><code>endsAt</code></td><td>"HH:MM" in <code>POLL_TZ</code>: the next time the clock reads that</td></tr>
<tr><td><code>endsInMinutes</code></td><td>Close after N minutes instead</td></tr>
<tr><td><code>force</code></td><td>Post again even if today's copy was already sent (for tests)</td></tr>
</tbody></table>
<h3>7. Schedule it</h3>
<p>Copy the units from <code>poll-bridge/systemd/</code> to <code>/etc/systemd/system/</code>, edit the paths and user, then:</p>
""" + C("""
sudo systemctl daemon-reload
sudo systemctl enable --now wwebjs-poll-bridge.service   # the always-on bridge
sudo systemctl enable --now wwebjs-poll.timer            # the daily trigger
systemctl list-timers wwebjs-poll.timer
""") + """
<p>The timer's <code>OnCalendar</code> is in UTC. Set it for the time you want the polls to appear; <code>endsAt</code> is separate and uses <code>POLL_TZ</code>.</p>
<h2>How it stays reliable</h2>
<h3>Exactly once per day</h3>
<p>Every poll is keyed by target, question and date. The bridge writes the key after a successful post and answers <code>skipped: already_sent_today</code> on a repeat. That is what makes retries safe: a late re-link or a second timer run cannot double-post.</p>
<h3>A two-hour retry window</h3>
<p>The sender tries every 30 seconds for up to 240 attempts. If the bridge is restarting, or the session needs a human to scan a code, the polls still go out when the problem is fixed, as long as that is within two hours.</p>
<h3>Verify, do not assume</h3>
<p>After sending, the bridge reads the poll back out of the chat and logs what it actually carries: for example <code>delivered to chat (ack 1, hide voter names true, ends 2026-12-11T00:00:00.000Z)</code>. If the settings are missing, you see it in the log the same day.</p>
<h3>Self-healing browser</h3>
<p>If Chrome's page goes stale (<code>detached Frame</code>, <code>Target closed</code>), the bridge exits and systemd starts a fresh one. Requests are serialised so two never run against the page at once.</p>
<h2>Running it: your daily and weekly routine</h2>
<ul>
<li><strong>Daily (30 seconds):</strong> look at <code>poll-send.log</code> for <code>http 200</code> lines, or just check the group.</li>
<li><strong>When <code>/status</code> says <code>qr</code>:</strong> the session was lost. Open the QR page through your tunnel and scan it. Then run the sender again; the idempotency key prevents duplicates.</li>
<li><strong>After every OS or Node update:</strong> run <code>node patch-wwebjs.js</code> again. It is idempotent.</li>
<li><strong>After every re-link:</strong> open Linked devices on the phone and remove stale entries. WhatsApp allows four, and every re-link adds one.</li>
</ul>
<h2>Troubleshooting</h2>
<table class="spec-table">
<thead><tr><th>Symptom</th><th>Likely cause</th><th>Fix</th></tr></thead>
<tbody>
<tr><td><code>/status</code> shows <code>qr</code></td><td>Session lost or never linked</td><td>Scan the QR (or use <code>PAIR_PHONE</code>)</td></tr>
<tr><td>HTTP 503 <code>not_connected</code></td><td>Bridge not <code>ready</code> yet</td><td>Wait or check <code>journalctl -u wwebjs-poll-bridge</code>; the sender retries</td></tr>
<tr><td>HTTP 404 <code>target_not_found</code></td><td>Group name does not match</td><td>Copy the exact name from <code>/groups</code></td></tr>
<tr><td>Response says <code>skipped: already_sent_today</code></td><td>Today's copy already posted</td><td>Expected; use <code>force: true</code> only for tests</td></tr>
<tr><td>HTTP 502 <code>not_delivered</code></td><td>Message not found in the chat afterwards</td><td>Check the bridge log, retry; restart if the page is stale</td></tr>
<tr><td>Poll shows voter names or never closes</td><td>Patch not applied</td><td>Run <code>node patch-wwebjs.js</code>, restart, check the log line</td></tr>
<tr><td>"patch target not found"</td><td>Library version changed</td><td>Pin the version or update the patch</td></tr>
<tr><td>Session lost after a server update</td><td>needrestart restarted the service and Chrome was killed mid-write</td><td><code>$nrconf{restart} = 'l';</code> and <code>TimeoutStopSec=90</code></td></tr>
<tr><td>Cannot link another device</td><td>Four-device limit reached</td><td>Remove stale linked devices on the phone</td></tr>
<tr><td>Poll closes at the wrong time</td><td>Wrong <code>POLL_TZ</code></td><td>Set it in <code>.env</code> and restart the bridge</td></tr>
</tbody></table>
<h2>What went wrong, honestly</h2>
<p>After a stretch of daily posting, one night in early December the polls did not post. The bridge was running and reachable, but its status was <code>qr</code>: the session had been lost. The cause was not my code. Ubuntu's automatic updates had restarted the service, and a short stop timeout let systemd kill Chrome while it was writing its profile, leaving the stored session unusable.</p>
<p>I fixed it in four ways: automatic restarts of the service are switched off, the stop timeout is 90 seconds, the sender retries for two hours, and I wrote down the re-link routine so it takes a minute. I also found the device list full of dead entries from earlier re-links and cleaned them out. The full account is in <a href="/blog/keep-whatsapp-web-js-session-alive-vps">the operations article</a>.</p>
<h2>Limits you should know about</h2>
<ul>
<li>It depends on WhatsApp Web's internals. An update can break it with no notice, which is why the patch fails loudly and the sender logs what the poll really carries.</li>
<li>Anonymous voting works in group chats only.</li>
<li>It is one session on one number. There is no failover; the retry window is the safety net.</li>
<li>It is not an official integration and carries the account risk described above.</li>
</ul>
<h2>Frequently asked questions</h2>
<h3>Can I post to several groups?</h3>
<p>Yes. Add one entry per group and poll. The idempotency key includes the group, so the same question can go to different groups on the same day.</p>
<h3>Can I use a personal number?</h3>
<p>It works, but a restriction would affect that number. A spare number is the safer choice.</p>
<h3>Do the polls need my phone to be online?</h3>
<p>The linked session works while the phone has connected recently. Open WhatsApp on the phone from time to time; WhatsApp unlinks linked devices when the phone has stayed offline for a long time (around two weeks).</p>
<h3>Does it work with the official WhatsApp Business API?</h3>
<p>No. This is the unofficial route. The official platform has its own message templates, costs and approval process and is the right choice for a business at scale.</p>
<h3>Why not a hosted tool?</h3>
<p>A hosted tool is a fine answer when it exists for your case. For anonymous, auto-closing polls on a schedule I could not find one, which is why this exists.</p>
<h2>Want this set up for your group or team?</h2>
<p>I set up and hand over exactly this kind of system: the bridge, the schedule, the monitoring and a short runbook, running on your own server. See the <a href="/services/whatsapp-automation">WhatsApp automation service</a>, or the <a href="/projects/whatsapp-web-js-outreach-and-poll-bridges">project case study</a> for the wider build. The code is open source in <a href=\"""" + REPO + """\" rel="noopener">whatsapp-web-js-bridges</a> if you would rather do it yourself, and I hope this page makes that easy.</p>
""",
    ),
]
