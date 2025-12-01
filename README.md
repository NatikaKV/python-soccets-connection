# FastAPI WebSocket Server

This project demonstrates a **FastAPI WebSocket server** that:

- Handles multiple WebSocket clients
- Broadcasts **server-generated notifications** every 10 seconds
- Broadcasts **messages from one client to all connected clients**
- Implements **graceful shutdown**:
  - Waits until all WebSocket clients disconnect OR
  - Forces shutdown after 30 minutes
- Includes a **lightweight HTML/JS client** with CSS for testing

---

##  Setup

1. Clone or download the project folder
2. Create Virtual environment

```bash
python3.12 -m venv venv
source venv/bin/activate

```
3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Start the server (development mode):

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```