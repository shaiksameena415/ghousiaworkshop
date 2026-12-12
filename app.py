import json
import os
import uuid
import html
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import requests
import streamlit as st


CHATS_DIR = Path("chats")
DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful AI assistant. Answer clearly and concisely."
)
MODELS = {
    "GPT-4o Mini": "openai/gpt-4o-mini",
    "Claude Haiku 5.5": "anthropic/claude-haiku-5.5",
}


st.set_page_config(
    page_title="GhousiaWomenPower-GPT",
    page_icon="GW",
    layout="wide",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def chat_title(messages: list[dict[str, str]]) -> str:
    for message in messages:
        if message["role"] == "user":
            text = message["content"].strip().replace("\n", " ")
            return text[:40] + ("..." if len(text) > 40 else "")
    return "New chat"


def ensure_chats_dir() -> None:
    CHATS_DIR.mkdir(parents=True, exist_ok=True)


def save_chat(chat: dict[str, Any]) -> None:
    ensure_chats_dir()
    chat["updated_at"] = utc_now()
    chat["title"] = chat_title(chat["messages"])
    path = CHATS_DIR / f"{chat['id']}.json"
    path.write_text(json.dumps(chat, ensure_ascii=False, indent=2), encoding="utf-8")


def load_chat(chat_id: str) -> dict[str, Any] | None:
    path = CHATS_DIR / f"{chat_id}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def list_chats() -> list[dict[str, Any]]:
    ensure_chats_dir()
    chats: list[dict[str, Any]] = []
    for path in CHATS_DIR.glob("*.json"):
        try:
            chat = json.loads(path.read_text(encoding="utf-8"))
            chats.append(chat)
        except (json.JSONDecodeError, OSError):
            continue
    return sorted(chats, key=lambda item: item.get("updated_at", ""), reverse=True)


def delete_chat(chat_id: str) -> None:
    path = CHATS_DIR / f"{chat_id}.json"
    if path.exists():
        path.unlink()


def new_chat() -> dict[str, Any]:
    now = utc_now()
    return {
        "id": str(uuid.uuid4()),
        "title": "New chat",
        "created_at": now,
        "updated_at": now,
        "model": MODELS["GPT-4o Mini"],
        "system_prompt": DEFAULT_SYSTEM_PROMPT,
        "messages": [],
    }


def get_api_key() -> str:
    local_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if local_key:
        return local_key
    try:
        key = st.secrets.get("OPENROUTER_API_KEY", "")
        if key:
            return str(key).strip()
    except (KeyError, AttributeError, FileNotFoundError):
        pass
    return ""


def openrouter_request(
    api_key: str,
    model: str,
    system_prompt: str,
    messages: list[dict[str, str]],
    stream: bool,
) -> requests.Response:
    payload_messages = [{"role": "system", "content": system_prompt}]
    payload_messages.extend(
        {"role": message["role"], "content": message["content"]}
        for message in messages
        if message["role"] in {"user", "assistant"}
    )
    return requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://streamlit.io",
            "X-Title": "GhousiaWomenPower-GPT",
        },
        json={
            "model": model,
            "messages": payload_messages,
            "stream": stream,
        },
        timeout=120,
        stream=stream,
    )


def parse_stream(response: requests.Response) -> Iterator[str]:
    for raw_line in response.iter_lines(decode_unicode=True):
        if not raw_line:
            continue
        line = raw_line.decode("utf-8") if isinstance(raw_line, bytes) else raw_line
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            event = json.loads(data)
            content = event["choices"][0].get("delta", {}).get("content")
            if content:
                yield content
        except (json.JSONDecodeError, KeyError, IndexError, TypeError):
            continue


def response_error(response: requests.Response) -> str:
    try:
        detail = response.json()
        if isinstance(detail, dict) and "error" in detail:
            error = detail["error"]
            if isinstance(error, dict):
                return str(error.get("message", detail))
            return str(error)
    except requests.JSONDecodeError:
        pass
    return f"{response.status_code}: {response.text[:500]}"


