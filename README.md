# AI Assistant

A command-line, RAG-based agentic assistant for employees of Zorvex Technologies (a sample company). It answers policy questions from a local knowledge base with source citations, calls tools, and remembers facts across chats. The agent loop is written directly on the OpenAI Python SDK.

## Features

- Streaming responses, with Ctrl+C to stop a reply mid-stream
- Multi-step tool calling, capped at 5 model calls per message
- Retrieval over text documents using embeddings and cosine similarity
- Local tools (weather, knowledge search, memory) and MCP tools (time, user city)
- Long-term memory in SQLite
- Saved chats that can be resumed

## How it works

```mermaid
flowchart LR
    U[User] --> A[Agent loop]
    A <--> L[LLM]
    A --> T[Local tools]
    A --> M[MCP utility server]
    T --> K[Vector store JSON]
    T --> D[(SQLite memory)]
    A --> C[Chat history JSON]
```

## Setup

Requires Python 3.10+ and an OpenAI-compatible API that supports chat with tool calling, and embeddings.

```bash
git clone https://github.com/RohanAgl/AI-Assistant
cd AI-Assistant
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install openai python-dotenv numpy requests fastmcp
```

Create a `.env` file in the project root:

```env
BASE_URL=your_api_base_url
API_KEY=your_api_key
MODEL=your_chat_model
EMBED_MODEL=your_embedding_model
KB_FOLDER=knowledge_base
VECTOR_STORE_FILE=knowledge_base/vector_store.json
CHAT_FOLDER=chat_history
DEBUG=False
```

Run from the project root:

```bash
python simple_ai_assistant.py
```

Set `DEBUG=True` to see tool calls and retrieval scores.

## Commands

| Command | Action |
|---|---|
| `/new` | Start a new chat |
| `/chats` | List saved chats |
| `/resume` | Resume a saved chat |
| `/memory` | Show saved facts |
| `/delete` | Delete a saved fact |
| `exit`, `quit`, `bye`, `goodbye` | Quit |

## Example questions

- How many weeks of maternity leave do I get?
- When are production deployments allowed?
- What is the weather in Delhi?

## Project structure

```
simple_ai_assistant.py   Main chat and agent loop
tools.py                 Local tool definitions
rag.py                   Chunking, embeddings and search
mcp_client.py            MCP connection
mcp_servers/             MCP servers
memory.py                Chat history
long_term_memory.py      Saved facts
knowledge_base/          Policy documents
code_snippets/           Learning experiments
```
