import os
import time

from flask import Flask, render_template, request
from google import genai
from google.genai import types
from google.genai.errors import ClientError

app = Flask(__name__)

PROJECT_ID = "youtube-summarizer-493002"

client = genai.Client(
    vertexai=True,
    project=PROJECT_ID,
    location="global",
)


@app.route("/", methods=["GET"])
def index():
    return render_template(
        "index.html",
        summary=None,
        error=None,
        selected_model="gemini-2.5-flash",
        youtube_link="",
        additional_prompt="",
    )


def build_prompt(additional_prompt: str) -> str:
    base_prompt = "Provide a clear summary of the video."

    if additional_prompt:
        base_prompt += f" {additional_prompt}"

    return base_prompt


def generate_summary_once(youtube_link: str, model: str, additional_prompt: str) -> str:
    prompt = build_prompt(additional_prompt)

    contents = [
        types.Part.from_uri(
            file_uri=youtube_link,
            mime_type="video/mp4",
        ),
        types.Part.from_text(text=prompt),
    ]

    config = types.GenerateContentConfig(
        temperature=0.4,
        top_p=0.95,
        max_output_tokens=4096,
        response_modalities=["TEXT"],
    )

    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )

    return response.text if response.text else "No summary was generated."


def generate_summary_with_retry(
    youtube_link: str,
    model: str,
    additional_prompt: str,
    max_retries: int = 3,
) -> str:
    last_error = None

    for attempt in range(max_retries):
        try:
            return generate_summary_once(youtube_link, model, additional_prompt)

        except ClientError as e:
            last_error = e
            error_text = str(e)

            # Retry only for temporary capacity / quota style errors
            if "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:
                if attempt < max_retries - 1:
                    wait_seconds = 2 ** attempt
                    app.logger.warning(
                        "429 RESOURCE_EXHAUSTED on attempt %s. Retrying in %s seconds.",
                        attempt + 1,
                        wait_seconds,
                    )
                    time.sleep(wait_seconds)
                    continue

            raise

    if last_error:
        raise last_error

    raise RuntimeError("Unknown error while generating summary.")


@app.route("/summarize", methods=["POST"])
def summarize():
    youtube_link = request.form.get("youtube_link", "").strip()
    model = request.form.get("model", "gemini-2.5-flash").strip()
    additional_prompt = request.form.get("additional_prompt", "").strip()

    if not youtube_link:
        return render_template(
            "index.html",
            summary=None,
            error="Please enter a YouTube link.",
            selected_model=model,
            youtube_link=youtube_link,
            additional_prompt=additional_prompt,
        )

    try:
        summary = generate_summary_with_retry(youtube_link, model, additional_prompt)
        return render_template(
            "index.html",
            summary=summary,
            error=None,
            selected_model=model,
            youtube_link=youtube_link,
            additional_prompt=additional_prompt,
        )

    except ClientError as e:
        app.logger.exception("Vertex AI client error")

        error_text = str(e)

        if "not owned by the user" in error_text or "PERMISSION_DENIED" in error_text:
            friendly_error = (
                "Vertex AI could not access this YouTube video. "
                "Use a public YouTube video, or a video owned by the Google account "
                "signed into this Cloud project."
            )
        elif "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:
            fallback_summary = None

            if model == "gemini-2.5-flash":
                try:
                    app.logger.warning(
                        "Gemini 2.5 Flash is resource exhausted. Trying Flash Lite fallback."
                    )
                    fallback_summary = generate_summary_with_retry(
                        youtube_link,
                        "gemini-2.5-flash-lite",
                        additional_prompt,
                    )
                except Exception:
                    fallback_summary = None

            if fallback_summary:
                return render_template(
                    "index.html",
                    summary=fallback_summary,
                    error=(
                        "Gemini 2.5 Flash was temporarily busy, so the app used "
                        "Gemini 2.5 Flash Lite instead."
                    ),
                    selected_model="gemini-2.5-flash-lite",
                    youtube_link=youtube_link,
                    additional_prompt=additional_prompt,
                )

            friendly_error = (
                "Vertex AI is temporarily busy for this model right now. "
                "Please try again in a moment, or choose Gemini 2.5 Flash Lite."
            )
        else:
            friendly_error = f"Vertex AI error: {error_text}"

        return render_template(
            "index.html",
            summary=None,
            error=friendly_error,
            selected_model=model,
            youtube_link=youtube_link,
            additional_prompt=additional_prompt,
        )

    except Exception as e:
        app.logger.exception("Unexpected server error")
        return render_template(
            "index.html",
            summary=None,
            error=f"Unexpected error: {e}",
            selected_model=model,
            youtube_link=youtube_link,
            additional_prompt=additional_prompt,
        )


if __name__ == "__main__":
    server_port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=server_port, debug=False)