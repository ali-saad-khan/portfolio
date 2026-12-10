"""YouTube Data API article, appended to POSTS by blog_content.py. Written from my own upload pipeline;
the channel name, video ids and server details are deliberately left out."""
import html as _h


def C(s):
    return "<pre><code>" + _h.escape(s.strip("\n"), quote=False) + "</code></pre>"


POSTS = [
    dict(
        slug="youtube-data-api-traps-uploads-playlist-videos-update",
        title="Four YouTube Data API Traps I Hit Running a Scheduled Upload Pipeline",
        meta="The uploads playlist omits videos, videos.update clears fields you leave out, a flag you cannot read is not a flag that is lost, and a token refresh can narrow your saved scopes. What each one cost me and the check that catches it.",
        lead="I run a small YouTube channel through a queue file, an hourly cron job and the Data API v3. Over six weeks it uploaded 197 videos, and four things about the API cost me time. One of them made me raise a false alarm, which I tell here because it is the useful part.",
        cover="n8n-flow", tag="Automation", read=6,
        related_service="workflow-automation", related_case="yt-preflight-youtube-upload-linter",
        body="""
<p>The setup: a JSON queue of videos, a script that uploads them on a schedule from a small server, and a handful of audit scripts that compare the queue with what YouTube actually holds. Everything below is from that pipeline. Where I rely on the API reference rather than my own observation, I say so.</p>
<h2>1. The uploads playlist is not a complete list of your videos</h2>
<p>Every channel has an uploads playlist, and it looks like the obvious way to list every video. Mine returned 197 entries across four pages, but only 138 distinct video ids: some entries were duplicates and some videos were simply absent.</p>
<p>I trusted the list. A script compared the 106 videos my queue said were uploaded with it and reported 47 as missing. I decided they had gone to a different channel, wrote that up and told the channel's owner. It was wrong. Asking YouTube for the 106 ids directly with <code>videos.list</code> returned all of them, on the right channel. The owner had counted 188 Shorts and 9 videos in Studio, which is the 197 the playlist reported, and that mismatch with my 138 was the clue I walked past.</p>
""" + C("""
# Prove a video exists by asking for it, not by looking for it in a list.
ids = queue_video_ids                      # up to 50 per call
found = set()
for i in range(0, len(ids), 50):
    r = youtube.videos().list(part="id,status", id=",".join(ids[i:i+50])).execute()
    found |= {v["id"] for v in r.get("items", [])}
missing = set(ids) - found                 # only these are really missing
""") + """
<p><strong>The check:</strong> to prove a video exists, look up its id. Treat the playlist as a convenience view, and reconcile any count that does not match before drawing a conclusion. I fixed my own audit tool the same way: it now looks queue ids up directly and says when the playlist listing is incomplete.</p>
<h2>2. <code>videos.update</code> clears what you leave out</h2>
<p>The reference for <a href="https://developers.google.com/youtube/v3/docs/videos/update" rel="noopener">videos.update</a> is explicit about this, and it is easy to skim past. When you update a part, properties you omit are cleared or reset: <code>snippet.description</code> and <code>snippet.tags</code> are cleared, <code>snippet.defaultAudioLanguage</code> goes back to a default, and in <code>status</code> the <code>embeddable</code> and <code>publicStatsViewable</code> flags reset to false and the licence resets to the standard one. Updating the snippet also requires both <code>title</code> and <code>categoryId</code>.</p>
<p>So to change one field you read the whole part, change that field, send the whole part back and read it again to compare.</p>
""" + C("""
v = youtube.videos().list(part="snippet", id=video_id).execute()["items"][0]["snippet"]
keep = ("title", "description", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage")
snippet = {k: v[k] for k in keep if k in v}
snippet["tags"] = new_tags                 # the one thing I mean to change
youtube.videos().update(part="snippet", body={"id": video_id, "snippet": snippet}).execute()
""") + """
<p>I used this recipe to add tags to five Shorts. Afterwards the title, description, category, visibility, schedule and made-for-kids setting were all unchanged. One more detail: my first read-back showed no tags at all. The change appeared on a second read about twenty seconds later, so compare after a short wait, not immediately.</p>
<h2>3. A field you cannot read is not necessarily a field you lost</h2>
<p><code>status.containsSyntheticMedia</code>, the &ldquo;altered or synthetic content&rdquo; disclosure that Studio now shows under <strong>AI use</strong>, is in the video resource but never came back on any read I made. My audit compared the queue (which marked 81 videos as synthetic) with YouTube and reported 81 mismatches. That was the API's silence, not a finding.</p>
<p>I then talked myself into a worse story: an old rescheduling script had rebuilt the <code>status</code> part from a read, and since the read never contains the flag, the script must have wiped it. It had not. The reference says that omitting <code>status.containsSyntheticMedia</code> preserves the existing value (the same goes for <code>privacyStatus</code> and <code>selfDeclaredMadeForKids</code>), and the channel owner checked two videos in Studio, one old and one I had set deliberately. Both showed <strong>AI use: Yes</strong>.</p>
<p><strong>The lesson is narrower than &ldquo;be careful&rdquo;:</strong> I had the right worry and the wrong evidence. The reference answered the question in one paragraph, and a two-minute look in Studio confirmed it. Read the update-semantics paragraph before inventing a failure mode, and check a sample in the real UI for anything the API will not show you.</p>
<h2>4. A token refresh can quietly narrow your saved scopes</h2>
<p>My app stores an OAuth token file with the scopes it was authorised for. A read-only script loaded that file asking for narrower scopes, and on the next token refresh the library saved those narrower scopes back over the file. The scope needed to edit video metadata silently disappeared, and the next write was refused. This is what I saw in my setup with the standard Google auth library, so test it in yours.</p>
<p>The fix is to keep the scopes recorded at authorisation whenever a refresh rewrites the file, and to cover it with a regression test: refresh a token requested with fewer scopes, then assert the saved file still lists the original ones.</p>
<h2>What these have in common</h2>
<p>Three of the four are the same mistake: treating silence as an answer. A video absent from a list, a field absent from a response, a scope absent from a file. In each case the right move was a direct check of the specific thing: look up the id, read the reference, open Studio, assert on the saved file.</p>
<p>I turned the checks I wished I had had into a free tool, <a href="/projects/yt-preflight-youtube-upload-linter">yt-preflight</a>, which includes a read-only channel audit that looks ids up directly. The code for the examples above is small enough to copy; the habit is the valuable part.</p>
<h2>Working with me</h2>
<p>I build and audit automation around APIs like this one, including queues, schedulers and the checks that stop them lying to you. See my <a href="/services/workflow-automation">workflow automation service</a> and my <a href="/projects">open-source projects</a>, or <a href="/contact">get in touch</a>.</p>
"""
    ),
]
