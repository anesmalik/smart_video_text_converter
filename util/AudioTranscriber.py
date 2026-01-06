from pathlib import Path
from openai import OpenAI


class AudioTranscriber:
    """Transcribes audio files to text using OpenAI's Whisper API."""

    def __init__(self, api_key: str = None, output_dir: str = "transcribe"):
        """
        Initialize the transcriber.

        Args:
            api_key: OpenAI API key. If not provided, uses OPENAI_API_KEY env variable.
            output_dir: Directory to save transcription files.
        """
        self.client = OpenAI(api_key=api_key)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def transcribe(
        self,
        audio_path: str,
        filename: str = None,
        language: str = None,
        prompt: str = None,
    ) -> Path:
        """
        Transcribe an audio file and save to text file.

        Args:
            audio_path: Path to the audio file (mp3, wav, m4a, etc.)
            filename: Optional custom filename for the output (without extension)
            language: Optional language code (e.g., "en", "ar"). Auto-detects if not provided.
            prompt: Optional prompt to guide the model's style or provide context

        Returns:
            Path to the saved transcription file.
        """
        audio_path = Path(audio_path)

        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        # Check file size (25MB limit)
        file_size_mb = audio_path.stat().st_size / (1024 * 1024)
        if file_size_mb > 25:
            raise ValueError(f"File size ({file_size_mb:.1f}MB) exceeds 25MB limit.")

        with open(audio_path, "rb") as audio_file:
            kwargs = {
                "model": "whisper-1",
                "file": audio_file,
            }

            if language:
                kwargs["language"] = language

            if prompt:
                kwargs["prompt"] = prompt

            response = self.client.audio.transcriptions.create(**kwargs)

        # Save to file
        output_name = filename if filename else audio_path.stem
        output_path = self.output_dir / f"{output_name}.txt"
        output_path.write_text(response.text, encoding="utf-8")

        return output_path