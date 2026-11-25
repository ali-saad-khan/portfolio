"""Backend engineering articles, appended to POSTS by blog_content.py. Every code sample is taken from the
Freelance Growth Engine (Laravel 13, private repository) or the public DevDesk (Symfony 7.4) repository."""
import html as _h


def C(s):
    return "<pre><code>" + _h.escape(s.strip("\n"), quote=False) + "</code></pre>"


POSTS = [
    dict(
        slug="ssrf-safe-url-fetching-php",
        title="SSRF-Safe URL Fetching in PHP: Validate Every Hop and Pin the IP",
        meta="Fetching user-supplied URLs is an SSRF risk. Allow only public IPs, re-check every redirect and pin the resolved address with CURLOPT_RESOLVE.",
        lead="The moment your app fetches a URL that a user typed, it becomes a proxy into your own network. Here is the guard I use in a Laravel website scanner: strict URL rules, a public-IP-only check, manual redirects and DNS pinning.",
        cover="growth-engine", tag="Security", read=8, date="2026-11-25",
        related_service="laravel-development", related_case="freelance-growth-engine-laravel",
        body="""
<h2>What SSRF is, in one paragraph</h2>
<p>Server-side request forgery (SSRF) happens when an attacker makes your server request a URL of their choosing. If your code fetches <code>http://169.254.169.254/latest/meta-data/</code> for them, you may hand over cloud credentials. If it fetches <code>http://localhost:6379</code>, you may let them poke an internal service. Any feature that fetches a URL, such as link previews, webhooks, importers or a website scanner, needs a guard.</p>
<p>I built one for the scanner inside my Freelance Growth Engine, which fetches the public websites of businesses. It is a single class, <code>SafeUrlGuard</code>, plus a fetcher that refuses to trust anything the guard has not just approved.</p>
<h2>Step 1: be strict about the URL itself</h2>
<p>Reject what you do not need before you resolve anything. The guard allows only <code>http</code> and <code>https</code>, ports 80 and 443, no embedded credentials, no control characters and a sane length:</p>
""" + C("""
$scheme = strtolower($p['scheme']);
if (! in_array($scheme, ['http', 'https'], true)) {
    throw new UnsafeUrlException('Only http and https URLs are allowed.');
}
if (isset($p['user']) || isset($p['pass'])) {
    throw new UnsafeUrlException('URLs with credentials are not allowed.');
}
$port = $p['port'] ?? ($scheme === 'https' ? 443 : 80);
if (! in_array($port, [80, 443], true)) {
    throw new UnsafeUrlException('Only ports 80 and 443 are allowed.');
}
""") + """
<p>Hostnames get the same treatment: <code>localhost</code>, suffixes like <code>.local</code>, <code>.internal</code> and <code>.lan</code>, and anything that is not a well-formed domain are refused.</p>
<h2>Step 2: resolve the host and require public IPs only</h2>
<p>Checking the hostname string is not enough, because an attacker can register <code>evil.example</code> and point it at <code>10.0.0.5</code>. Resolve it yourself (A and AAAA records) and check <strong>every</strong> address it returns:</p>
""" + C("""
foreach ($ips as $ip) {
    if (! self::isPublicIp($ip)) {
        throw new UnsafeUrlException('Host resolves to a non-public address.');
    }
}

public static function isPublicIp(string $ip): bool
{
    if (! filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE)) {
        return false;
    }
    foreach (self::EXTRA_BLOCKED as $cidr) {
        if (self::inCidr($ip, $cidr)) {
            return false;
        }
    }
    return true;
}
""") + """
<p>PHP's <code>FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE</code> does most of the work, but not all of it. I add an explicit list of ranges it does not reliably cover:</p>
""" + C("""
'100.64.0.0/10',   // carrier-grade NAT
'::ffff:0:0/96',   // IPv4-mapped IPv6
'64:ff9b::/96',    // NAT64
'2002::/16',       // 6to4
'fc00::/7',        // unique local
'fe80::/10',       // link-local
'224.0.0.0/4', 'ff00::/8', // multicast
""") + """
<p>The IPv4-mapped entry matters: <code>http://[::ffff:127.0.0.1]/</code> is loopback wearing an IPv6 costume.</p>
<h2>Step 3: pin the resolved IP so DNS cannot change its mind</h2>
<p>There is still a gap. You resolved <code>example.com</code> to a public IP and approved it, then your HTTP client resolves it again to connect. A hostile DNS server can answer differently the second time (DNS rebinding) and send you to <code>127.0.0.1</code>. The fix is to make the client connect to the IP you already checked. With cURL that is <code>CURLOPT_RESOLVE</code>:</p>
""" + C("""
$info = $this->guard->check($current); // returns host, port and the approved ip

$response = Http::withOptions([
    'allow_redirects' => false,
    'curl' => [CURLOPT_RESOLVE => ["{$info['host']}:{$info['port']}:{$info['ip']}"]],
])->timeout((int) config('scanner.timeout'))->get($current);
""") + """
<p>One practical gotcha from building this: do not set Guzzle's <code>stream</code> option. It switches to the stream handler, which cannot pin DNS, and the pinning silently stops working.</p>
<h2>Step 4: follow redirects by hand</h2>
<p>A public URL can answer with <code>302 Location: http://127.0.0.1/admin</code>. That is why the code above sets <code>allow_redirects</code> to false. The fetcher follows redirects in its own loop, runs the full guard on every hop, and gives up after a configured number of hops:</p>
""" + C("""
for ($hop = 0; $hop <= (int) config('scanner.max_redirects'); $hop++) {
    $info = $this->guard->check($current);   // every hop is re-validated
    // ... pinned request, capped download ...
    // if the response is a redirect: resolve the Location, loop again
}
return new FetchResult($url, $current, error: 'connection', errorDetail: 'too_many_redirects');
""") + """
<h2>Step 5: bound everything else</h2>
<ul class="check-list">
<li><strong>Size:</strong> download into a capped sink so a multi-gigabyte response cannot fill memory or disk.</li>
<li><strong>Time:</strong> set both a connect timeout and a total timeout.</li>
<li><strong>Politeness:</strong> a per-host throttle, and respect <code>robots.txt</code>.</li>
<li><strong>Read-only:</strong> the scanner only issues GET requests and never submits forms.</li>
</ul>
<h2>Test the ugly cases</h2>
<p>A guard is only as good as the inputs you tried to break it with. The unit test uses a Pest dataset of hostile URLs and asserts that each one throws:</p>
""" + C("""
it('blocks unsafe URLs', function (string $url) {
    (new SafeUrlGuard(fn () => ['93.184.216.34']))->check($url);
})->throws(UnsafeUrlException::class)->with([
    'file scheme'       => 'file:///etc/passwd',
    'credentials'       => 'http://user:pass@example.com/',
    'odd port'          => 'http://example.com:8080/',
    'metadata'          => 'http://169.254.169.254/latest/meta-data/',
    'cgnat'             => 'http://100.64.0.1/',
    'ipv6 loopback'     => 'http://[::1]/',
    'ipv4-mapped ipv6'  => 'http://[::ffff:127.0.0.1]/',
    'decimal ip'        => 'http://2130706433/',
    'newline injection' => "http://example.com/\\r\\nHost: evil",
]);
""") + """
<p>Note the resolver is injected as a closure, so the tests never touch real DNS. That keeps them fast and deterministic.</p>
<h2>Checklist</h2>
<ul class="check-list">
<li>Allow-list schemes and ports; refuse credentials and control characters</li>
<li>Resolve the host yourself and require every address to be public</li>
<li>Block the ranges PHP's filter flags miss (CGNAT, IPv4-mapped, NAT64, 6to4)</li>
<li>Pin the approved IP so DNS rebinding cannot swap it</li>
<li>Follow redirects manually and re-validate each hop</li>
<li>Cap download size and time, and test with a dataset of hostile URLs</li>
</ul>
<p>This guard is part of a larger system, described in the <a href="/projects/freelance-growth-engine-laravel">Freelance Growth Engine case study</a>. If you need features that fetch URLs built safely, see my <a href="/services/laravel-development">Laravel development service</a>.</p>
""",
    ),
    dict(
        slug="single-send-gate-automated-email",
        title="One Send Gate: Making Automated Email Safe by Design in Laravel",
        meta="Put every rule that can stop an email in one SendGate class, collect all reasons, default to dry-run and add a kill switch, and automated email stays safe.",
        lead="Automated outreach is easy to build and easy to get wrong. The safest design I have found is a single choke point that every email must pass, with a dry-run default and a global kill switch. Here is how it works in Laravel.",
        cover="growth-engine", tag="Architecture", read=8, date="2026-11-25",
        related_service="laravel-development", related_case="freelance-growth-engine-laravel",
        body="""
<h2>The problem with scattered checks</h2>
<p>In my Freelance Growth Engine, emails go to businesses whose problems the app found on their public websites. The risks are real: emailing someone twice, emailing someone who asked to stop, sending at 3 a.m. their time, or sending a draft nobody approved. If those rules live in five different places, one forgotten <code>if</code> eventually becomes a bad email.</p>
<p>So every send, whether a dry run or live, goes through one class. Its doc comment says it plainly: the one place that decides whether an email may leave the system, and it sends nothing itself.</p>
<h2>Collect every reason, do not stop at the first</h2>
<p>The gate's <code>check()</code> returns a result that holds <strong>all</strong> the reasons an email is blocked, not only the first one. That matters for the audit trail: when you look at a skipped email later you see everything that was wrong, not just the first failure.</p>
""" + C("""
public function check(OutboundEmail $e, ?CarbonImmutable $nowUtc = null): GateResult
{
    $r = [];

    if (EmailSettings::killSwitch()) {
        $r['kill_switch'] = 'The global send switch is OFF (emergency stop).';
    }
    if ($e->status !== 'approved') {
        $r['status'] = "Email status is “{$e->status}”, not approved.";
    }
    if (InboundEmail::where('lead_id', $lead->id)->where('is_automatic', false)->exists()) {
        $r['replied'] = 'This person has replied, so no further automatic email is allowed.';
    }
    if (Suppression::isSuppressed($e->to_email)) {
        $r['suppressed'] = 'The recipient is on the suppression list.';
    }
    // ... more rules ...

    return new GateResult($r);
}
""") + """
<h2>What the gate checks</h2>
<ul class="check-list">
<li><strong>Emergency stop:</strong> a global kill switch that blocks everything instantly.</li>
<li><strong>Approval state:</strong> only emails a human approved can pass; follow-ups only after a real earlier send.</li>
<li><strong>Replies:</strong> if the person ever replied, automatic email stops.</li>
<li><strong>Verified recipient:</strong> the address must be published on the business's own contact page, so guessed addresses never receive mail.</li>
<li><strong>Suppression list:</strong> addresses and domains that opted out or bounced.</li>
<li><strong>Duplicates:</strong> no second initial email to the same lead, service or address within 30 days.</li>
<li><strong>Market and window:</strong> outreach must be enabled for that market, and the send must fall inside business hours in the recipient's timezone.</li>
<li><strong>Limits and pacing:</strong> a global daily cap, a per-campaign cap and a minimum gap between sends.</li>
<li><strong>Compliance checker:</strong> the email text is re-checked at send time, not only when it was drafted.</li>
<li><strong>Sender identity:</strong> your name and location must be set, because every email carries them.</li>
</ul>
<h2>Distinguish "never" from "not yet"</h2>
<p>Some failures are permanent and some are temporary. A DNS blip while checking the recipient's mail domain should not condemn the email forever, so the gate treats that single case as "will retry" instead of a hard fail:</p>
""" + C("""
if ($failed === ['Recipient domain can receive mail']) {
    $r['mail_dns'] = 'Could not confirm the recipient domain receives mail (DNS); will retry.';
} else {
    $r['compliance'] = 'The email no longer passes the compliance checks.';
}
""") + """
<h2>Defaults that fail safe</h2>
<ul class="check-list">
<li><strong>Dry-run by default.</strong> The system records exactly what it would send, so you can read the evidence before anything leaves.</li>
<li><strong>Live sending needs a typed confirmation</strong> and prerequisites: SMTP configured, a sender identity, a test address, a market with outreach enabled and a recorded dry run.</li>
<li><strong>Replies never trigger an automatic response.</strong> A positive reply creates a task for a human.</li>
</ul>
<h2>Make the rule testable</h2>
<p>A single choke point is only valuable if nothing can go around it. The test suite includes a test asserting that no other code path touches the mail provider, plus tests for each gate rule: suppression, duplicates, windows, limits and the kill switch. The project's full suite is 610 passing tests.</p>
<h2>The takeaway</h2>
<p>When an action is hard to undo, centralise the decision. One class that every send must pass makes the rules easy to read, easy to test and impossible to forget. Collect all failure reasons, separate temporary from permanent ones, and make the safe behaviour the default.</p>
<p>The wider system, including website scanning, scoring, drafting and reply handling, is in the <a href="/projects/freelance-growth-engine-laravel">Freelance Growth Engine case study</a>. For backends built with this kind of care, see my <a href="/services/laravel-development">Laravel development service</a>.</p>
""",
    ),
    dict(
        slug="symfony-workflow-state-machine-sla-helpdesk",
        title="A Symfony State Machine and SLA Clock for Helpdesk Tickets",
        meta="Model ticket status as a Symfony state machine, guard access with a Voter and run an SLA checker that notifies once. Code from the DevDesk helpdesk.",
        lead="A helpdesk ticket should not jump from closed to in-progress, and an SLA breach should notify an agent once, not every minute. Here is how DevDesk, a Symfony 7.4 helpdesk, handles both with a state machine, a Voter and a small service.",
        cover="devdesk", tag="Symfony", read=7, date="2026-11-25",
        related_service="rest-api-development", related_case="devdesk-symfony-helpdesk",
        body="""
<h2>Status as a state machine, not a string</h2>
<p>If a ticket's status is just a column that any code can set, you get impossible histories: a ticket marked closed and then started again with no reopen, or a customer closing a ticket that was never resolved. A state machine makes the allowed moves explicit and refuses the rest. Symfony's Workflow component does this in configuration:</p>
""" + C("""
framework:
    workflows:
        ticket_status:
            type: state_machine
            marking_store:
                type: method
                property: status
            supports:
                - App\\Entity\\Ticket
            initial_marking: open
            places: [open, in_progress, resolved, closed]
            transitions:
                start:
                    from: open
                    to: in_progress
                resolve:
                    from: [open, in_progress]
                    to: resolved
                close:
                    from: resolved
                    to: closed
                reopen:
                    from: [resolved, closed]
                    to: open
""") + """
<p>The whole lifecycle is readable in twenty lines: <code>open</code>, <code>in_progress</code>, <code>resolved</code>, <code>closed</code>, and a <code>reopen</code> that returns a resolved or closed ticket to <code>open</code>. Code asks the workflow whether a transition is allowed instead of re-implementing the rules in controllers.</p>
<h2>Who may do what: a Voter</h2>
<p>The state machine says which moves are possible. A Voter says who may attempt them. DevDesk's <code>TicketVoter</code> expresses the access rules in one place:</p>
<ul class="check-list">
<li><strong>Customers</strong> can view their own tickets, and comment only while a ticket is still active.</li>
<li><strong>Agents</strong> can work tickets assigned to them or still unassigned.</li>
<li><strong>Admins</strong> can do everything.</li>
</ul>
""" + C("""
return match ($attribute) {
    self::VIEW => $isOwner,
    self::COMMENT => $isOwner && $subject->getStatus()->isActive(),
    default => false,
};
""") + """
<p>Because customers can never reach <code>MANAGE</code>, they cannot assign tickets or change priority, however they craft a request. Controllers call <code>denyAccessUnlessGranted()</code> and stay thin.</p>
<h2>An SLA clock that notifies exactly once</h2>
<p>Each priority has a first-response deadline. The first public agent reply stops the clock. A console command, or a protected cron endpoint on serverless hosting, looks for tickets that missed the deadline and notifies agents. The important detail is the order of operations:</p>
""" + C("""
public function run(?DateTimeImmutable $now = null): int
{
    $breaches = $this->tickets->findNewSlaBreaches($now ?? new DateTimeImmutable());

    foreach ($breaches as $ticket) {
        $ticket->markSlaBreachNotified();
        $this->em->flush(); // flag first so a failing dispatch never re-notifies in a loop
        $this->bus->dispatch(new TicketSlaBreached((int) $ticket->getId()));
    }

    return \\count($breaches);
}
""") + """
<p>The ticket is flagged as notified and flushed <em>before</em> the message is dispatched. If dispatching fails, the worst outcome is one missed notification that you can see in the logs, rather than the same alert firing on every run. Choosing which failure you can live with is the real design decision here.</p>
<h2>Do the slow part asynchronously</h2>
<p>The actual email goes through Symfony Messenger on a Doctrine transport, with retries and a failure transport. The request that creates a ticket does not wait for a mail server. This is also what makes the SLA command safe to run often.</p>
<h2>Keep it honest with tests and static analysis</h2>
<p>DevDesk has PHPUnit unit and functional tests (the database is rolled back per test) and runs PHPStan at level 8, PHP-CS-Fixer and <code>composer audit</code> in GitHub Actions. A state machine is easy to test: assert that each allowed transition works and each forbidden one is refused.</p>
<h2>Checklist</h2>
<ul class="check-list">
<li>Model lifecycle as a state machine so impossible moves are rejected centrally</li>
<li>Put authorization in a Voter, not scattered across controllers</li>
<li>Flag before you notify, so a failure cannot cause an alert loop</li>
<li>Send email through a queue with retries and a failure transport</li>
<li>Run static analysis and tests in CI on every push</li>
</ul>
<p>Read the full write-up, run the app with Docker, or try the demo in the <a href="/projects/devdesk-symfony-helpdesk">DevDesk case study</a>. If you need a PHP backend with this kind of structure, see my <a href="/services/rest-api-development">REST API development service</a>.</p>
""",
    ),
]
