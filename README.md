<div align="center">

<img src="assets/readme/hero.jpg" alt="The GetClip logo and the words Paste a link. Get the video., next to a laptop showing the GetClip app with a YouTube video ready to download">
# GetClip

**Paste a link, get the video.** A small desktop app for saving YouTube, TikTok, Instagram and Twitch videos as MP4 or MP3, with trimming, playlists, a batch queue and a live preview.

[![Latest release](https://img.shields.io/github/v/release/GZPavlov23/getclip)](https://github.com/GZPavlov23/getclip/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/GZPavlov23/getclip/total)](https://github.com/GZPavlov23/getclip/releases)
![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**[Download for Windows](https://github.com/GZPavlov23/getclip/releases/latest/download/GetClip-Setup.exe)** · **[Download for Mac](https://github.com/GZPavlov23/getclip/releases/latest)** · [All releases](https://github.com/GZPavlov23/getclip/releases)

<img src="assets/readme/demo.gif" alt="GetClip in action: a YouTube link is pasted, the preview with thumbnail, title and duration appears, trimming is turned on with a start time of 0:30, and Download runs with a progress bar showing speed and time left until a Download finished message with Show in Finder appears" width="760">

</div>

## Why GetClip?

[yt-dlp](https://github.com/yt-dlp/yt-dlp) is one of the best tools for downloading videos, but you use it by typing commands in a terminal, and it needs ffmpeg installed separately. GetClip puts it in a normal window: paste a link, check the preview, click **Download**. ffmpeg is already included.

<img src="assets/readme/before-after.jpg" alt="Before: a terminal full of yt-dlp commands and output, ending in an error that ffmpeg wasn't found. After: the GetClip window with a pasted link, its preview and a Download button">

## Features

- **Four sites, one box.** Paste a YouTube, TikTok, Instagram or Twitch link and GetClip works out what it is.
- **See it before you save it.** The thumbnail, title and duration appear as soon as you paste.
- **MP4 or MP3.** Pick a video quality (Best, 1080p, 720p or 480p), or save just the audio.
- **Download only the part you need.** Type a start time; the end is filled in with the video's length, and GetClip warns you if a time is past the end.
- **Subtitles.** Save YouTube subtitles as `.srt` files, in English and your computer's language.
- **Whole playlists.** Paste a YouTube playlist link, untick the videos you don't want, and the rest go into the queue.
- **Queue up a batch.** Add several videos, reorder or remove them, and retry the ones that failed. The queue is still there after you quit. Every video shows its thumbnail, in the queue and in your history.
- **Stay in control.** See the download speed and time left, and cancel at any time. Half-finished files are cleaned up.
- **Plain-language errors.** "This video is private" instead of a wall of technical text.
- **Find past downloads.** Search your history and double-click a row to open its folder.
- **Name files your way.** Use `{title}`, `{channel}` and `{date}`, for example `{date}_{title}`.
- **Remembers your choices.** Format, quality, subtitles and file name stay as you last used them.
- **Nothing else to install.** ffmpeg is built in on Windows and Mac.
- **Updates itself.** When a new version is out, GetClip tells you, and **Update now** installs it and reopens the app.
- **Small comforts.** A list of recent save folders, a notification when a download finishes, messages inside the window instead of pop-ups, and dark and light mode.

<table>
  <tr>
    <td width="50%"><img src="assets/screenshots/download-light-v0.5.png" alt="Download page in light mode"></td>
    <td width="50%"><img src="assets/screenshots/playlist-v0.5.png" alt="The Choose videos window for a YouTube playlist: each video has its thumbnail, title, length and a tick, and one video is unticked"></td>
  </tr>
  <tr>
    <td align="center">Light mode</td>
    <td align="center">Picking videos from a playlist</td>
  </tr>
  <tr>
    <td><img src="assets/screenshots/queue-v0.5.png" alt="Queue page with thumbnails, and finished, downloading, waiting and failed videos"></td>
    <td><img src="assets/screenshots/history-v0.5.png" alt="History page with a search box and past downloads with their thumbnails"></td>
  </tr>
  <tr>
    <td align="center">Queue</td>
    <td align="center">History</td>
  </tr>
</table>

## How it works

<img src="assets/readme/how-it-works.jpg" alt="Four steps joined by a glowing line: Paste a link, Preview the video, Download it with a progress bar, Done with the video in a folder">

Behind the window, this is what happens:

```mermaid
flowchart LR
    A["You paste a link"] --> B{"YouTube, TikTok,<br>Instagram or Twitch?"}
    B -- No --> X["GetClip says the site<br>isn't supported"]
    B -- Yes --> C["yt-dlp reads the title,<br>length and thumbnail"]
    C --> D["You see the preview<br>and pick your options"]
    D --> E["yt-dlp downloads<br>the video"]
    E --> F["ffmpeg joins video and sound,<br>trims and converts to MP4 or MP3"]
    F --> G["The file is in your folder<br>and in your History"]
```

## Supported sites

| Site | What works |
|---|---|
| YouTube | Videos, Shorts, playlists and `youtu.be` short links |
| TikTok | Videos, including `vm.tiktok.com` short links |
| Instagram | Posts and Reels from public accounts |
| Twitch | Clips and past broadcasts (VODs), but not live streams |

GetClip refuses links from any other site. It checks the link's web address, and it only lets its download engine, yt-dlp, load the code for these four sites.

## Install

### Windows

1. Download **[GetClip-Setup.exe](https://github.com/GZPavlov23/getclip/releases/latest/download/GetClip-Setup.exe)**.
2. Double-click it and follow the steps. It doesn't ask for an administrator password, and it adds GetClip to the Start menu.

To remove GetClip later, go to **Settings → Apps → Installed apps**, find GetClip and choose **Uninstall**.

Rather not install anything? Download **[GetClip.exe](https://github.com/GZPavlov23/getclip/releases/latest/download/GetClip.exe)** instead and double-click it. It runs from wherever you put it, but takes a few seconds longer to open.

The app isn't signed, so the first time you open it Windows SmartScreen may show a warning. Click **More info → Run anyway**.

### macOS

1. From the [latest release](https://github.com/GZPavlov23/getclip/releases/latest), download the file for your Mac:
   - `GetClip-mac-apple-silicon.zip` for Macs with an M1 chip or newer
   - `GetClip-mac-intel.zip` for older Macs with an Intel processor

   Not sure which you have? Click the Apple menu → **About This Mac** and look at **Chip** or **Processor**.
2. Unzip it and drag `GetClip.app` into Applications.
3. Open it. The app isn't signed by Apple, so the first time macOS says it can't check GetClip and won't open it. Click **Done**, then open **System Settings → Privacy & Security**, scroll down to the message about GetClip and click **Open Anyway**. Confirm with your password, and GetClip opens. You only need to do this once.

   On macOS 14 (Sonoma) or older you can instead right-click the app and choose **Open → Open**.

## How to use it

1. Copy a video link and click **Paste**, or paste it into the box.
2. Check the preview, then choose **MP4** or **MP3**.
3. Optional extras:
   - To save only part of the video, turn on **Trim to part of the video** and type the start time. The end is filled in with the video's length; change it if you want to stop earlier.
   - To get subtitles, turn on **Subtitles (.srt)**. They're saved next to the video.
4. Click **Download**, or **Add to queue** to collect several videos and start them together from the Queue page.

For a YouTube playlist, paste the playlist's link (the one with `/playlist?list=` in it) and click **Choose videos…**. Click a video to leave it out, then **Download** or **Add to queue**. Every video uses the format, quality and folder you chose.

While a download runs, the bottom of the window shows its speed and time left, and **Cancel** stops it. When it finishes, click **Show in Finder** (or **Show in Explorer**) to go to the file.

On the Queue page you can move videos up and down, remove them, and **Retry failed** ones. Click a failed video to see why it failed.

## FAQ

<details>
<summary><b>An Instagram or TikTok link won't download.</b></summary>

Posts from private accounts can't be downloaded, and neither can some Reels. Check that the link opens in a browser where you're logged out.
</details>

<details>
<summary><b>A Twitch link says it's a channel.</b></summary>

GetClip downloads clips and past broadcasts (VODs), not live streams. Open the channel's **Videos** tab and copy the link of a specific VOD or clip.
</details>

<details>
<summary><b>Subtitles didn't download, or don't match my trimmed clip.</b></summary>

Not every video has subtitles. GetClip saves the uploader's subtitles if there are any, otherwise YouTube's automatic captions, in English and your computer's language. Subtitles always cover the whole video, so with a trimmed clip their times won't line up.
</details>

<details>
<summary><b>Where are my settings, history and queue kept?</b></summary>

- macOS: `~/Library/Application Support/GetClip/settings.json`
- Windows: `%APPDATA%\GetClip\settings.json`

Delete that file to reset GetClip.
</details>

<details>
<summary><b>A link that used to work has stopped working.</b></summary>

Video sites change often, and yt-dlp is updated to keep up. GetClip tells you when a new version is out, and **Update now** installs it for you. You can also download the [latest release](https://github.com/GZPavlov23/getclip/releases/latest) yourself, or, if you run from source, update with `pip install -U yt-dlp`.
</details>

<details>
<summary><b>Can I download anything with it?</b></summary>

Only download videos you have the right to save, such as your own uploads or content its owner lets you download. Check each site's terms of service.
</details>

## Privacy

GetClip has no account, no analytics and no tracking. Your settings and history stay in a file on your computer. The app only connects to:

- the site of the link you paste, to load its preview and download it
- GitHub, to see whether there's a newer GetClip: once when the app opens (you can turn this off in **Settings**) and when you click **Check for updates**. Nothing about you is sent, and an update is only downloaded when you click **Update now**.

## Run from source

You need Python 3.10 or newer. ffmpeg comes with the requirements, through the [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) package.

```bash
git clone https://github.com/GZPavlov23/getclip.git
cd getclip
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python3 main.py
```

Run the tests with:

```bash
pip install -r requirements-dev.txt
python3 -m pytest
```

## Build the apps

PyInstaller can only build an app for the system it runs on, so GitHub Actions builds all three: Windows, Mac with Apple Silicon and Mac with Intel.

**To publish a release:**

1. Change `APP_VERSION` in [`getclip/core/config.py`](getclip/core/config.py), for example to `0.5.0`.
2. Add a `**v0.5.0**` entry at the top of the [Changelog](#changelog) below.
3. Commit, then tag and push:
   ```bash
   git tag v0.5.0
   git push origin main v0.5.0
   ```

The [Build and release](.github/workflows/release.yml) workflow runs the tests, builds the three apps and publishes the release, with the changelog entry as its notes. It stops if the tag doesn't match `APP_VERSION` or the changelog has no entry for it.

**To build without releasing:** open the **Actions** tab, choose **Build and release** and click **Run workflow**. The apps are attached to the finished run.

**To build on your own computer:**
- macOS: with the virtual environment active, run `./build.sh`. It creates `dist/GetClip.app` and `dist/GetClip.zip`.
- Windows: `pip install -r requirements-build.txt`, then `pyinstaller GetClip.win.spec`. It creates `dist\GetClip.exe` and the folder `dist\GetClip\`. To make the installer as well, install [Inno Setup](https://jrsoftware.org/isinfo.php) and run `iscc /DAppVersion=0.5.0 installer\GetClip.iss`, which creates `dist\GetClip-Setup.exe`.

## Project structure

The code is split into three layers. Each layer only uses the layers listed above it.

| Folder | What's in it |
|---|---|
| [`getclip/core/`](getclip/core) | Plain data and rules: download options, link detection, trim times, plain-language error messages and the settings file. No downloading or UI. |
| [`getclip/services/`](getclip/services) | Talking to the outside world: downloading with yt-dlp, notifications, opening Finder or Explorer, and finding and installing updates from GitHub. |
| [`getclip/ui/`](getclip/ui) | The CustomTkinter window and thumbnail loading. |
| [`tests/`](tests) | pytest tests for the core and services layers. |
| [`installer/`](installer) | The Inno Setup script for the Windows installer. |
| [`scripts/`](scripts) | Helpers: `make_icon.py` draws the app icon and writes its PNG, ICNS and ICO files; `release_notes.py` turns a changelog entry into release notes. |

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/GZPavlov23/getclip/issues). If you send a pull request:

1. Keep to the layers described in [Project structure](#project-structure).
2. Add or update tests for changes in `core/` or `services/`, and check that `python3 -m pytest` passes.
3. Describe what changed and why.

## Changelog

**v0.5.1**
- **Security fix:** on Windows, a video with a specially crafted title could run commands on your PC when its download finished. Titles are now never treated as commands. Please update.
- Updates are only accepted from GetClip's own GitHub releases, and each download is checked against GitHub's published checksum before it's installed.
- Thumbnails are only loaded from web addresses, up to 10 MB.
- **Settings → Open-source licenses** lists the software included in GetClip, and its licenses now come with the app.
- Notifications no longer briefly freeze the window or flash a console window on Windows.
- Updated instructions for opening the app the first time on macOS 15 and newer.

**v0.5.0**
- **Playlists:** paste a YouTube playlist link, choose which videos you want, and they go into the queue.
- **Thumbnails** in the Queue and History lists.
- **Updates inside the app:** GetClip checks for a new version when it opens (you can turn this off in Settings) and installs it with one click.
- **A Windows installer**, `GetClip-Setup.exe`, with a Start menu shortcut and an uninstaller. The single `GetClip.exe` is still there too.
- Messages now appear inside the window instead of as pop-up dialogs.
- A new app icon.
- Fixed: the Mac app couldn't make secure connections on most Macs, so previews and downloads failed. It now brings its own list of trusted certificates.

**v0.4.0**
- **Cancel** a download or the whole queue. Half-finished files are deleted.
- The status bar shows the download speed and time left.
- The queue can be reordered, videos removed, and failed or cancelled ones retried. It's kept when you quit.
- Format, quality, subtitles and file name are remembered between downloads.
- Trimming fills in the end time from the video's length, and warns about times past the end.
- Optional subtitles, saved as `.srt` files.
- Error messages in plain language, such as "This video is private."
- ffmpeg is built into the Mac app too, so there's nothing else to install.
- A Mac build for Intel processors.
- Releases are built and published automatically when a version tag is pushed.

**v0.3.0**
- Only the four supported sites can be downloaded from. Links that just mention one of them are refused too.

**v0.2.0**
- New design: sidebar layout, a large link box with a Paste button, a preview that appears once you paste, and trim times you type in.
- Windows app, with ffmpeg built in.
- TikTok and Instagram support.
- Fixed downloads that failed without an error, and saved video as H.264 so it plays everywhere.
- The Mac app now finds ffmpeg installed with Homebrew.
- Searchable download history, filename templates, recent save folders, notifications, a dark/light switch and an update checker.

**v0.1.0**
- First release, for macOS: YouTube and Twitch, MP4 and MP3, a live preview, trimming and a queue.

## Built with

[yt-dlp](https://github.com/yt-dlp/yt-dlp) for downloading, [ffmpeg](https://ffmpeg.org) (via [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)) for joining and converting, [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) for the interface, and [PyInstaller](https://pyinstaller.org) to package the apps and [Inno Setup](https://jrsoftware.org/isinfo.php) for the Windows installer.

## License

GetClip's own code is under the [MIT License](LICENSE). The apps also include other open-source software, including FFmpeg under the GPL; see [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt) and the [licenses](licenses) folder. In the app, **Settings → Open-source licenses** shows the same list.
