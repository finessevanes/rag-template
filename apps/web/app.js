/**
 * Frontend logic for RAG web UI
 */

// Configuration
const API_BASE_URL = "http://127.0.0.1:8000";
const API_KEY = "sk_dev_12345";  // From auth.py default key

// Session state
let sessionStats = {
    queryCount: 0,
    totalLatency: 0,
    totalCost: 0
};

/**
 * Ask a question using the RAG API
 */
async function askQuestion() {
    const questionInput = document.getElementById("question");
    const question = questionInput.value.trim();

    if (!question) {
        alert("Please enter a question");
        return;
    }

    // Get selected mode
    const mode = document.querySelector('input[name="mode"]:checked').value;

    // Show loading, hide previous answer
    document.getElementById("loading").classList.remove("hidden");
    document.getElementById("answer-section").classList.add("hidden");
    document.getElementById("ask-btn").disabled = true;

    try {
        // Call API
        const response = await fetch(`${API_BASE_URL}/ask`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-API-Key": API_KEY
            },
            body: JSON.stringify({
                question: question,
                mode: mode,
                k: 5
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "API request failed");
        }

        const data = await response.json();

        // Display answer
        displayAnswer(data);

        // Update session stats
        updateSessionStats(data.metrics);

    } catch (error) {
        alert(`Error: ${error.message}`);
        console.error(error);
    } finally {
        // Hide loading, re-enable button
        document.getElementById("loading").classList.add("hidden");
        document.getElementById("ask-btn").disabled = false;
    }
}

/**
 * Display the answer and citations
 */
function displayAnswer(data) {
    // Show answer section
    const answerSection = document.getElementById("answer-section");
    answerSection.classList.remove("hidden");

    // Set answer text
    document.getElementById("answer").innerText = data.answer;

    // Display citations
    const citationsList = document.getElementById("citations-list");
    citationsList.innerHTML = "";

    data.citations.forEach((citation, index) => {
        const citationDiv = document.createElement("div");
        citationDiv.className = "citation";
        citationDiv.innerHTML = `
            <strong>[${index + 1}] ${citation.source}</strong>
            <span class="similarity">Similarity: ${citation.similarity.toFixed(3)}</span>
            <p>${citation.text}</p>
        `;
        citationsList.appendChild(citationDiv);
    });

    document.getElementById("citation-count").innerText = data.citations.length;

    // Display metrics
    const metricsDisplay = document.getElementById("metrics-display");
    metricsDisplay.innerHTML = `
        <table>
            <tr>
                <td>Total Latency:</td>
                <td><strong>${data.metrics.latency_ms.toFixed(0)}ms</strong></td>
            </tr>
            <tr>
                <td>Retrieval:</td>
                <td>${data.metrics.retrieval_ms.toFixed(0)}ms</td>
            </tr>
            <tr>
                <td>Generation:</td>
                <td>${data.metrics.generation_ms.toFixed(0)}ms</td>
            </tr>
            <tr>
                <td>Cost:</td>
                <td><strong>$${data.metrics.cost_usd.toFixed(4)}</strong></td>
            </tr>
            <tr>
                <td>Tokens:</td>
                <td>${data.metrics.tokens.prompt} + ${data.metrics.tokens.completion} = ${data.metrics.tokens.total}</td>
            </tr>
            <tr>
                <td>Similarity (avg):</td>
                <td>${data.metrics.similarity.mean.toFixed(3)}</td>
            </tr>
            <tr>
                <td>Unique Sources:</td>
                <td>${data.metrics.unique_sources}</td>
            </tr>
        </table>
    `;
}

/**
 * Update session statistics in sidebar
 */
function updateSessionStats(metrics) {
    sessionStats.queryCount++;
    sessionStats.totalLatency += metrics.latency_ms;
    sessionStats.totalCost += metrics.cost_usd;

    document.getElementById("query-count").innerText = sessionStats.queryCount;

    const avgLatency = sessionStats.totalLatency / sessionStats.queryCount;
    document.getElementById("avg-latency").innerText = `${avgLatency.toFixed(0)}ms`;

    document.getElementById("total-cost").innerText = `$${sessionStats.totalCost.toFixed(4)}`;
}

/**
 * Allow Enter key to submit (Shift+Enter for new line)
 */
document.getElementById("question").addEventListener("keydown", function(e) {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        askQuestion();
    }
});