let ws;

const log = (txt) => {
    const el = document.getElementById('log');
    el.textContent += txt + "\n";
    el.scrollTop = el.scrollHeight;
};

document.getElementById("connect").onclick = () => {
    ws = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws"
    );

    ws.onopen = () => {
        log("[open]");
        document.getElementById("connect").disabled = true;
        document.getElementById("disconnect").disabled = false;
        document.getElementById("send").disabled = false;
    };

    ws.onmessage = (event) => log("[recv] " + event.data);

    ws.onclose = () => {
        log("[close]");
        document.getElementById("connect").disabled = false;
        document.getElementById("disconnect").disabled = true;
        document.getElementById("send").disabled = true;
    };

    ws.onerror = (e) => log("[error] " + e);
};

document.getElementById("disconnect").onclick = () => {
    ws.close();
};

document.getElementById("send").onclick = () => {
    const msg = document.getElementById("message").value;
    ws.send(msg);
    log("[sent] " + msg);
};
