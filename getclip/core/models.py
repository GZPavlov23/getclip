from dataclasses import dataclass
from enum import Enum
from typing import Optional


class MediaFormat(Enum):
    MP4 = "mp4"
    MP3 = "mp3"


class Quality(Enum):
    BEST = "Best"
    P1080 = "1080p"
    P720 = "720p"
    P480 = "480p"


@dataclass
class DownloadJob:
    url: str
    output_dir: str
    media_format: MediaFormat = MediaFormat.MP4
    quality: Quality = Quality.BEST
    start_seconds: Optional[int] = None
    end_seconds: Optional[int] = None
    filename_template: str = "{title}"
    subtitles: bool = False

    @property
    def is_trimmed(self) -> bool:
        return self.start_seconds is not None and self.end_seconds is not None

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "output_dir": self.output_dir,
            "media_format": self.media_format.value,
            "quality": self.quality.value,
            "start_seconds": self.start_seconds,
            "end_seconds": self.end_seconds,
            "filename_template": self.filename_template,
            "subtitles": self.subtitles,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DownloadJob":
        return cls(
            url=data["url"],
            output_dir=data["output_dir"],
            media_format=MediaFormat(data.get("media_format", MediaFormat.MP4.value)),
            quality=Quality(data.get("quality", Quality.BEST.value)),
            start_seconds=data.get("start_seconds"),
            end_seconds=data.get("end_seconds"),
            filename_template=data.get("filename_template", "{title}"),
            subtitles=data.get("subtitles", False),
        )


@dataclass
class VideoPreview:
    title: str
    thumbnail_url: Optional[str]
    duration_seconds: Optional[int]


@dataclass
class PlaylistEntry:
    title: str
    url: str
    duration_seconds: Optional[int] = None
    thumbnail_url: Optional[str] = None


@dataclass
class Playlist:
    title: str
    entries: list[PlaylistEntry]
    total_count: Optional[int] = None  # the playlist's full size, when more than we listed

    @property
    def total_seconds(self) -> int:
        return sum(entry.duration_seconds or 0 for entry in self.entries)


class QueueStatus(Enum):
    PENDING = "Pending"
    DOWNLOADING = "Downloading"
    DONE = "Done"
    FAILED = "Failed"
    CANCELLED = "Cancelled"


@dataclass
class QueueItem:
    job: DownloadJob
    status: QueueStatus = QueueStatus.PENDING
    label: str = ""
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {"job": self.job.to_dict(), "status": self.status.value, "label": self.label, "error": self.error}

    @classmethod
    def from_dict(cls, data: dict) -> "QueueItem":
        status = QueueStatus(data.get("status", QueueStatus.PENDING.value))
        # A download that was running when the app closed never finished, so it goes back in line.
        if status == QueueStatus.DOWNLOADING:
            status = QueueStatus.PENDING
        return cls(job=DownloadJob.from_dict(data["job"]), status=status,
                   label=data.get("label", ""), error=data.get("error"))
