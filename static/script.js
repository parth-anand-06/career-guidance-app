document.addEventListener('DOMContentLoaded', () => {
    // --- 1. Select all necessary elements ---
    const chatForm = document.getElementById('chat-form');
    const userInput = document.getElementById('user-input');
    const chatBox = document.getElementById('chat-box');
    const clearHistoryBtn = document.getElementById('clear-history-btn');

    // --- 2. Core function to add messages to the UI ---
    const addMessageToChatbox = (sender, message) => {
        const messageElement = document.createElement('div');
        messageElement.classList.add('chat-message');
        
        if (sender === 'user') {
            messageElement.classList.add('user-message');
            // User messages are plain text
            messageElement.textContent = message;
        } else {
            messageElement.classList.add('bot-message');
            // Use marked.js to parse and render the bot's Markdown response as HTML
            messageElement.innerHTML = marked.parse(message);
        }

        chatBox.appendChild(messageElement);
        // Scroll to the bottom to show the latest message
        chatBox.scrollTop = chatBox.scrollHeight;
    };

    // --- 3. Function to load chat history from the server ---
    const loadChatHistory = async () => {
        try {
            const response = await fetch('/api/history');
            if (!response.ok) {
                throw new Error('Failed to fetch chat history.');
            }
            const history = await response.json();
            // Clear the welcome message if history exists
            if (history.length > 0) {
                 const welcomeMessage = document.querySelector('.welcome-message');
                 if (welcomeMessage) welcomeMessage.style.display = 'none';
            }
            history.forEach(msg => {
                addMessageToChatbox(msg.sender, msg.message);
            });
        } catch (error) {
            console.error('Error loading chat history:', error);
            addMessageToChatbox('bot', 'Could not load chat history.');
        }
    };

    // --- 4. Event Listeners ---

    // Listener for the main chat form submission
    chatForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const message = userInput.value.trim();
        if (!message) return;

        // Hide the initial welcome message when the first message is sent
        const welcomeMessage = document.querySelector('.welcome-message');
        if (welcomeMessage) welcomeMessage.style.display = 'none';

        addMessageToChatbox('user', message);
        userInput.value = '';

        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ message: message }),
            });

            if (!response.ok) {
                throw new Error('Network response was not ok.');
            }

            const data = await response.json();
            addMessageToChatbox('bot', data.response);

        } catch (error) {
            console.error('Error sending message:', error);
            addMessageToChatbox('bot', 'Sorry, something went wrong. Please try again.');
        }
    });

    // Listener for the "Clear History" button
    if (clearHistoryBtn) {
        clearHistoryBtn.addEventListener('click', async () => {
            if (confirm('Are you sure you want to permanently delete your chat history?')) {
                try {
                    const response = await fetch('/api/clear-history', {
                        method: 'POST',
                    });
                    
                    if (!response.ok) {
                        throw new Error('Failed to clear history.');
                    }
                    
                    // If successful, clear the chatbox on the screen
                    chatBox.innerHTML = ''; 
                    addMessageToChatbox('bot', 'Chat history has been cleared.');

                } catch (error) {
                    console.error('Error clearing chat history:', error);
                    addMessageToChatbox('bot', 'Could not clear history. Please try again.');
                }
            }
        });
    }

    // --- 5. Initial Action ---
    // Load the chat history when the page is ready
    loadChatHistory();
});