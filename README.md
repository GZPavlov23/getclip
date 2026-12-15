<div align="center">

<img src="assets/icon.png" alt="GetClip logo" width="96">

# GetClip

**Paste a link, get the video.** A small desktop app for saving YouTube, TikTok, Instagram and Twitch videos as MP4 or MP3, with trimming, a batch queue and a live preview.

[![Latest release](https://img.shields.io/github/v/release/GZPavlov23/getclip)](https://github.com/GZPavlov23/getclip/releases/latest)
![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**[Download for Windows](https://github.com/GZPavlov23/getclip/releases/latest/download/GetClip.exe)** · **[Download for Mac](https://github.com/GZPavlov23/getclip/releases/latest/download/GetClip.zip)** · [All releases](https://github.com/GZPavlov23/getclip/releases)

<img src="assets/screenshots/download-dark.png" alt="GetClip's Download page in dark mode, showing a pasted YouTube link with its thumbnail, title and duration, and the format, trim and save options below" width="760">

</div>

## Features

- **Four sites, one box.** Paste a YouTube, TikTok, Instagram or Twitch link and GetClip works out what it is.
- **See it before you save it.** The thumbnail, title and duration appear as soon as you paste.
- **MP4 or MP3.** Pick a video quality (Best, 1080p, 720p or 480p), or save just the audio.
- **Download only the part you need.** Type a start and end time like `1:30` or `1:02:03`.
- **Queue up a batch.** Add several videos and download them one after another.
- **Find past downloads.** Search your history and double-click a row to open its folder.
- **Name files your way.** Use `{title}`, `{channel}` and `{date}`, for example `{date}_{title}`.
- **Small comforts.** A list of recent save folders, a notification when a download finishes, dark and light mode, and an update checker.

<table>
  <tr>
    <td><img src="assets/screenshots/download-light.png" alt="Download page in light mode"></td>
    <td><img src="assets/screenshots/queue.png" alt="Queue page with one finished, one downloading and two waiting videos"></td>
    <td><img src="assets/screenshots/history.png" alt="History page with a search box and a list of past downloads"></td>
  </tr>
  <tr>
    <td align="center">Light mode</td>
    <td align="center">Queue</td>
    <td align="center">History</td>
  </tr>
</table>

## Supported sites

| Site | What works |
|---|---|
| YouTube | Videos, Shorts and `youtu.be` short links |
| TikTok | Videos, including `vm.tiktok.com` short links |
| Instagram | Posts and Reels from public accounts |
| Twitch | Clips and past broadcasts (VODs), but not live streams |

GetClip refuses links from any other site. It checks the link's web address, and it only lets its download engine, yt-dlp, load the code for these four sites.

## Install

### Windows

1. Download **[GetClip.exe](https://github.com/GZPavlov23/getclip/releases/latest/download/GetClip.exe)**.
2. Double-click it. There's nothing to install, and ffmpeg is built in.

The app isn't signed, so the first time you open it Windows SmartScreen will show a warning. Click **More info → Run anyway**.

### macOS (Apple Silicon)

1. Install ffmpeg, which GetClip uses to join and convert video. With [Homebrew](https://brew.sh): `brew install ffmpeg`
2. Download **[GetClip.zip](https://github.com/GZPavlov23/getclip/releases/latest/download/GetClip.zip)**, unzip it and drag `GetClip.app` into Applications.
3. The app isn't signed, so the first time you open it, **right-click it → Open → Open**.

The Mac build is for Apple Silicon (M1 and newer). On an Intel Mac, [run it from source](#run-from-source).

## How to use it

1. Copy a video link and click **Paste**, or paste it into the box.
2. Check the preview, then choose **MP4** or **MP3**.
3. To save only part of the video, turn on **Trim** and type the start and end times.
4. Click **Download**, or **Add to queue** to collect several videos and start them together from the Queue page.

When a download finishes, click **Show in Finder** (or **Show in Explorer**) to go to the file.

## FAQ

<details>
<summary><b>Downloads fail on my Mac.</b></summary>

GetClip needs ffmpeg for most downloads. Install it with `brew install ffmpeg`, then reopen GetClip. It looks for ffmpeg in Homebrew's usual folders, `/opt/homebrew/bin` and `/usr/local/bin`.
</details>

<details>
<summary><b>An Instagram or TikTok link won't download.</b></summary>

Posts from private accounts can't be downloaded, and neither can some Reels. Check that the link opens in a browser where you're logged out.
</details>

<details>
<summary><b>A Twitch link says it's a channel.</b></summary>

GetClip downloads clips and past broadcasts (VODs), not live streams. Open the channel's **Videos** tab and copy the link of a specific VOD or clip.
</details>

<details>
<summary><b>Where are my settings and history kept?</b></summary>

- macOS: `~/Library/Application Support/GetClip/settings.json`
- Windows: `%APPDATA%\GetClip\settings.json`

Delete that file to reset GetClip.
</details>

<details>
<summary><b>A link that used to work has stopped working.</b></summary>

Video sites change often, and yt-dlp is updated to keep up. Download the [latest GetClip release](https://github.com/GZPavlov23/getclip/releases/latest), or, if you run from source, update with `pip install -U yt-dlp`.
</details>

<details>
<summary><b>Can I download anything with it?</b></summary>

Only download videos you have the right to save, such as your own uploads or content its owner lets you download. Check each site's terms of service.
</details>

## Privacy

GetClip has no account, no analytics and no tracking. Your settings and history stay in a file on your computer. The app only connects to:

- the site of the link you paste, to load its preview and download it
- GitHub, and only when you click **Check for updates**

## Run from source

You need Python 3.10 or newer and [ffmpeg](https://ffmpeg.org/download.html) on your PATH.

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

**macOS:** with the virtual environment active, run `./build.sh`. It creates `dist/GetClip.app` and `dist/GetClip.zip`.

**Windows:** PyInstaller can only build a Windows app on Windows. You have two options:

- **On GitHub:** open the **Actions** tab, choose **Build Windows exe** and click **Run workflow**. Pushing a tag like `v1.0.0` also starts it. The `.exe` is attached to the finished run.
- **On a Windows PC:**
  ```powershell
  pip install -r requirements.txt pyinstaller
  python scripts\fetch_ffmpeg_windows.py   # optional: bundles ffmpeg into the .exe
  pyinstaller GetClip.win.spec
  ```
  This creates `dist\GetClip.exe`.

## Project structure

The code is split into three layers. Each layer only uses the layers listed above it.

| Folder | What's in it |
|---|---|
| [`getclip/core/`](getclip/core) | Plain data and rules: download options, link detection, trim-time parsing and the settings file. No downloading or UI. |
| [`getclip/services/`](getclip/services) | Talking to the outside world: downloading with yt-dlp, notifications, opening Finder or Explorer, and checking GitHub for updates. |
| [`getclip/ui/`](getclip/ui) | The CustomTkinter window and thumbnail loading. |
| [`tests/`](tests) | pytest tests for the core and services layers. |
| [`scripts/`](scripts) | Build helpers, such as downloading ffmpeg for the Windows build. |

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/GZPavlov23/getclip/issues). If you send a pull request:

1. Keep to the layers described in [Project structure](#project-structure).
2. Add or update tests for changes in `core/` or `services/`, and check that `python3 -m pytest` passes.
3. Describe what changed and why.

## Changelog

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

[yt-dlp](https://github.com/yt-dlp/yt-dlp) for downloading, [ffmpeg](https://ffmpeg.org) for joining and converting, [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) for the interface, and [PyInstaller](https://pyinstaller.org) to package the apps.

## License

[MIT](LICENSE)
