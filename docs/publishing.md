# Publishing

Off by default, never automatic. **Tested against simulated platforms only: no real account has been connected.**

An upload needs all of these:

1. The quality report has no failures.
2. You approved this exact video and this exact metadata. Changing either voids the approval.
3. The platform is `enabled` in `config/publishing.yaml`, with the new channel's `account_id`.
4. The platform confirms the credentials belong to that account, and it is not in `never_publish_to`. **Add your older channels' IDs there.**
5. You type `PUBLISH ep_001` and approve the `publication` environment.

Each upload is recorded before it starts. An interrupted one resumes the same upload session. If the outcome is unknown, the studio stops and asks you to look, because a repeat is worse than a delay.

## Approving

```bash
python -m studio approve <episode> --out <folder> --reviewer "Anil" --metadata <file> --yes-to-all-human-checks
gh release upload ep_001-r12 <folder>/approval.json --repo <your vault>
```

```yaml
# metadata/ep_001.yaml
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
