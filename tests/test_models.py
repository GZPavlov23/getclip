from getclip.core.models import DownloadJob, MediaFormat, Quality, QueueItem, QueueStatus


def test_job_is_not_trimmed_by_default():
    job = DownloadJob(url="https://example.com", output_dir="/tmp")
    assert job.is_trimmed is False


def test_job_is_trimmed_when_both_times_set():
    job = DownloadJob(url="https://example.com", output_dir="/tmp", start_seconds=10, end_seconds=20)
    assert job.is_trimmed is True


def test_job_is_not_trimmed_with_only_start():
    job = DownloadJob(url="https://example.com", output_dir="/tmp", start_seconds=10)
    assert job.is_trimmed is False


def test_queue_item_survives_a_round_trip_through_a_dict():
    job = DownloadJob(url="https://youtu.be/a", output_dir="/tmp", media_format=MediaFormat.MP3,
                      quality=Quality.P720, start_seconds=5, end_seconds=50, subtitles=True)
    item = QueueItem(job=job, status=QueueStatus.FAILED, label="A video", error="boom")
    assert QueueItem.from_dict(item.to_dict()) == item


def test_interrupted_download_is_pending_again_after_restart():
    item = QueueItem(job=DownloadJob(url="u", output_dir="/tmp"), status=QueueStatus.DOWNLOADING)
    assert QueueItem.from_dict(item.to_dict()).status == QueueStatus.PENDING
