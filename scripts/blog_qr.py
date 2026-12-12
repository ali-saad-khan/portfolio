"""QR registration to Google Sheets article, appended to POSTS by blog_content.py. Written from a real build
(Next.js + Google Apps Script). No client, venue, person or sheet details are included."""
import html as _h


def C(s):
    return "<pre><code>" + _h.escape(s.strip("\n"), quote=False) + "</code></pre>"


REPO = "https://github.com/ali-saad-khan/gaming-zone-registration"

POSTS = [
    dict(
        slug="qr-registration-form-nextjs-google-sheets-apps-script",
        title="QR Code Registration Form to Google Sheets: Next.js and Apps Script, Done Safely",
        meta="Build a QR code registration form that saves to a private Google Sheet with Next.js and Apps Script: formula-injection protection, duplicate protection and honest rate limiting.",
        lead="A QR code on a table, a form on a phone, one new row in a Google Sheet. It sounds like an afternoon job, and it is, until you ask what happens when someone types =HYPERLINK() into the name field, taps Submit twice, or the sheet is briefly unavailable. Here is how I built it so those cases are handled.",
        cover="qr-registration", tag="Next.js", read=9,
        related_service="qr-registration-forms", related_case="qr-registration-portal-google-sheets",
        body="""
<h2>What I built</h2>
<p>A small Next.js app for venues that want customers to register by scanning a QR code: a mobile form (name, phone, email, optional marketing consent), a thank-you page, and a Google Sheet that receives one row per registration. No database, no login, no paid service. The code is open source: <a href="https://github.com/ali-saad-khan/gaming-zone-registration" rel="noopener">gaming-zone-registration</a>. I built it as a template for a gaming-zone style use case, so the venue name is a setting and the logo is a placeholder.</p>
<h2>Why Apps Script instead of the Sheets API</h2>
<p>There are two sensible ways to write to a sheet from a server. The Google Sheets API with a service account needs a Cloud project, an enabled API, a private key to guard, and the sheet shared with a robot email. Google Apps Script needs a script pasted into the sheet and deployed as a web app that runs as the sheet owner.</p>
<p>For one form and one sheet, Apps Script is less to set up and less to leak: the only secret is a shared string, and the sheet stays private in the owner's own account. The trade-off is that a web app has to be reachable by "Anyone" so your server can call it. A long URL is not protection. The script therefore refuses every request that does not carry the shared secret, compares it in constant time, and answers a plain GET with nothing useful:</p>
""" + C("""
function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    var body = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    var secret = PropertiesService.getScriptProperties().getProperty('SHARED_SECRET');
    if (!secret || !safeEqual_(String(body.secret || ''), secret)) {
      return json_({ ok: false, error: 'unauthorized' });
    }
    // ... validate shape, take the lock, append one row ...
    return json_({ ok: true });
  } catch (err) {
    return json_({ ok: false, error: 'server_error' }); // never echo internals back
  }
}
""") + """
<p>Apps Script cannot read request headers, so the secret travels in the JSON body. The Next.js route handler is the only caller, so the secret never reaches a browser. It lives in server-side environment variables, never in a <code>NEXT_PUBLIC_</code> variable.</p>
<h2>Success only after a confirmed save</h2>
<p>The customer should see the thank-you page only if the row exists. The browser posts to the app's own <code>/api/register</code>; that handler validates, calls Apps Script, and returns success only when the script answers <code>{ok: true}</code>. Any other answer, a timeout or a 5xx becomes an error message. One automatic retry is safe because every request carries a dedupe key (more below).</p>
<p>The thank-you page itself is gated by an HttpOnly cookie that the handler sets only after a confirmed save. Typing the URL directly sends you back to the form. The cookie holds no personal data, and no name, phone or email ever goes into a URL.</p>
<h2>Formula injection</h2>
<p>A spreadsheet treats a cell that starts with <code>=</code>, <code>+</code>, <code>-</code> or <code>@</code> as a formula. A public form is exactly where someone will test that. I defend in two places. The server prefixes risky values with a single quote, and the script writes every data column as plain text:</p>
""" + C("""
export function neutralizeFormula(value: string): string {
  return /^[=+\\-@\\t\\r]/.test(value) ? `'${value}` : value;
}

// A phone number may legitimately start with "+". Validation has already
// limited it to digits, so a clean +digits number is kept as is.
export function sanitizePhone(phone: string): string {
  return /^\\+\\d+$/.test(phone) ? phone : neutralizeFormula(phone);
}
""") + """
<p>I tested this on the live deployment with a name of <code>=HYPERLINK(...)</code>. The sheet showed it as text, not as a link.</p>
<p>The phone rule exists because of a bug I introduced and caught. My first version of the script applied the same guard to every column, which would have put an apostrophe in front of every <code>+92...</code> style number. Reading the script back before pasting it showed the mismatch with the server, so the script now follows the same rule.</p>
<h2>Duplicate submissions, in two layers</h2>
<p>Customers double-tap, refresh, or press Back and submit again. Two layers handle it. In the app, the button is disabled while sending, each form load gets a one-time token, and a short-lived in-memory record (stored as hashes, never the personal data) recognises the same token or the same email and phone. Because serverless instances come and go, that memory is only a first line. The second layer is global: the dedupe key goes to Apps Script, which remembers it in its cache for six hours and answers "already saved" instead of writing a second row. That is also what makes the single retry safe.</p>
<p>I checked it on the live site: the same form sent twice produced one row.</p>
<h2>Rate limiting, honestly</h2>
<p>A public form needs some protection from floods, and a free setup has no shared storage. The limiter in this project is in memory, per server instance. On Vercel, many instances can exist and they are recycled, so it slows a casual spammer or a stuck retry loop but is <strong>not</strong> a global limit, and the README says so. A hidden honeypot field, a same-origin check, a 4 KB body limit and server-side validation add cheap layers; there is no CAPTCHA. A real global limit needs shared storage such as Redis, which I left out on purpose.</p>
<p>One practical detail: customers sitting on a venue's own Wi-Fi share a single public IP address. My first limit of five requests per ten minutes could have locked out genuine customers on a busy night, so it is 30 per ten minutes and a documented constant.</p>
<h2>The QR code</h2>
<p>A small script builds a print-ready SVG and a 2000 px PNG from the deployed URL, and it refuses to run for <code>localhost</code>, private addresses or plain <code>http</code>, so a code pointing at a development address never gets printed:</p>
""" + C("""
npm run qr -- https://your-zone.example
# qr/registration-qr.svg  (vector, for the printer)
# qr/registration-qr.png  (2000 x 2000 px)
""") + """
<p>Print it at least 3 by 3 cm with the white border intact, and scan the printed copy with two phones before it goes on a table.</p>
<h2>Testing without touching a real sheet</h2>
<p>The suite has 44 tests on Vitest, and Google is mocked everywhere: valid rows (UTC timestamp, server-generated ID), missing and invalid fields, over-long input, a rejected write, an unreachable script and one that recovers after a failure, duplicates (same form, same details, two at once), formula injection, rate limiting, oversized or cross-site requests, and that responses and logs never contain personal data. Lint, type checking and a production build pass too.</p>
<h2>Things worth knowing before you use it</h2>
<ul>
<li>Apps Script adds one to three seconds per submission and has daily quotas, which a venue's volume should not approach. Check Google's current quota page for your account type.</li>
<li>The "Anyone" web app is protected by the shared secret alone. Rotate it if it leaks.</li>
<li>You are collecting personal data: keep the consent checkbox unchecked by default, state what you use the data for, and honour deletion requests. The app logs only an error category, never a name, phone or email.</li>
<li>Vercel's free tier is for non-commercial use. A paying client's version belongs on a paid plan or the client's own account.</li>
</ul>
<h2>Want one for your venue or event?</h2>
<p>This is a template I can adapt: your name and logo, your sheet in your own Google account, a QR code for your tables, and a short handover so you can run it yourself. See the <a href="/services/qr-registration-forms">QR registration form service</a> or the <a href="/projects/qr-registration-portal-google-sheets">case study</a>.</p>
""",
    ),
]
