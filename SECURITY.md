# Security

## Reporting a problem

If you find a way GetClip could harm the people who use it (for example, a video or link that makes it run something, write files where it shouldn't, or install a fake update), please report it privately instead of opening a public issue:

1. Go to the repository's **Security** tab.
2. Click **Report a vulnerability**.

Please include the steps to reproduce it. You'll get a reply, and the fix will go out in a new release, which GetClip offers to everyone through its update check.

## What GetClip does to stay safe

- It only downloads from YouTube, TikTok, Instagram and Twitch, and only loads yt-dlp's code for those sites.
- Text from videos, such as titles, is never run as part of a command.
- Updates only come from this repository's GitHub releases, and each download is checked against the SHA-256 checksum GitHub publishes before it's installed. Nothing is installed until you click **Update now**.
- Releases are built by GitHub Actions from this repository's code, with every package and action pinned to an exact version, and the build steps can't change the repository.