st.markdown(
    """
    <style>
    [data-testid="stSidebar"] { min-width: 280px; }
    [data-testid="stChatInput"] { max-width: 900px; margin: auto; }
    .chat-message {
        max-width: 75%;
        width: fit-content;
        margin: 8px 0;
        padding: 12px 16px;
        border-radius: 18px;
        line-height: 1.45;
    }
    .chat-message.user {
        margin-left: auto;
        background: #E9E3FF;
        color: #17151F;
        border-bottom-right-radius: 4px;
    }
    .chat-message.assistant {
        margin-right: auto;
        background: #F1F3F5;
        color: #202124;
        border-bottom-left-radius: 4px;
    }
    .chat-message p { margin-bottom: 0; }
    @media (max-width: 700px) {
        .chat-message { max-width: 92%; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


if "active_chat" not in st.session_state:
    chats = list_chats()
    st.session_state.active_chat = load_chat(chats[0]["id"]) if chats else new_chat()

chat = st.session_state.active_chat


with st.sidebar:
    st.title("GhousiaWomenPower-GPT")

    if st.button("＋ New Chat", use_container_width=True):
        chat = new_chat()
        st.session_state.active_chat = chat
        st.session_state.pop("delete_target", None)
        st.rerun()

    st.subheader("Recents")
    chats = list_chats()
    if not chats:
        st.caption("No saved chats yet.")

    for saved_chat in chats:
        chat_id = saved_chat["id"]
        columns = st.columns([4, 1])
        selected = columns[0].button(
            saved_chat.get("title", "New chat"),
            key=f"open-{chat_id}",
            use_container_width=True,
        )
        deleted = columns[1].button("🗑", key=f"delete-{chat_id}", help="Delete chat")

        if selected:
            loaded = load_chat(chat_id)
            if loaded:
                st.session_state.active_chat = loaded
                st.session_state.pop("delete_target", None)
                st.rerun()

        if deleted:
            st.session_state.delete_target = chat_id

    if "delete_target" in st.session_state:
        target = load_chat(st.session_state.delete_target)
        if target:
            st.warning(f'Delete "{target.get("title", "New chat")}"?')
            confirm, cancel = st.columns(2)
            if confirm.button("Delete", key="confirm-delete", use_container_width=True):
                delete_chat(target["id"])
                if chat["id"] == target["id"]:
                    remaining = list_chats()
                    st.session_state.active_chat = (
                        load_chat(remaining[0]["id"]) if remaining else new_chat()
                    )
                st.session_state.pop("delete_target", None)
                st.rerun()
            if cancel.button("Cancel", key="cancel-delete", use_container_width=True):
                st.session_state.pop("delete_target", None)
                st.rerun()

    st.divider()
    st.subheader("Settings")

    model_label = next(
        (label for label, model_id in MODELS.items() if model_id == chat["model"]),
        "GPT-4o Mini",
    )
    selected_model = st.selectbox(
        "Model",
        list(MODELS.keys()),
        index=list(MODELS.keys()).index(model_label),
    )
    chat["model"] = MODELS[selected_model]

    streaming = st.toggle("Streaming", value=True)

    system_prompt = st.text_area(
        "System prompt",
        value=chat["system_prompt"],
        height=140,
    )
    if st.button("Save prompt", use_container_width=True):
        chat["system_prompt"] = system_prompt
        save_chat(chat)
        st.success("System prompt saved for this chat.")


st.header("GhousiaWomenPower-GPT")

for message in chat["messages"]:
    role = message["role"]
    content = html.escape(message["content"]).replace("\n", "<br>")
    st.markdown(
        f'<div class="chat-message {role}">{content}</div>',
        unsafe_allow_html=True,
    )


prompt = st.chat_input("Message GhousiaWomenPower-GPT")
if prompt:
    chat["messages"].append({"role": "user", "content": prompt})
    save_chat(chat)

    escaped_prompt = html.escape(prompt).replace("\n", "<br>")
    st.markdown(
        f'<div class="chat-message user">{escaped_prompt}</div>',
        unsafe_allow_html=True,
    )

    api_key = get_api_key()
    if not api_key:
        assistant_message = (
            "OpenRouter API key is not configured. Add "
            "`OPENROUTER_API_KEY` to Streamlit secrets or your environment."
        )
        chat["messages"].append({"role": "assistant", "content": assistant_message})
        save_chat(chat)
        st.warning(assistant_message)
    else:
        placeholder = st.empty()
        try:
            response = openrouter_request(
                api_key=api_key,
                model=chat["model"],
                system_prompt=chat["system_prompt"],
                messages=chat["messages"],
                stream=streaming,
            )
            if not response.ok:
                assistant_message = f"OpenRouter error: {response_error(response)}"
                chat["messages"].append(
                    {"role": "assistant", "content": assistant_message}
                )
                save_chat(chat)
                st.error(assistant_message)
            elif streaming:
                assistant_message = ""
                for chunk in parse_stream(response):
                    assistant_message += chunk
                    escaped_output = html.escape(assistant_message).replace("\n", "<br>")
                    placeholder.markdown(
                        f'<div class="chat-message assistant">{escaped_output}</div>',
                        unsafe_allow_html=True,
                    )
                if not assistant_message:
                    assistant_message = "The model returned no text."
                    placeholder.markdown(
                        f'<div class="chat-message assistant">{assistant_message}</div>',
                        unsafe_allow_html=True,
                    )
                chat["messages"].append(
                    {"role": "assistant", "content": assistant_message}
                )
                save_chat(chat)
            else:
                result = response.json()
                assistant_message = result["choices"][0]["message"]["content"]
                escaped_output = html.escape(assistant_message).replace("\n", "<br>")
                placeholder.markdown(
                    f'<div class="chat-message assistant">{escaped_output}</div>',
                    unsafe_allow_html=True,
                )
                chat["messages"].append(
                    {"role": "assistant", "content": assistant_message}
                )
                save_chat(chat)
        except requests.RequestException as exc:
            assistant_message = f"Could not reach OpenRouter: {exc}"
            chat["messages"].append(
                {"role": "assistant", "content": assistant_message}
            )
            save_chat(chat)
            st.error(assistant_message)
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            assistant_message = f"OpenRouter returned an unexpected response: {exc}"
            chat["messages"].append(
                {"role": "assistant", "content": assistant_message}
            )
            save_chat(chat)
            st.error(assistant_message)
