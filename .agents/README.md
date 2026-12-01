This `README.md` provides a concise guide to re-initializing your local AI stack on Ubuntu, ensuring the connection between the **Ollama** engine, the **Open WebUI** interface, and the **Open Terminal** agent remains stable.

---

# AI Local Service Initialization Guide

This document outlines the steps to start and verify the local LLM environment, including the engine, web interface, and agentic terminal tools.

## 1. Initialize Ollama Engine
The Ollama service must be active and listening on all network interfaces to allow the Docker-based UI to communicate with it.

*   **Start the service:**
    ```bash
    sudo systemctl start ollama
    ```
*   **Verify listener status:**
    Check that the service is listening on `0.0.0.0:11434` (all interfaces) rather than just `127.0.0.1`:
    ```bash
    ss -tulpn | grep 11434
    ```

## 2. Launch Docker Containers
Since the containers were previously configured with persistent volumes, they only need to be started.

*   **Start Open WebUI:**
    ```bash
    docker start open-webui
    
```
*   **Start Open Terminal (Agent Environment):**
    ```bash
    docker start open-terminal
    ```

## 3. Access and Verify Connections
Once the services are running, access the interface and confirm the backend bridge is active.

1.  **Open the WebUI:** Navigate to `http://localhost:3000` in your browser.
2.  **Verify Connection:**
    *   Go to **Settings** > **Connections**.
    *   Ensure the **Ollama API** URL is set to `[http://host.docker.internal:11434](http://host.docker.internal:11434)`.
    *   Click the **Refresh** icon. A green indicator confirms the bridge is active.
3.  **Load Model:** Select your preferred model (e.g., Llama 3.2 or Qwen 2.5) from the top dropdown menu.

## 4. Working with the Agent (Filesystem Access)
The agent utilizes the `open-terminal` container to interact with local files (e.g., Python scripts, vibration data logs).

*   **File Location:** All project files mounted during setup are located in the `/shared/data` directory within the agent's environment.
*   **Commands:** You can now ask the agent to perform technical tasks such as:
    *   `"Search all Python scripts in /shared/data for 'vibration' functions."`
    *   `"Read the contents of the last simulation log and summarize the errors."`

---

## Maintenance Commands

| Action | Command |
| :--- | :--- |
| **Check container status** | `docker ps` |
| **Stop all services** | `docker stop open-webui open-terminal` |
| **View logs (Troubleshooting)** | `docker logs -f open-webui` |
| **Restart Ollama service** | `sudo systemctl restart ollama` |

> **Note:** If the WebUI fails to connect after a system reboot, ensure the `OLLAMA_HOST=0.0.0.0` environment variable is still active in the `systemctl` override file.
```
