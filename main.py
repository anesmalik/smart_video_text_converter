import gradio as gr
from dotenv import load_dotenv
from pathlib import Path
from agents import Agent, Runner, trace
from util.AudioExtractor import AudioExtractor
from util.AudioTranscriber import AudioTranscriber

load_dotenv(override=True)

summarizer_agent = Agent(
    name="Summarizer",
    instructions="""
    You summarize audio transcripts into clear, structured notes.
    Include: a brief overview, main topics discussed, key insights or takeaways,
    and any mentioned resources, names, or references worth noting.
    Output in markdown format without code blocks.
    """,
)


def process_video(url: str) -> str:
    if not url or not url.strip():
        return "Please enter a valid URL."

    try:
        extractor = AudioExtractor("audio")
        mp3_path = extractor.extract(url.strip())

        transcriber = AudioTranscriber()
        transcript_path = transcriber.transcribe(mp3_path)

        text = transcript_path.read_text(encoding="utf-8")

        with trace("Transcript Summarization", metadata={"file": transcript_path.name}):
            result = Runner.run_sync(summarizer_agent, text)

        output_dir = Path("summaries")
        output_dir.mkdir(exist_ok=True)
        output_path = output_dir / f"{transcript_path.stem}_summary.md"
        output_path.write_text(result.final_output, encoding="utf-8")

        return result.final_output

    except Exception as e:
        return f"Error: {str(e)}"


app = gr.Interface(
    fn=process_video,
    inputs=gr.Textbox(label="Video URL", placeholder="Enter video URL..."),
    outputs=gr.Markdown(label="Summary"),
    title="Video to Summary",
)

if __name__ == "__main__":
    app.launch()