# Codelab links:
https://codelabs.developers.google.com/devsite/codelabs/build-youtube-summarizer

# Architecture:
![Architecture](/img/Architecture.jpeg)
# Works with:
- Gemini-2.5-flash
- Gemini-2.5-flash-lite

# Added fallback mechanism:

- Added retry with exponential backoff for 429 (https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-reference/api-errors?utm_source=chatgpt.com)
- Due to `429 RESOURCE_EXHAUSTED` changed the `location="global"`

# Screenshots

![Fallback](/img/fallback.png)
![loading](/img/loading1.png)
![loading](/img/loading2.png)

# NOTE:
1. Use only public youtube videos (one that does not require signing into youtube).
2. Choose a short video. Example video 
https://youtu.be/HcyG99g-bHQ?si=3bRpuklQ3OOjtV_4