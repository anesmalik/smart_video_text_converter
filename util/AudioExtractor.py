import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from typing import Optional
import requests
import yt_dlp


class AudioExtractor:
    """
    Extracts audio from multiple sources:
    - YouTube and 1000+ video platforms (via yt-dlp)
    - Google Drive shared files
    - Direct URLs to media files
    - Local video/audio files
    """

    SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv"}
    SUPPORTED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus"}

    def __init__(self, output_dir: str = "audio"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def extract(self, source: str, filename: Optional[str] = None) -> Path:
        """
        Extract audio from any supported source.

        Args:
            source: YouTube URL, Google Drive URL, direct file URL, or local file path
            filename: Optional custom filename (without extension)

        Returns:
            Path to the extracted MP3 file
        """
        source_type = self._detect_source_type(source)

        if source_type == "local":
            return self._handle_local_file(source, filename)
        elif source_type == "google_drive":
            return self._handle_google_drive(source, filename)
        elif source_type == "direct_url":
            return self._handle_direct_url(source, filename)
        elif source_type == "video_platform":
            return self._handle_video_platform(source, filename)
        else:
            raise ValueError(f"Unsupported source: {source}")

    def _detect_source_type(self, source: str) -> str:
        """Detect the type of source provided."""
        # Check if it's a local file
        if Path(source).exists():
            return "local"

        # Check if it's a URL
        if not source.startswith(("http://", "https://")):
            raise ValueError(f"Invalid source: {source}. Must be a URL or existing file path.")

        parsed = urlparse(source)
        domain = parsed.netloc.lower()

        # Google Drive detection
        if "drive.google.com" in domain or "docs.google.com" in domain:
            return "google_drive"

        # Direct media file URL
        path_lower = parsed.path.lower()
        if any(path_lower.endswith(ext) for ext in self.SUPPORTED_VIDEO_EXTENSIONS | self.SUPPORTED_AUDIO_EXTENSIONS):
            return "direct_url"

        # Assume it's a video platform that yt-dlp can handle
        return "video_platform"

    def _handle_local_file(self, file_path: str, filename: Optional[str]) -> Path:
        """Extract audio from a local video/audio file."""
        source_path = Path(file_path)

        if not source_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Determine output filename
        output_name = filename or source_path.stem
        output_path = self.output_dir / f"{output_name}.mp3"

        # If it's already an MP3, just copy it
        if source_path.suffix.lower() == ".mp3":
            import shutil
            shutil.copy(source_path, output_path)
            return output_path

        # Use FFmpeg to extract/convert audio
        self._convert_to_mp3(source_path, output_path)
        return output_path

    def _handle_google_drive(self, url: str, filename: Optional[str]) -> Path:
        """Download and extract audio from Google Drive."""
        file_id = self._extract_drive_file_id(url)
        if not file_id:
            raise ValueError(f"Could not extract file ID from Google Drive URL: {url}")

        # Download the file
        download_url = f"https://drive.google.com/uc?export=download&id={file_id}"

        # First request to get filename and handle virus scan warning
        session = requests.Session()
        response = session.get(download_url, stream=True)

        # Check for virus scan warning (large files)
        if "download_warning" in response.text or b"download_warning" in response.content:
            # Extract confirmation token
            for key, value in response.cookies.items():
                if key.startswith("download_warning"):
                    download_url = f"{download_url}&confirm={value}"
                    break
            response = session.get(download_url, stream=True)

        # Determine filename from Content-Disposition header or use provided/default
        if filename:
            temp_filename = filename
        else:
            content_disposition = response.headers.get("Content-Disposition", "")
            match = re.search(r'filename="?([^";\n]+)"?', content_disposition)
            temp_filename = match.group(1) if match else file_id

        # Remove extension for temp file, we'll add .mp3 for output
        temp_stem = Path(temp_filename).stem
        temp_path = self.output_dir / f"_temp_{temp_stem}"

        # Save the downloaded file
        with open(temp_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        # Convert to MP3
        output_name = filename or temp_stem
        output_path = self.output_dir / f"{output_name}.mp3"

        try:
            self._convert_to_mp3(temp_path, output_path)
        finally:
            temp_path.unlink(missing_ok=True)  # Clean up temp file

        return output_path

    def _extract_drive_file_id(self, url: str) -> Optional[str]:
        """Extract file ID from various Google Drive URL formats."""
        patterns = [
            r"/file/d/([a-zA-Z0-9_-]+)",  # /file/d/FILE_ID/
            r"id=([a-zA-Z0-9_-]+)",        # ?id=FILE_ID
            r"/d/([a-zA-Z0-9_-]+)",        # /d/FILE_ID/
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)

        return None

    def _handle_direct_url(self, url: str, filename: Optional[str]) -> Path:
        """Download and extract audio from a direct media URL."""
        response = requests.get(url, stream=True)
        response.raise_for_status()

        # Determine filename
        if filename:
            temp_stem = filename
        else:
            parsed_path = urlparse(url).path
            temp_stem = Path(parsed_path).stem or "downloaded_media"

        temp_ext = Path(urlparse(url).path).suffix or ".tmp"
        temp_path = self.output_dir / f"_temp_{temp_stem}{temp_ext}"

        # Download the file
        with open(temp_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        # Convert to MP3
        output_path = self.output_dir / f"{temp_stem}.mp3"

        try:
            self._convert_to_mp3(temp_path, output_path)
        finally:
            temp_path.unlink(missing_ok=True)

        return output_path

    def _handle_video_platform(self, url: str, filename: Optional[str]) -> Path:
        """Download audio from YouTube and other video platforms via yt-dlp."""
        if filename:
            output_template = str(self.output_dir / f"{filename}.%(ext)s")
        else:
            output_template = str(self.output_dir / "%(id)s.%(ext)s")

        options = {
            "format": "bestaudio/best",
            "outtmpl": output_template,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "128",
                }
            ],
            "quiet": False,
            "no_warnings": False,
        }

        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
            video_id = info.get("id", "audio")

        if filename:
            output_path = self.output_dir / f"{filename}.mp3"
        else:
            output_path = self.output_dir / f"{video_id}.mp3"

        return output_path

    def _convert_to_mp3(self, input_path: Path, output_path: Path) -> None:
        """Convert any media file to MP3 using FFmpeg."""
        command = [
            "ffmpeg",
            "-i", str(input_path),
            "-vn",                    # No video
            "-acodec", "libmp3lame",  # MP3 codec
            "-ab", "128k",            # Bitrate
            "-ar", "44100",           # Sample rate
            "-ac", "2",               # Stereo
            "-y",                     # Overwrite output
            str(output_path)
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg conversion failed: {result.stderr}")