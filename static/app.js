
// ==========================================
// GROWRUSH WEBSITE JAVASCRIPT
// ==========================================

// LOAD WEBSITE STATISTICS

async function loadStats() {
    try {
        const response = await fetch("/api/stats");
        if (!response.ok) throw new Error("Stats request failed");

        const data = await response.json();

        document.getElementById("player-count").textContent = data.players;
        document.getElementById("report-count").textContent = data.reports;

    } catch (error) {
        console.error("Failed to load stats:", error);
    }
}


// ==========================================
// LOAD REGISTERED PLAYERS
// ==========================================

async function loadPlayers() {
    const container = document.getElementById("players-list");

    try {
        const response = await fetch("/api/players");
        if (!response.ok) throw new Error("Players request failed");

        const players = await response.json();

        container.innerHTML = "";

        if (players.length === 0) {
            container.innerHTML = "<p>No players registered yet.</p>";
            return;
        }

        players.forEach(player => {
            const card = document.createElement("div");
            card.className = "player-card";
            card.textContent = player.username;
            container.appendChild(card);
        });

    } catch (error) {
        container.textContent = "Failed to load players.";
        console.error(error);
    }
}


// ==========================================
// GROWRUSH LIVE SERVER
// ==========================================

async function loadServerStatus() {
    try {
        const response = await fetch("/api/server/status", {
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error("Server status request failed");
        }

        const data = await response.json();

        const onlineElement = document.getElementById("server-player-count");
        const statusElement = document.getElementById("server-status");
        const updatedElement = document.getElementById("server-updated");

        if (onlineElement) {
            onlineElement.textContent = data.online_players;
        }

        if (statusElement) {
            statusElement.textContent = data.status;

            statusElement.className =
                data.status === "Online"
                    ? "server-online"
                    : "server-offline";
        }

        if (updatedElement) {
            updatedElement.textContent = data.updated_at
                ? new Date(data.updated_at).toLocaleTimeString()
                : "Waiting for data...";
        }

    } catch (error) {
        console.error("Failed to load server status:", error);

        const statusElement = document.getElementById("server-status");

        if (statusElement) {
            statusElement.textContent = "Connection Error";
            statusElement.className = "server-offline";
        }
    }
}


// ==========================================
// REPORT FORM
// ==========================================

const reportForm = document.getElementById("report-form");

if (reportForm) {
    reportForm.addEventListener("submit", async function(event) {

        event.preventDefault();

        const result = document.getElementById("report-result");
        const button = this.querySelector("button");

        const report = {
            username: document.getElementById("username").value.trim(),
            category: document.getElementById("category").value,
            message: document.getElementById("message").value.trim()
        };

        if (!report.username || !report.category || !report.message) {
            result.textContent = "Please complete all fields.";
            return;
        }

        button.disabled = true;
        button.textContent = "SENDING...";

        try {
            const response = await fetch("/api/report", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(report)
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Failed to send report.");
            }

            result.textContent = "Report submitted successfully!";

            this.reset();

            await loadStats();

        } catch (error) {
            result.textContent = error.message;

        } finally {
            button.disabled = false;
            button.textContent = "SEND REPORT";
        }
    });
}


// ==========================================
// INITIALIZE
// ==========================================

loadStats();
loadPlayers();
loadServerStatus();

// REFRESH SERVER DATA EVERY 5 SECONDS

setInterval(loadServerStatus, 5000);

// REFRESH WEBSITE STATISTICS EVERY 30 SECONDS

setInterval(loadStats, 30000);
