# GhousiaWomenPower-GPT

A beginner-friendly Streamlit chat app styled like ChatGPT.

## Features

- New chat and selectable, deletable recent chats
- System prompt editing for the active chat
- Streaming and non-streaming response modes
- GPT-4o Mini and Claude Haiku 5.5 model selection
- Light and dark appearance using Streamlit's theme menu
- One JSON file per conversation in `chats/`
- Local setup with Streamlit secrets or an environment variable

Chat JSON files are excluded from Git. This starter uses shared local storage and is not suitable for private or important conversations.

## Local setup

1. Create and activate an environment, then install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
2. Open `.streamlit/secrets.toml` and add the key:
   ```toml
   OPENROUTER_API_KEY = "sk-or-v1-..."
   ```
   Alternatively, set `OPENROUTER_API_KEY` in the environment.
3. Start the app:
   ```powershell
   streamlit run app.py
   ```

## Deployment

1. Push this project to GitHub.
2. In Streamlit Community Cloud, create an app from this repository and set `app.py` as the entry point.
3. Add `OPENROUTER_API_KEY` in **App settings > Secrets**:
   ```toml
   OPENROUTER_API_KEY = "sk-or-v1-..."
   ```
