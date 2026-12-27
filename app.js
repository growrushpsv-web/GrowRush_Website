
async function loadStats() {
    try {
        const response = await fetch("/api/stats");
        const data = await response.json();

        document.getElementById("player-count").textContent = data.players;
        document.getElementById("report-count").textContent = data.reports;
    } catch (error) {
        console.error("Failed to load stats:", error);
    }
}

async function loadPlayers() {
    const container = document.getElementById("players-list");

    try {
        const response = await fetch("/api/players");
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

document.getElementById("report-form").addEventListener("submit", async function(event) {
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

loadStats();
loadPlayers();
