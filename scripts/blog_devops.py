"""Deployment article, appended to POSTS by blog_content.py. Written from a real staging deployment of a
private Laravel + Angular platform; the client, host names, IPs and data are deliberately left out."""
import html as _h


def C(s):
    return "<pre><code>" + _h.escape(s.strip("\n"), quote=False) + "</code></pre>"


POSTS = [
    dict(
        slug="deploy-laravel-angular-vps-lemp-runbook",
        title="Deploying a Laravel + Angular App to a 4 GB VPS: A LEMP Runbook and the Traps That Bite",
        meta="A repeatable nginx, PHP-FPM and MySQL runbook for a Laravel app with an Angular admin on a small VPS, plus the env(), uploads, config cache and dump-import traps that break it.",
        lead="A staging server does not need Kubernetes. A plain Ubuntu VPS with nginx, PHP-FPM and MySQL is enough, if you script it and know where Laravel apps quietly break. Here is the runbook I use and the seven traps it already handles.",
        cover="laravel-code", tag="DevOps", read=8,
        related_service="production-debugging", related_case="practical-meal-subscription-backend",
        body="""
<h2>The setup in one paragraph</h2>
<p>The app is a Laravel backend that renders the public website with Blade and exposes a JSON API, plus an Angular admin panel that is built into <code>public/backend</code> and calls <code>/api</code> on the same origin. Because the admin is just static files, there is nothing to split: one server, one nginx site. The runbook targets a small Ubuntu 24.04 VPS (a 4 GB RAM budget) running nginx, PHP 8.3-FPM and MySQL 8. No Redis, because cache and sessions use files and the queue driver is <code>sync</code>. No Docker, because one app on one box does not need it. No CI pipeline either: I build the admin on my machine and rsync it.</p>
<p>The generic version of these scripts is open source: <a href="https://github.com/ali-saad-khan/laravel-lemp-staging-kit" rel="noopener">laravel-lemp-staging-kit on GitHub</a> (MIT). Read the <a href="/projects/laravel-lemp-staging-kit">case study</a> for the short version.</p>
<h2>Rehearse it before the server exists</h2>
<p>Every step below is a script: provision, deploy, load data, TLS, smoke test. Before I had the VPS I ran all of them inside a fresh <code>ubuntu:24.04</code> container. That caught six real bugs in the scripts themselves, which would otherwise have cost an hour each on the live box. systemd, ufw, swap and certbot cannot be tested that way, so I kept those steps tiny and obvious.</p>
<h2>Step 1: provision once</h2>
<p>Install nginx, PHP 8.3 with the extensions Laravel needs, MySQL and Composer, create a non-root <code>deploy</code> user, open only ports 22, 80 and 443, add a 2 GB swap file, and create a database with a dedicated user rather than root. The PHP-FPM pool gets its own file, and this is where the first trap lives:</p>
""" + C("""
[app]
user = www-data
group = www-data
listen = /run/php/php8.3-fpm-app.sock
chdir = /var/www/app/public      ; see trap 3
pm = dynamic
pm.max_children = 8
pm.max_requests = 500
clear_env = no
""") + """
<p>Eight workers is plenty for a staging site on 4 GB. The distribution default is smaller and a copy-pasted production value is much larger, so set it on purpose.</p>
<h2>Step 2: the nginx site</h2>
<p>Standard Laravel <code>try_files</code>, a larger body size for uploads, and a rule that keeps the Angular router working on refresh:</p>
""" + C("""
client_max_body_size 64M;

location = /backend { return 301 /backend/; }
location /backend/ { try_files $uri /backend/index.html; }

location / { try_files $uri $uri/ /index.php?$query_string; }

location ~ \\.php$ {
    include snippets/fastcgi-php.conf;   # already contains try_files, do not repeat it
    fastcgi_pass unix:/run/php/php8.3-fpm-app.sock;
}
location ~ /\\.(?!well-known) { deny all; }   # .env must never be served
""") + """
<p>If you add your own <code>try_files</code> inside the PHP location on Ubuntu, <code>nginx -t</code> fails with a "duplicate" error, because the stock snippet already has one.</p>
<h2>Step 3: deploy the code, not the machine state</h2>
<p>I rsync from my machine and exclude everything that belongs to the server: <code>.env</code>, <code>vendor</code>, <code>storage</code> and the uploads folder (which is not in git and travels separately). Then, on the server, as the deploy user:</p>
""" + C("""
composer install --no-dev -o
php artisan storage:link
php artisan view:clear && php artisan view:cache
""") + """
<p>Notice what is missing: <code>config:cache</code> and <code>optimize</code>. That is trap 1.</p>
<h2>The seven traps</h2>
<h3>1. Never cache config if any code calls env() directly</h3>
<p>Laravel only reads <code>.env</code> while it builds the config. Once the config is cached, <code>env()</code> returns <code>null</code> everywhere outside the <code>config/</code> directory. This codebase has several helpers that call <code>env()</code> themselves, so <code>php artisan optimize</code> (which caches config) would silently break payments and integrations. Cache views, leave config alone, and note it in the README so the next person does not "optimise" it.</p>
<h3>2. An empty value is not an unset value</h3>
<p>The config defaulted the asset URL to the app URL plus <code>/resources</code>. A line <code>ASSET_URL=</code> in <code>.env</code> is an empty string, not null, so the default is skipped and every stylesheet and image 404s. Comment the line out, do not leave it blank.</p>
<h3>3. Relative paths and the FPM working directory</h3>
<p>The upload helper writes to <code>./uploads</code>, relative to the process working directory. PHP-FPM's default is <code>/</code>, so uploads would land outside the web root and vanish from the site. Setting <code>chdir</code> to the public folder in the pool fixes it without touching the code.</p>
<h3>4. A missing trailing slash</h3>
<p>One helper built URLs as <code>UPLOADS_URL . 'packages/pdf/file.pdf'</code>. Without a trailing slash in the env value you get <code>/uploadspackages/pdf/file.pdf</code>. The fix is a config value with a slash and a line in the runbook, not a code change in a client project.</p>
<h3>5. Folders that git does not carry</h3>
<p>The <code>storage/framework/cache</code>, <code>sessions</code> and <code>views</code> folders are ignored by git, and a fresh server does not have them. The symptom is a 500 with "Please provide a valid cache path". The deploy script creates them and sets group ownership plus the setgid bit, so files created by the CLI and by PHP-FPM stay writable to both. The scheduler cron runs as <code>www-data</code> for the same reason.</p>
<h3>6. Importing a production dump</h3>
<p>The dump was 1.1 GB, and about 1.2 GB of the database was a single log table that staging does not need. Skipping it is easy to get wrong: the dump format writes each table's rows across many lines, so dropping lines that start with <code>INSERT INTO</code> leaves orphaned rows and the import aborts with a syntax error. What works is dropping everything between the table's <code>DISABLE KEYS</code> and <code>ENABLE KEYS</code> markers:</p>
""" + C("""
awk -v skip="access_logs" '
  BEGIN { n = split(skip, a, ","); for (i = 1; i <= n; i++) s["`" a[i] "`"] = 1 }
  skipping { if ($0 ~ /ENABLE KEYS/) { skipping = 0; print } ; next }
  /ALTER TABLE .* DISABLE KEYS/ { if ($4 in s) skipping = 1; print; next }
  { print }' dump.sql | mysql app
""") + """
<h3>7. Staging should not hold real customer data</h3>
<p>Right after the import, an SQL script replaces customer emails and phone numbers with placeholders, clears password-reset tokens, and keeps the admin accounts so I can still log in. Payment and email keys stay empty, and the log mailer is on, so nothing real can be sent from staging. The dump itself lives outside the web root and is deleted once the import is done.</p>
<h2>Verify like a user, not like a developer</h2>
<p>The last script is a smoke test that requests the home page, a package page, the blog, the admin and its login route, a stylesheet, an uploaded PDF, and logs in through the API. Checking that <code>/backend/</code> returns 200 is not enough: refresh a deep admin link, request an uploaded file, and read one page's HTML for broken asset URLs. Most of the traps above only show up there.</p>
<h2>What I would still do differently</h2>
<ul>
<li><strong>Add backups</strong> before real data lands on the box. A staging database can be rebuilt from a dump, but anything created on the server is gone with it.</li>
<li><strong>Pin versions deliberately.</strong> Ubuntu 24.04 ships PHP 8.3 and MySQL 8.0, which are stable but not the newest. Match whatever production runs, not whatever is newest.</li>
<li><strong>Test the destructive steps on a copy.</strong> Before importing prices or running a migration, dump the affected tables first. It takes seconds.</li>
</ul>
<h2>Working with me</h2>
<p>I am a freelance Laravel and PHP developer based in Karachi, working remotely with clients worldwide. If you need a Laravel app deployed, hardened or debugged on a VPS, see my <a href="/services/production-debugging">production debugging</a> service and <a href="/projects">case studies</a>, or <a href="/contact">get in touch</a>.</p>
"""
    ),
]
