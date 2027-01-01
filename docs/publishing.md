# Publishing

Automatic after your approval, never without it. **Tested against simulated platforms; the first real upload is still to come.**

## What happens

1. **Render episode** in `final` quality makes the video and opens an issue, "ep01 is ready for your approval". GitHub notifies you.
2. Watch it, read the title and description there, and comment the line it gives you, such as `APPROVE ep01 1a2b3c4d5e6f`.
3. It is uploaded as private, and YouTube makes it public at the next free evening: 7:30 pm India time, one episode an evening. Until then you can stop it in YouTube Studio. Instagram gets its own version of the video at the same time.

A picture named `episodes/thumbnails/ep01.jpg` is used as the thumbnail on both platforms. Without one, a frame of the video is used.

For a version rendered earlier, run **Ask for approval** with its release tag.

## What is refused

- a comment from anyone but the owner, or a code that does not match the exact video
- a video whose quality report has failures
- any channel other than `account_id` in `config/publishing.yaml`; the older channels are listed in `never_publish_to`
- an episode before the one it follows, and any second upload of the same episode

An upload is recorded before it starts. An interrupted one resumes. If the outcome is unknown, the studio stops and asks you to look, because a repeat is worse than a delay.

The text comes from the episode's metadata file:

```yaml
# episodes/ep_001.meta.yaml
title: "..."
description: "..."
tags: [telugu]
caption: "... #telugu"
made_for_kids: false            # your decision, required
altered_or_synthetic: false     # your decision, required
thumb_offset_ms: 4000
```

## Platform rules (read 28 December 2026)

- **YouTube API.** Google says uploads from unverified API projects created after 28 July 2020 are locked to private until the project passes an audit; one version of the same Google page says otherwise. Upload one test before relying on it. The default limit is 100 uploads a day.
- **YouTube monetisation.** Mass-produced or repetitive content is not eligible. Disclosure is required for realistic altered or synthetic content; clearly animated content is given as an example that does not need it. A cloned voice is a judgement call: read the current page.
- **Instagram.** Needs a professional account. Meta's pages give 50 or 100 API posts a day, depending on the page.

Nothing here guarantees monetisation. Read the policies again before the first upload.

[YouTube upload](https://developers.google.com/youtube/v3/docs/videos/insert) · [YouTube disclosure](https://support.google.com/youtube/answer/14328491) · [YouTube monetisation](https://support.google.com/youtube/answer/1311392) · [Instagram publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/)
