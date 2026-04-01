document.addEventListener('DOMContentLoaded', function() {
    console.log("Main.js loaded successfully.");

    // --- 1. THEME TOGGLE LOGIC ---
    const toggleSwitch = document.getElementById('theme-toggle');
    const currentTheme = localStorage.getItem('theme');

    if (currentTheme) {
        document.body.setAttribute('data-theme', currentTheme);
        if (currentTheme === 'light' && toggleSwitch) {
            toggleSwitch.checked = true;
        }
    }

    if (toggleSwitch) {
        toggleSwitch.addEventListener('change', function(e) {
            if (e.target.checked) {
                document.body.setAttribute('data-theme', 'light');
                localStorage.setItem('theme', 'light');
            } else {
                document.body.setAttribute('data-theme', 'dark');
                localStorage.setItem('theme', 'dark');
            }
        });
    }

    // --- 2. ATTACH BUTTON LISTENER ---
    // This connects the button to the function safely
    const genBtn = document.getElementById('genBtn');
    if (genBtn) {
        genBtn.addEventListener('click', generateVideo);
        console.log("Generate button found and listener attached.");
    } else {
        console.warn("Generate button (id='genBtn') NOT found on this page.");
    }
});

// --- 3. THE GENERATE FUNCTION ---
async function generateVideo() {
    const promptInput = document.getElementById('prompt');
    const imageInput = document.getElementById('imageInput'); // <--- NEW
    const btn = document.getElementById('genBtn');
    const loader = document.getElementById('loader');
    const resultArea = document.getElementById('resultArea');
    const player = document.getElementById('videoPlayer');
    const downloadLink = document.getElementById('downloadLink');

    const prompt = promptInput.value;

    if (!prompt) {
        alert("Please enter a prompt first!");
        return;
    }

    // UI Updates
    btn.disabled = true;
    btn.innerText = "Generating...";
    if (resultArea) resultArea.style.display = 'none';
    if (loader) loader.style.display = 'block';

    try {
        // --- NEW: Use FormData to handle files ---
       const formData = new FormData();
        formData.append('prompt', prompt);
        
        if (imageInput.files.length > 0) {
            formData.append('image', imageInput.files[0]);
        }

        console.log("Sending request to server..."); // Debug log

        // --- CORRECT FETCH CALL ---
        const response = await fetch('/generate', {
            method: 'POST',
            body: formData  
            // ❌ IMPORTANT: DO NOT ADD 'headers' HERE!
            // The browser automatically adds the correct 'multipart/form-data' header with the boundary.
        });

        if (!response.ok) {
            const errText = await response.text();
            throw new Error(`Server Error: ${response.status} - ${errText}`);
        }

        const data = await response.json();

        if (data.video_url) {
            if (player) {
                player.src = data.video_url;
                player.load();
            }
            if (downloadLink) {
                downloadLink.href = `/download?url=${data.video_url}`;
            }
            if (resultArea) {
                resultArea.style.display = 'block';
                resultArea.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        } else {
            alert("Success reported, but no video URL found.");
        }

    } catch (error) {
        console.error(error);
        alert("Error: " + error.message);
    } finally {
        btn.disabled = false;
        btn.innerText = "✨ Generate Video";
        if (loader) loader.style.display = 'none';
    }
}



