"""WhatsApp Web automation articles, appended to POSTS by blog_content.py. Written from two real bridges built for a
personal outreach tool and a daily group check-in. No contact, group, number or message content is included."""
import html as _h


def C(s):
    return "<pre><code>" + _h.escape(s.strip("\n"), quote=False) + "</code></pre>"


REPO = "https://github.com/ali-saad-khan/whatsapp-web-js-bridges"

POSTS = [
    dict(
        slug="whatsapp-web-js-sendmessage-returns-undefined",
        title="whatsapp-web.js: sendMessage() Returns undefined but the Message Was Sent",
        meta="whatsapp-web.js 1.34 can deliver a message and still return undefined from client.sendMessage(). Why it happens with @lid ids and how to send and verify reliably.",
        lead="You call client.sendMessage(), get undefined back, and your retry logic fires. The recipient now has the same message twice. Here is why that happens on current WhatsApp Web builds and how to send once and verify the result.",
        cover="whatsapp-bridges", tag="Node.js", read=7,
        related_service="workflow-automation", related_case="whatsapp-web-js-outreach-and-poll-bridges",
        body="""
<h2>The symptom</h2>
<p>I run a small local HTTP bridge around <a href="https://github.com/wwebjs/whatsapp-web.js" rel="noopener">whatsapp-web.js</a> 1.34.7. A Laravel application asks it to send one message at a time. After a WhatsApp Web update, the bridge began answering "failed" for messages that had in fact been delivered. The phone showed them as sent. The library had returned <code>undefined</code>.</p>
<p>If your code treats a falsy return value as failure and retries, you will message people twice. For a tool that writes to real people that is the worst kind of bug: it works, and then it embarrasses you.</p>
<h2>Why it happens</h2>
<p>WhatsApp has been moving contacts to privacy-preserving <code>@lid</code> identifiers instead of phone-number identifiers. When you address a chat by number, WhatsApp answers with a <code>@lid</code> id for a chat that does not exist yet. <code>client.sendMessage()</code> sends the message and then looks it up again by a key that no longer matches, so it finds nothing and returns <code>undefined</code>. The message went out; the library just cannot find it afterwards.</p>
<p>Two things follow. First, a missing return value is not evidence of failure. Second, you need to confirm delivery some other way.</p>
<h2>The fix: send in the page, verify in the chat</h2>
<p>whatsapp-web.js runs a real WhatsApp Web page in headless Chrome and injects its helpers as <code>window.WWebJS</code>. Skip the wrapper, call the helper in the page, and read the outcome from the chat's own message list:</p>
""" + C("""
const since = Math.floor(Date.now() / 1000) - 5;
const r = await client.pupPage.evaluate(async (target, body, from) => {
    try {
        const chat = await window.WWebJS.getChat(target, { getAsModel: false });
        if (!chat) return { ok: false, why: 'no_chat' };
        await window.WWebJS.sendMessage(chat, body, { waitUntilMsgSent: true });
        const all = chat.msgs.getModelsArray ? chat.msgs.getModelsArray() : [];
        const hit = all.slice().reverse()
            .find((m) => m.id && m.id.fromMe && m.body === body && m.t >= from);
        return hit ? { ok: true, id: hit.id._serialized, ack: hit.ack }
                   : { ok: false, why: 'not_in_chat' };
    } catch (e) {
        return { ok: false, why: 'error: ' + String(e && e.message).slice(0, 120) };
    }
}, phone + '@c.us', text, since);
""") + """
<p>Three details matter:</p>
<ul>
<li><strong>Address the chat as <code>&lt;digits&gt;@c.us</code></strong>, not the id you got back from a lookup. That plain-number address lets WhatsApp open the chat.</li>
<li><strong>Look for the message you just sent</strong>: from me, same body, timestamp no older than a few seconds before the call. The timestamp bound stops an identical earlier message from counting as a success.</li>
<li><strong>Return the <code>ack</code> level</strong> as well. It tells you whether the message reached the server, the device or was read, which is far more useful in a log than "ok".</li>
</ul>
<h2>Serialise sends and check the number first</h2>
<p>Two sends at the same time against one page are a recipe for confusing results, so the bridge chains every request on a single promise:</p>
""" + C("""
let sending = Promise.resolve();
function send(phone, text) {
    const job = sending.then(async () => {
        if (state !== 'ready') return { code: 503, body: { error: 'not_connected', state } };
        const id = await client.getNumberId(phone);
        if (!id) return { code: 404, body: { error: 'not_on_whatsapp' } };
        // ...evaluate in the page as above...
    });
    sending = job.catch(() => {});
    return job;
}
""") + """
<p><code>getNumberId()</code> before sending gives you a clean "this number is not on WhatsApp" result instead of a confusing failure later.</p>
<h2>The first send after an idle period can still fail</h2>
<p>After a few idle days the Chrome page can go stale and the first send fails with <code>detached Frame</code> or <code>Target closed</code>. A page in that state does not recover. The bridge exits and lets systemd start a fresh browser:</p>
""" + C("""
if (/detached Frame|Target closed|Session closed|Execution context was destroyed/i.test(why)) {
    setTimeout(() => process.exit(1), 500);
}
""") + """
<p>With <code>Restart=always</code> the service is back in seconds, and the caller retries once. This is safe <em>because</em> the earlier step reads the outcome from the chat: a retry only happens when the message is demonstrably not there.</p>
<h2>What not to do</h2>
<ul>
<li>Do not retry on <code>undefined</code> alone.</li>
<li>Do not treat a request timeout as "not sent". Check the chat first.</li>
<li>Do not send from several processes sharing one linked session.</li>
</ul>
<h2>Use it responsibly</h2>
<p>whatsapp-web.js is an unofficial library. Automating a personal account can get the number restricted, so keep volume low and paced, message only people who would expect to hear from you, and honour opt-outs. I send one message at a time, with minutes between them, only when the owning application asks.</p>
<p>The complete bridge, with the reply inbox and the token check, is open source in <a href=\"""" + REPO + """\" rel="noopener">whatsapp-web-js-bridges on GitHub</a> (MIT). The wider story is in the <a href="/projects/whatsapp-web-js-outreach-and-poll-bridges">WhatsApp bridges case study</a>.</p>
""",
    ),
    dict(
        slug="anonymous-auto-closing-whatsapp-polls-whatsapp-web-js",
        title="Anonymous, Auto-Closing WhatsApp Polls with whatsapp-web.js (hideVoterNames and endTime)",
        meta="whatsapp-web.js cannot hide voter names or set a poll end time. How I found the two hidden WhatsApp Web fields, patched them, verified the result and proposed both upstream.",
        lead="WhatsApp's own apps let you hide who voted and close a poll at a set time. whatsapp-web.js exposes neither. Both are one field in the poll message WhatsApp Web already builds. Here is how I found them, patched them and checked that they work.",
        cover="whatsapp-bridges", tag="Node.js", read=9,
        related_service="workflow-automation", related_case="whatsapp-web-js-outreach-and-poll-bridges",
        body="""
<h2>The requirement</h2>
<p>A private group needed a daily check-in poll posted at a fixed time. Two conditions made it harder than "send a poll":</p>
<ul>
<li><strong>Anonymous.</strong> Members should see counts, not who answered what.</li>
<li><strong>Time-limited.</strong> Votes should only count until a set time the next morning, like the end-time option when you create a poll on the phone.</li>
</ul>
<p>whatsapp-web.js (1.34.x) sends polls with <code>new Poll(name, options, { allowMultipleAnswers })</code>. There is no option for either condition. Polls sent that way show voter names and never close.</p>
<h2>Step 1: look at what WhatsApp Web itself builds</h2>
<p>The library does not implement polls; it asks WhatsApp Web's own code to build the message. So the question is whether WhatsApp Web supports the feature and which field carries it. I wrote a small read-only script (it sends nothing) that opens the linked session and searches WhatsApp Web's loaded modules for the function that creates a poll message and the properties it reads. Two properties stood out:</p>
<ul>
<li><code>pollHideVoterNames</code>, a boolean.</li>
<li><code>pollEndTime</code>, used to fill the poll's <code>endTime</code> in milliseconds since the epoch.</li>
</ul>
<p>The library simply never sets them. That is good news: no protocol work, just filling in two fields.</p>
<h2>Step 2: patch the library, idempotently</h2>
<p>The library builds the poll in <code>src/util/Injected/Utils.js</code>. Next to the line that sets <code>pollSelectableOptionsCount</code> I add the two fields. Because <code>npm install</code> overwrites <code>node_modules</code>, the change is a script that runs in <code>postinstall</code> and can run again safely:</p>
""" + C("""
const needle = 'pollSelectableOptionsCount: allowMultipleAnswers ? 0 : 1,';
if (!s.includes(needle)) { console.error('patch target not found: whatsapp-web.js changed'); process.exit(1); }

if (!s.includes('pollHideVoterNames')) {
    s = s.replace(needle, needle +
      '\\n  pollHideVoterNames: options.poll.options.hideVoterNames === true ? true : undefined,');
}
if (!s.includes('pollEndTime')) {
    s = s.replace('pollHideVoterNames: options.poll.options.hideVoterNames === true ? true : undefined,',
      'pollHideVoterNames: options.poll.options.hideVoterNames === true ? true : undefined,\\n' +
      '  pollEndTime: Number.isFinite(options.poll.options.endTime) ? options.poll.options.endTime : undefined,');
}
""") + """
<p>Two safety properties matter. The patch is <strong>idempotent</strong> (run it twice, nothing changes) and it <strong>fails loudly</strong> if the library moves the line it anchors on, instead of silently producing polls without the settings.</p>
<h2>Step 3: make the end time human-friendly</h2>
<p>The field wants epoch milliseconds, but a schedule is written as "close at 05:00". The bridge accepts <code>endsAt: "HH:MM"</code> in a configured time zone and resolves the next occurrence, or <code>endsInMinutes</code>:</p>
""" + C("""
function pollEndTime({ endsAt, endsInMinutes }) {
    if (Number.isFinite(endsInMinutes) && endsInMinutes > 0) return Date.now() + endsInMinutes * 60000;
    const m = /^(\\d{1,2}):(\\d{2})$/.exec(String(endsAt || ''));
    if (!m) return undefined;
    const fmt = new Intl.DateTimeFormat('en-GB', { timeZone: TZ, hour: '2-digit', minute: '2-digit', hour12: false });
    const want = m[1].padStart(2, '0') + ':' + m[2];
    for (let t = Math.ceil((Date.now() + 60000) / 60000) * 60000, n = 0; n < 2880; t += 60000, n++) {
        if (fmt.format(new Date(t)) === want) return t;   // next minute whose wall clock reads HH:MM in TZ
    }
}
""") + """
<p>Walking forward minute by minute for at most 48 hours is deliberately boring. It handles daylight-saving changes correctly because it asks the time zone what the wall clock reads, instead of doing offset arithmetic.</p>
<h2>Step 4: verify from the sent message, not from the request</h2>
<p>"The call succeeded" does not prove the poll is anonymous or closes. After sending, the bridge reads the poll message back out of the chat and returns what it actually carries:</p>
""" + C("""
const hit = all.slice().reverse().find((m) => m.id && m.id.fromMe && m.type === 'poll_creation' && m.t >= from);
return hit ? { ok: true, ack: hit.ack, hidden: hit.pollHideVoterNames === true, endTime: hit.pollEndTime || null } : { ok: false };
""") + """
<p>The log line then reads like <code>delivered to chat (ack 1, hide voter names true, ends 2026-12-10T00:00:00.000Z)</code>. I confirmed it on the phone as well: the poll showed counts only, and it closed at the time I had set.</p>
<h2>Step 5: do not post it twice</h2>
<p>A scheduled job that retries is a duplicate-poll bug waiting to happen. The bridge keeps a small file of "already posted today" keys, one per target and question:</p>
""" + C("""
const pollKey = (to, question) =>
    to + '|' + crypto.createHash('sha1').update(String(question).trim()).digest('hex').slice(0, 10);
if (!force && sent[pollKey(to, question)] === today()) return { code: 200, body: { ok: true, skipped: 'already_sent_today' } };
""") + """
<p>Keying on the question as well as the group means several different polls can go to one group on the same day. The scheduler script (a systemd timer plus a shell loop) retries each poll every 30 seconds for up to two hours, so a late re-link still posts the day's polls, and the key makes a retry harmless.</p>
<h2>Proposing it upstream</h2>
<p>Patching <code>node_modules</code> is a stopgap. I opened two small pull requests against whatsapp-web.js: <a href="https://github.com/wwebjs/whatsapp-web.js/pull/202001" rel="noopener">hideVoterNames (#202001)</a> and <a href="https://github.com/wwebjs/whatsapp-web.js/pull/202010" rel="noopener">endTime (#202010)</a>. Both were still open when I wrote this; if they merge, the patch script can be deleted. The end-time one throws a <code>RangeError</code> for a past or non-numeric value so a mistake fails early.</p>
<p>The patch, the bridge and the systemd units are in <a href=\"""" + REPO + """\" rel="noopener">whatsapp-web-js-bridges on GitHub</a> (MIT). For the wider project, see the <a href="/projects/whatsapp-web-js-outreach-and-poll-bridges">case study</a>.</p>
""",
    ),
    dict(
        slug="keep-whatsapp-web-js-session-alive-vps",
        title="Keeping a whatsapp-web.js Session Alive on a Small VPS: Unattended Upgrades, SIGKILL and the 4-Device Limit",
        meta="Why an unattended whatsapp-web.js bridge loses its linked session: needrestart, short stop timeouts and re-link device clutter, and the systemd settings that stop it.",
        lead="A WhatsApp Web session on a server looks stable until the night it is not. Mine missed a scheduled poll because Ubuntu's own updates killed Chrome mid-write. Here is the cause, the fix and the habits that keep a linked session healthy.",
        cover="whatsapp-bridges", tag="DevOps", read=7,
        related_service="production-debugging", related_case="whatsapp-web-js-outreach-and-poll-bridges",
        body="""
<h2>The incident</h2>
<p>A daily poll job had run for days. One night the group got no poll. The service was running, the timer had fired, and the bridge answered <code>/status</code>, but it reported that it was waiting for a QR code. The linked session had been lost, and the job gave up because nobody was there to scan.</p>
<p>Nothing in my code had changed. The cause was the operating system.</p>
<h2>Cause: package updates restart your service and SIGKILL Chrome</h2>
<p>On Ubuntu, <code>unattended-upgrades</code> installs security updates automatically and <code>needrestart</code> then restarts services that use the updated libraries. A WhatsApp bridge is exactly that kind of service: Node plus headless Chrome.</p>
<p>The restart itself is harmless. The stop is not. systemd sends SIGTERM, waits for <code>TimeoutStopSec</code>, then SIGKILLs everything left. Chrome needs a moment to flush its profile. With a 20 second timeout, Chrome was killed while writing, the stored session was left half-written, and WhatsApp Web asked for a fresh link on the next start.</p>
<h2>Fix 1: stop needrestart restarting it for you</h2>
<p>Tell needrestart to list services that need a restart instead of restarting them. Then restart on your own schedule, when you can watch it:</p>
""" + C("""
# /etc/needrestart/conf.d/50-no-auto-restart.conf
$nrconf{restart} = 'l';
""") + """
<h2>Fix 2: give Chrome time to shut down</h2>
""" + C("""
[Service]
Restart=always
RestartSec=15
MemoryHigh=700M
TimeoutStopSec=90
""") + """
<p>Ninety seconds is generous, and a clean stop normally finishes in a couple. The point is that a slow stop becomes a slow stop and not a corrupted profile. Run <code>systemctl daemon-reload</code> after editing the unit.</p>
<h2>Fix 3: retry for hours, not seconds</h2>
<p>Even with both fixes, a session can still need a human re-scan. The scheduled job should survive that. The poll script retries every 30 seconds for up to two hours:</p>
""" + C("""
for i in $(seq 1 240); do
    out=$(curl -s -m 60 -o /dev/stderr -w '%{http_code}' -H "x-bridge-token: $TOKEN" \\
          -H 'content-type: application/json' --data @.poll-one.json http://127.0.0.1:3200/poll)
    [ "$out" = "200" ] && { ok=1; break; }
    sleep 30
done
""") + """
<p>This is only safe because the bridge refuses a second copy of the same poll on the same day. Retries without idempotency turn an outage into duplicate messages.</p>
<h2>The four-device limit</h2>
<p>WhatsApp allows four linked devices per account. Every re-link by QR creates a new entry, and the dead ones stay in the list until WhatsApp expires them. After several re-links (and your own desktop and browser sessions) you can hit the limit and be unable to link anything.</p>
<ul>
<li>Know exactly which sessions you own: one entry per bridge, named by the browser and OS it presents.</li>
<li>After any re-link, open Linked devices on the phone and remove entries last active days ago.</li>
<li>Do not scan the same account into more bridges than you need.</li>
</ul>
<h2>Make the failure visible</h2>
<p>Expose the state (<code>starting</code>, <code>qr</code>, <code>ready</code>, <code>disconnected</code>) on a token-protected <code>/status</code> endpoint, and make your scheduler check it. A bridge that says "qr" is the loudest signal you will get that a human is needed. A small page that shows the QR code, with a local-only proxy that adds the token header, makes re-linking a one-minute job.</p>
<h2>Summary checklist</h2>
<ol>
<li><code>$nrconf{restart} = 'l';</code> so updates do not restart the bridge.</li>
<li><code>TimeoutStopSec=90</code> so Chrome can flush its profile.</li>
<li>A retry window measured in hours, with idempotent posting.</li>
<li>A <code>/status</code> endpoint and a documented re-link routine.</li>
<li>Clean up linked devices after every re-link.</li>
<li>Bind to <code>127.0.0.1</code> and require a token.</li>
</ol>
<p>The unit files and scripts are in <a href=\"""" + REPO + """\" rel="noopener">whatsapp-web-js-bridges on GitHub</a> (MIT), and the <a href="/projects/whatsapp-web-js-outreach-and-poll-bridges">case study</a> covers the full project.</p>
""",
    ),
]
