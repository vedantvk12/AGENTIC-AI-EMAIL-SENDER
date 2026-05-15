document.addEventListener('DOMContentLoaded', () => {
    // --- HTML Element References ---
    const commandForm = document.getElementById('command-form');
    const commandInput = document.getElementById('command-input');
    const chatWindow = document.getElementById('chat-window');
    const newChatBtn = document.getElementById('new-chat-btn');
    const historyItemsContainer = document.getElementById('history-items');
    
    // --- Constants ---
    const API_ENDPOINT = 'http://127.0.0.1:5000/api/command';
    // --- MODIFIED: Added 'track [num]' ---
    const menuCommands = ['check emails', 'compose', 'reply [num]', 'archive [num]', 'schedule [num]', 'track [num]'];
    // --- END MODIFIED ---
    const emailTypes = { '1': 'Marketing', '2': 'Operational', '3': 'Transactional' };

    // --- State ---
    let conversationState = { mode: 'idle', data: {} };
    
    // --- Event Listeners ---
    commandForm.addEventListener('submit', handleCommandSubmit);
    newChatBtn.addEventListener('click', startNewChat);

    historyItemsContainer.addEventListener('click', (e) => {
        const historyItem = e.target.closest('.history-item');
        if (historyItem) {
            const sessionId = historyItem.dataset.sessionId;
            loadSession(sessionId);
        }
    });

    // --- Initialization ---
    loadSessionHistory();
    loadActiveChat();

    // --- Core Functions ---

    async function handleCommandSubmit(e) {
        e.preventDefault();
        const userInput = commandInput.value.trim();
        if (!userInput) return;

        addMessage(userInput, 'user');
        commandInput.value = '';
        
        if (conversationState.mode !== 'idle') {
            await continueConversation(userInput);
        } else {
            if (userInput.toLowerCase() === 'start agent') {
                displayCommandMenu();
                conversationState.mode = 'awaiting_menu_choice';
            } else {
                addMessage("Please type 'start agent' to begin.", 'ai');
            }
        }
        saveActiveChat();
    }
    
    async function continueConversation(userInput) {
        const { mode } = conversationState;
        if (mode === 'awaiting_menu_choice') { await handleMenuChoice(userInput); } 
        else if (mode.startsWith('compose')) { await handleComposeFlow(userInput); } 
        else if (mode.startsWith('reply')) { await handleReplyFlow(userInput); } 
        else if (mode.startsWith('archive')) { await handleArchiveFlow(userInput); } 
        else if (mode.startsWith('schedule')) { await handleScheduleFlow(userInput); }
        // --- NEW: Route to the track flow ---
        else if (mode.startsWith('track')) { await handleTrackFlow(userInput); }
        // --- END NEW ---
    }

    async function sendCommand(payload) {
        const TIMEOUT_DURATION = 60000;
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), TIMEOUT_DURATION);
        
        try {
            const response = await fetch(API_ENDPOINT, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
                signal: controller.signal
            });
            clearTimeout(timeoutId);
            if (!response.ok) throw new Error(`HTTP error! Status: ${response.status}`);
            const data = await response.json();
            return data.reply;
        } catch (error) {
            clearTimeout(timeoutId);
            console.error("Failed to send command:", error);
            if (error.name === 'AbortError') {
                return "Error: The request timed out. The agent may have succeeded in the background.";
            }
            return "Error: Could not connect to the AI Agent server.";
        }
    }

    // --- Session History Functions (Unchanged) ---
    // ... (All functions from 'startNewChat' to 'loadSessionHistory' are the same) ...
    function startNewChat() {
        archiveCurrentChat();
        conversationState = { mode: 'idle', data: {} };
        chatWindow.innerHTML = `<div class="chat-message ai"><div class="message-content"><h2>AI Email Agent</h2><p>Type 'start agent' in the command bar below to begin.</p></div></div>`;
        localStorage.removeItem('emailAgentActiveHistory');
        localStorage.removeItem('emailAgentActiveState');
    }

    function archiveCurrentChat() {
        const currentHtml = chatWindow.innerHTML;
        const childMessages = chatWindow.children.length;
        if (!currentHtml || childMessages < 2) { return; }
        const sessions = JSON.parse(localStorage.getItem('emailAgentSessions')) || [];
        let title = `Chat - ${new Date().toLocaleString()}`;
        const firstUserMsg = chatWindow.querySelector('.chat-message.user .message-content');
        if (firstUserMsg && firstUserMsg.textContent.toLowerCase() !== 'start agent') {
            title = firstUserMsg.textContent.substring(0, 30) + '...';
        } else {
             const firstAiMsg = chatWindow.querySelector('.chat-message.ai .message-content p');
             if(firstAiMsg && firstAiMsg.textContent !== "Type 'start agent' in the command bar below to begin.") {
                 title = firstAiMsg.textContent.substring(0, 30) + '...';
             }
        }
        const currentState = JSON.parse(localStorage.getItem('emailAgentActiveState')) || { mode: 'idle', data: {} };
        const newSession = {
            id: Date.now(),
            title: title,
            html: currentHtml,
            state: currentState
        };
        sessions.push(newSession);
        localStorage.setItem('emailAgentSessions', JSON.stringify(sessions));
        addHistoryItem(newSession.id, newSession.title);
    }

    function addHistoryItem(id, title) {
        const item = document.createElement('button');
        item.className = 'history-item';
        item.textContent = title;
        item.dataset.sessionId = id;
        historyItemsContainer.prepend(item);
    }

    function loadSession(sessionId) {
        const sessions = JSON.parse(localStorage.getItem('emailAgentSessions')) || [];
        const session = sessions.find(s => s.id == sessionId);
        if (session) {
            archiveCurrentChat(); 
            chatWindow.innerHTML = session.html;
            conversationState = session.state;
            scrollToBottom();
            saveActiveChat();
            const newSessions = sessions.filter(s => s.id != sessionId);
            localStorage.setItem('emailAgentSessions', JSON.stringify(newSessions));
            loadSessionHistory();
        }
    }

    function saveActiveChat() {
        localStorage.setItem('emailAgentActiveHistory', chatWindow.innerHTML);
        localStorage.setItem('emailAgentActiveState', JSON.stringify(conversationState));
    }

    function loadActiveChat() {
        const savedHistory = localStorage.getItem('emailAgentActiveHistory');
        const savedState = localStorage.getItem('emailAgentActiveState');
        if (savedHistory) {
            chatWindow.innerHTML = savedHistory;
            scrollToBottom();
        } else {
            chatWindow.innerHTML = `<div class="chat-message ai"><div class="message-content"><h2>AI Email Agent</h2><p>Type 'start agent' in the command bar below to begin.</p></div></div>`;
        }
        if (savedState) {
            conversationState = JSON.parse(savedState);
        } else {
            conversationState = { mode: 'idle', data: {} };
        }
    }

    function loadSessionHistory() {
        historyItemsContainer.innerHTML = '';
        const sessions = JSON.parse(localStorage.getItem('emailAgentSessions')) || [];
        sessions.sort((a, b) => b.id - a.id);
        sessions.forEach(session => {
            addHistoryItem(session.id, session.title);
        });
    }

    // --- Helper & UI Functions (Unchanged) ---
    // ... (All functions from 'addMessage' to 'displayEmailTypeMenu' are the same) ...
    function addMessage(text, sender) {
        const msg = document.createElement('div');
        msg.className = `chat-message ${sender}`;
        if (sender === 'user') {
            const content = document.createElement('div');
            content.className = 'message-content';
            content.textContent = text;
            msg.appendChild(content);
        } else {
            msg.innerHTML = `<div class="message-content">${text.replace(/\n/g, '<br>')}</div>`;
        }
        chatWindow.appendChild(msg);
        scrollToBottom();
    }

    function scrollToBottom() { chatWindow.scrollTop = chatWindow.scrollHeight; }

    function isValidEmail(email) {
        const regex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return regex.test(email);
    }

    function displayCommandMenu() {
        let menuHTML = "Please choose an action by typing its number:\n\n";
        menuCommands.forEach((cmd, index) => { menuHTML += `   ${index + 1}. ${cmd}\n`; });
        addMessage(menuHTML, 'ai');
    }
    
    function displayEmailTypeMenu() {
        let menuHTML = "What type of email is this? Reply with a number:\n\n";
        for (const [key, value] of Object.entries(emailTypes)) {
            menuHTML += `   ${key}. ${value}\n`;
        }
        addMessage(menuHTML, 'ai');
    }


    // --- Conversational Flow Handlers (MODIFIED) ---

    async function handleMenuChoice(userInput) {
        const choiceIndex = parseInt(userInput) - 1;
        if (choiceIndex >= 0 && choiceIndex < menuCommands.length) {
            const command = menuCommands[choiceIndex];
            if (command === 'compose') {
                conversationState = { mode: 'compose_recipient', data: {} };
                addMessage("Okay, starting a new email. Who is the recipient?", 'ai');
            } else if (command === 'reply [num]') {
                conversationState = { mode: 'reply_get_num', data: {} };
                addMessage("Okay, which email number would you like to reply to?", 'ai');
            } else if (command === 'archive [num]') {
                conversationState = { mode: 'archive_get_num', data: {} };
                addMessage("Okay, which email number would you like to archive?", 'ai');
            } else if (command === 'schedule [num]') {
                conversationState = { mode: 'schedule_get_num', data: {} };
                addMessage("Okay, which email number contains the scheduling request?", 'ai');
            // --- NEW: Handle the 'track' command ---
            } else if (command === 'track [num]') {
                conversationState = { mode: 'track_get_num', data: {} };
                addMessage("Okay, which email number would you like to track?", 'ai');
            // --- END NEW ---
            } else { // This handles 'check emails'
                const response = await sendCommand({ command });
                addMessage(response, 'ai');
                conversationState = { mode: 'awaiting_menu_choice', data: {} };
            }
        } else {
            addMessage("Invalid number. Please choose a number from the menu.", 'ai');
            conversationState.mode = 'awaiting_menu_choice';
        }
    }
    
    // ... (handleComposeFlow is unchanged) ...
    async function handleComposeFlow(userInput) {
        const { data } = conversationState;
        if (conversationState.mode === 'compose_recipient') {
            if (!isValidEmail(userInput)) {
                addMessage("That doesn't look like a valid email address. Please provide a valid recipient email.", 'ai');
                return;
            }
            data.recipient = userInput;
            conversationState.mode = 'compose_subject';
            addMessage("Got it. What is the subject?", 'ai');
        } else if (conversationState.mode === 'compose_subject') {
            data.subject = userInput;
            conversationState.mode = 'compose_intent';
            addMessage("Perfect. And what is the main intent?", 'ai');
        } else if (conversationState.mode === 'compose_intent') {
            data.intent = userInput;
            conversationState.mode = 'compose_get_type';
            displayEmailTypeMenu();
        } else if (conversationState.mode === 'compose_get_type') {
            data.email_type = emailTypes[userInput];
            if (!data.email_type) { addMessage("Invalid selection. Please choose a number (1, 2, or 3).", 'ai'); return; }
            addMessage(`Understood. Drafting and sending a '${data.email_type}' email...`, 'ai');
            const payload = { command: 'compose', ...data };
            const response = await sendCommand(payload);
            addMessage(response, 'ai');
            displayCommandMenu();
            conversationState.mode = 'awaiting_menu_choice';
        }
    }

    // ... (handleReplyFlow is unchanged) ...
    async function handleReplyFlow(userInput) {
        const { data } = conversationState;
        if (conversationState.mode === 'reply_get_num') {
            data.num = userInput;
            conversationState.mode = 'reply_get_intent';
            addMessage("Got it. What is the main intent of your reply?", 'ai');
        } else if (conversationState.mode === 'reply_get_intent') {
            data.intent = userInput;
            conversationState.mode = 'reply_get_type';
            displayEmailTypeMenu();
        } else if (conversationState.mode === 'reply_get_type') {
            data.email_type = emailTypes[userInput];
            if (!data.email_type) { addMessage("Invalid selection. Please choose a number (1, 2, or 3).", 'ai'); return; }
            const command = `reply ${data.num}`;
            addMessage(`Understood. Drafting and sending a '${data.email_type}' reply for email #${data.num}...`, 'ai');
            const payload = { command, intent: data.intent, email_type: data.email_type };
            const response = await sendCommand(payload);
            addMessage(response, 'ai');
            displayCommandMenu();
            conversationState.mode = 'awaiting_menu_choice';
        }
    }

    // ... (handleArchiveFlow is unchanged) ...
    async function handleArchiveFlow(userInput) {
        const command = `archive ${userInput}`;
        addMessage(`Archiving email #${userInput}...`, 'ai');
        const response = await sendCommand({ command });
        addMessage(response, 'ai');
        displayCommandMenu();
        conversationState.mode = 'awaiting_menu_choice';
    }

    // ... (handleScheduleFlow is unchanged) ...
    async function handleScheduleFlow(userInput) {
        const { data } = conversationState;
        if (conversationState.mode === 'schedule_get_num') {
            data.num = userInput;
            conversationState.mode = 'schedule_get_time';
            addMessage("Got it. What is the proposed start time? (Please use YYYY-MM-DD HH:MM format).", 'ai');
        } else if (conversationState.mode === 'schedule_get_time') {
            data.start_time = userInput;
            conversationState.mode = 'schedule_get_duration';
            addMessage("What is the meeting duration in minutes? (e.g., 30, 60)", 'ai');
        } else if (conversationState.mode === 'schedule_get_duration') {
            data.duration = userInput;
            const command = `schedule ${data.num}`;
            addMessage(`Scheduling meeting based on email #${data.num}...`, 'ai');
            const payload = { command, start_time: data.start_time, duration: data.duration };
            const response = await sendCommand(payload);
            addMessage(response, 'ai');
            displayCommandMenu();
            conversationState.mode = 'awaiting_menu_choice';
        }
    }

    // --- NEW: Function to handle the 'track' flow ---
    async function handleTrackFlow(userInput) {
        const { data } = conversationState;
        if (conversationState.mode === 'track_get_num') {
            data.num = userInput;
            conversationState.mode = 'track_get_description';
            addMessage("Got it. What is the task? (e.g., 'Follow up on invoice')", 'ai');
        } else if (conversationState.mode === 'track_get_description') {
            data.description = userInput;
            conversationState.mode = 'track_get_due_date';
            addMessage("When is this task due? (Please use YYYY-MM-DD format).", 'ai');
        } else if (conversationState.mode === 'track_get_due_date') {
            data.due_date = userInput;
            const command = `track ${data.num}`;
            addMessage(`Okay, I will track this task: "${data.description}"`, 'ai');
            const payload = { command, description: data.description, due_date: data.due_date };
            const response = await sendCommand(payload);
            addMessage(response, 'ai'); // This will show the "Acknowledged." message
            displayCommandMenu(); // Go back to menu
            conversationState.mode = 'awaiting_menu_choice';
        }
    }
    // --- END NEW ---
});