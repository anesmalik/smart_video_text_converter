# Video to Summary

A tool that extracts audio from videos, transcribes it, and generates a summary using AI.

## Features

- Supports YouTube and 1000+ video platforms (via yt-dlp)
- Google Drive shared files
- Direct URLs to media files
- Local video/audio files

## Setup

1. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create a `.env` file with your API keys:
```
OPENAI_API_KEY=your_openai_key
```

4. Ensure FFmpeg is installed on your system.

## Usage

Run the web interface:
```bash
python main.py
```

Then open the URL shown in the terminal and paste a video URL to get a summary.
