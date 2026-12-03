// Messages Screen Module
// DMs, Group Chats, Conversations

const Messages = {
    conversations: [],
    messages: [],
    currentConversation: null,
    users: [],

    async init() {
        console.log('Messages: Initializing...');
    },

    async show() {
        console.log('Messages: Showing...');
        
        // Check if logged in
        if (!Auth.isLoggedIn()) {
            Utils.showToast('Πρέπει να συνδεθείτε', 'error');
            return;
        }
        
        this.renderScreen();
        await this.loadConversations();
    },

    hide() {},

    // Check if user can create groups
    canCreateGroup() {
        const role = Auth.getRole();
        return role === 'admin' || role === 'manager';
    },

    // Load all conversations
    async loadConversations() {
        const container = document.getElementById('conversationsList');
        if (!container) return;

        container.innerHTML = '<div style="text-align: center; padding: 20px; color: #b0bec5;">Φόρτωση...</div>';

        try {
            const user = Auth.getUser();
            const userId = user?.id || '';
            
            const response = await fetch(`${Config.API_BASE}/api/conversations?user_id=${userId}`);
            const data = await response.json();
            this.conversations = data.conversations || [];
            
            this.displayConversations();
        } catch (error) {
            console.error('Messages: Load error:', error);
            container.innerHTML = '<div style="text-align: center; padding: 20px; color: #f44336;">Σφάλμα φόρτωσης</div>';
        }
    },

    // Display conversations list
    displayConversations() {
        const container = document.getElementById('conversationsList');
        if (!container) return;

        if (this.conversations.length === 0) {
            container.innerHTML = `
                <div style="text-align: center; padding: 40px 20px; color: #b0bec5;">
                    <div style="font-size: 48px; margin-bottom: 15px;"></div>
                    <div style="font-size: 16px; margin-bottom: 10px;">Δεν υπάρχουν συνομιλίες</div>
                    <div style="font-size: 14px; color: #607d8b;">Ξεκινήστε μια νέα συνομιλία!</div>
                </div>
            `;
            return;
        }

        container.innerHTML = this.conversations.map(conv => {
            const isGroup = conv.is_group;
            const unread = conv.unread_count || 0;
            const lastMsg = conv.last_message || '';
            const lastTime = conv.last_message_at ? this.formatTime(conv.last_message_at) : '';

            return `
                <div class="conversation-item" onclick="Messages.openConversation(${conv.id})" style="
                    display: flex;
                    align-items: center;
                    padding: 15px;
                    background: ${unread > 0 ? 'rgba(25, 118, 210, 0.15)' : 'rgba(255,255,255,0.05)'};
                    border-radius: 12px;
                    margin-bottom: 10px;
                    cursor: pointer;
                    border: 1px solid ${unread > 0 ? '#1976d2' : 'rgba(255,255,255,0.1)'};
                ">
                    <div style="
                        width: 50px;
                        height: 50px;
                        border-radius: ${isGroup ? '12px' : '50%'};
                        background: ${isGroup ? 'linear-gradient(135deg, #9c27b0 0%, #7b1fa2 100%)' : 'linear-gradient(135deg, #1976d2 0%, #1565c0 100%)'};
                        display: flex;
                        align-items: center;
                        justify-content: center;
                        margin-right: 15px;
                        flex-shrink: 0;
                    ">
                        ${isGroup ? 
                            '<svg width="24" height="24" viewBox="0 0 24 24" fill="white"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>' :
                            `<span style="color: white; font-size: 20px; font-weight: 600;">${(conv.name || 'U')[0].toUpperCase()}</span>`
                        }
                    </div>
                    
                    <div style="flex: 1; min-width: 0;">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                            <div style="color: #fff; font-weight: 600; font-size: 15px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                                ${Utils.escapeHtml(conv.name || 'Συνομιλία')}
                            </div>
                            <div style="color: #607d8b; font-size: 12px; flex-shrink: 0; margin-left: 10px;">
                                ${lastTime}
                            </div>
                        </div>
                        <div style="display: flex; justify-content: space-between; align-items: center;">
                            <div style="color: #b0bec5; font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1;">
                                ${Utils.escapeHtml(lastMsg.substring(0, 40))}${lastMsg.length > 40 ? '...' : ''}
                            </div>
                            ${unread > 0 ? `
                                <div style="
                                    background: #1976d2;
                                    color: #fff;
                                    min-width: 22px;
                                    height: 22px;
                                    border-radius: 11px;
                                    display: flex;
                                    align-items: center;
                                    justify-content: center;
                                    font-size: 12px;
                                    font-weight: 600;
                                    margin-left: 10px;
                                ">${unread}</div>
                            ` : ''}
                        </div>
                    </div>
                </div>
            `;
        }).join('');
    },

    // Open conversation
    async openConversation(conversationId) {
        Utils.vibrate(50);
        
        const conv = this.conversations.find(c => c.id === conversationId);
        if (!conv) return;
        
        this.currentConversation = conv;
        this.showChatView(conv);
        await this.loadMessages(conversationId);
    },

    // Show chat view
    showChatView(conv) {
        const screen = document.getElementById('messagesScreen');
        if (!screen) return;

        screen.innerHTML = `
            <div style="
                display: flex;
                align-items: center;
                padding: 15px;
                background: #132f4c;
                border-bottom: 1px solid #1e3a52;
            ">
                <button onclick="Messages.backToList()" style="
                    background: none;
                    border: none;
                    color: #fff;
                    font-size: 24px;
                    padding: 5px 15px 5px 0;
                    cursor: pointer;
                ">←</button>
                <div style="
                    width: 40px;
                    height: 40px;
                    border-radius: ${conv.is_group ? '10px' : '50%'};
                    background: ${conv.is_group ? '#9c27b0' : '#1976d2'};
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    margin-right: 12px;
                ">
                    ${conv.is_group ? 
                        '<svg width="20" height="20" viewBox="0 0 24 24" fill="white"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>' :
                        `<span style="color: white; font-size: 16px; font-weight: 600;">${(conv.name || 'U')[0].toUpperCase()}</span>`
                    }
                </div>
                <div style="flex: 1;">
                    <div style="color: #fff; font-weight: 600;">${Utils.escapeHtml(conv.name || 'Συνομιλία')}</div>
                    ${conv.is_group ? `<div style="color: #b0bec5; font-size: 12px;">${conv.member_count || 0} μέλη</div>` : ''}
                </div>
            </div>

            <div id="chatMessages" style="
                flex: 1;
                overflow-y: auto;
                padding: 15px;
                display: flex;
                flex-direction: column;
            ">
                <div style="text-align: center; color: #b0bec5; padding: 20px;">Φόρτωση...</div>
            </div>

            <div style="
                display: flex;
                gap: 10px;
                padding: 15px;
                background: #132f4c;
                border-top: 1px solid #1e3a52;
            ">
                <input type="text" id="messageInput" placeholder="Γράψτε μήνυμα..." 
                    onkeypress="if(event.key==='Enter') Messages.sendMessage()"
                    style="
                        flex: 1;
                        padding: 12px 16px;
                        background: rgba(255,255,255,0.1);
                        border: 1px solid rgba(255,255,255,0.2);
                        border-radius: 24px;
                        color: #fff;
                        font-size: 14px;
                    ">
                <button onclick="Messages.sendMessage()" style="
                    width: 48px;
                    height: 48px;
                    border-radius: 50%;
                    background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
                    border: none;
                    color: #fff;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                ">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
                    </svg>
                </button>
            </div>
        `;
    },

    // Load messages for conversation
    async loadMessages(conversationId) {
        const container = document.getElementById('chatMessages');
        if (!container) return;

        try {
            const response = await fetch(`${Config.API_BASE}/api/conversations/${conversationId}/messages`);
            const data = await response.json();
            this.messages = data.messages || [];
            
            // Mark as read
            const user = Auth.getUser();
            fetch(`${Config.API_BASE}/api/conversations/${conversationId}/read?user_id=${user?.id || ''}`, { method: 'PUT' });
            
            this.displayMessages();
        } catch (error) {
            console.error('Messages: Load error:', error);
            container.innerHTML = '<div style="text-align: center; color: #f44336; padding: 20px;">Σφάλμα</div>';
        }
    },

    // Display messages
    displayMessages() {
        const container = document.getElementById('chatMessages');
        if (!container) return;

        const currentUser = Auth.getUser();
        const currentUserId = currentUser?.id;

        if (this.messages.length === 0) {
            container.innerHTML = `
                <div style="text-align: center; color: #b0bec5; padding: 40px 20px;">
                    <div style="font-size: 32px; margin-bottom: 10px;"></div>
                    <div>Ξεκινήστε τη συνομιλία!</div>
                </div>
            `;
            return;
        }

        container.innerHTML = this.messages.map(msg => {
            const isOwn = msg.sender_id === currentUserId;
            const time = this.formatTime(msg.created_at);

            return `
                <div style="
                    display: flex;
                    flex-direction: column;
                    align-items: ${isOwn ? 'flex-end' : 'flex-start'};
                    margin-bottom: 12px;
                ">
                    ${!isOwn && this.currentConversation?.is_group ? `
                        <div style="color: #1976d2; font-size: 12px; margin-bottom: 4px; margin-left: 12px;">
                            ${Utils.escapeHtml(msg.sender_name || '')}
                        </div>
                    ` : ''}
                    <div style="
                        max-width: 80%;
                        padding: 12px 16px;
                        border-radius: ${isOwn ? '18px 18px 4px 18px' : '18px 18px 18px 4px'};
                        background: ${isOwn ? 'linear-gradient(135deg, #1976d2 0%, #1565c0 100%)' : 'rgba(255,255,255,0.1)'};
                        color: #fff;
                    ">
                        <div style="font-size: 14px; line-height: 1.4; white-space: pre-wrap;">${Utils.escapeHtml(msg.content)}</div>
                    </div>
                    <div style="color: #607d8b; font-size: 11px; margin-top: 4px; ${isOwn ? 'margin-right' : 'margin-left'}: 12px;">
                        ${time}
                    </div>
                </div>
            `;
        }).join('');

        container.scrollTop = container.scrollHeight;
    },

    // Send message
    async sendMessage() {
        const input = document.getElementById('messageInput');
        if (!input) return;

        const content = input.value.trim();
        if (!content) return;

        const currentUser = Auth.getUser();
        if (!currentUser || !this.currentConversation) {
            Utils.showToast('Σφάλμα αποστολής', 'error');
            return;
        }

        input.value = '';

        try {
            const response = await fetch(`${Config.API_BASE}/api/conversations/${this.currentConversation.id}/messages`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    sender_id: currentUser.id,
                    sender_name: currentUser.full_name || currentUser.username,
                    content: content
                })
            });

            if (!response.ok) {
                throw new Error('Send failed');
            }

            await this.loadMessages(this.currentConversation.id);

        } catch (error) {
            Utils.showToast('Σφάλμα αποστολής', 'error');
            input.value = content;
        }
    },

    // Back to conversations list
    backToList() {
        this.currentConversation = null;
        this.renderScreen();
        this.loadConversations();
    },

    // Render main screen
    renderScreen() {
        const screen = document.getElementById('messagesScreen');
        if (!screen) return;

        const canCreate = this.canCreateGroup();

        screen.innerHTML = `
            <div style="
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 15px;
                background: #132f4c;
                border-bottom: 1px solid #1e3a52;
            ">
                <h2 style="color: #fff; margin: 0; font-size: 20px;">Μηνύματα</h2>
                <button onclick="Messages.showNewOptions()" style="
                    background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                    border: none;
                    color: #fff;
                    padding: 10px 16px;
                    border-radius: 8px;
                    font-size: 14px;
                    cursor: pointer;
                ">+ Νέο</button>
            </div>

            <div id="conversationsList" style="flex: 1; overflow-y: auto; padding: 15px;">
                <div style="text-align: center; padding: 20px; color: #b0bec5;">Φόρτωση...</div>
            </div>
        `;
    },

    // Show new message/group options
    showNewOptions() {
        Utils.vibrate(50);

        const canCreateGroup = this.canCreateGroup();

        const modal = document.createElement('div');
        modal.id = 'newMsgOptionsModal';
        modal.style.cssText = `
            position: fixed; top: 0; left: 0; width: 100%; height: 100%;
            background: rgba(0,0,0,0.9); z-index: 10000;
            display: flex; align-items: flex-end; justify-content: center;
        `;

        modal.innerHTML = `
            <div style="
                background: #132f4c;
                width: 100%;
                max-width: 500px;
                border-radius: 20px 20px 0 0;
                padding: 20px;
                padding-bottom: 40px;
            ">
                <div style="
                    width: 40px;
                    height: 4px;
                    background: rgba(255,255,255,0.3);
                    border-radius: 2px;
                    margin: 0 auto 20px;
                "></div>
                
                <button onclick="Messages.showNewDM(); document.getElementById('newMsgOptionsModal').remove();" style="
                    width: 100%;
                    padding: 16px;
                    background: rgba(25, 118, 210, 0.2);
                    border: 1px solid #1976d2;
                    color: #fff;
                    border-radius: 12px;
                    font-size: 16px;
                    cursor: pointer;
                    margin-bottom: 12px;
                    display: flex;
                    align-items: center;
                    gap: 12px;
                ">
                    <span style="font-size: 24px;">[USER]</span>
                    <div style="text-align: left;">
                        <div style="font-weight: 600;">Νέο Προσωπικό Μήνυμα</div>
                        <div style="font-size: 13px; color: #b0bec5;">Στείλτε μήνυμα σε έναν χρήστη</div>
                    </div>
                </button>
                
                ${canCreateGroup ? `
                    <button onclick="Messages.showNewGroup(); document.getElementById('newMsgOptionsModal').remove();" style="
                        width: 100%;
                        padding: 16px;
                        background: rgba(156, 39, 176, 0.2);
                        border: 1px solid #9c27b0;
                        color: #fff;
                        border-radius: 12px;
                        font-size: 16px;
                        cursor: pointer;
                        display: flex;
                        align-items: center;
                        gap: 12px;
                    ">
                        <span style="font-size: 24px;"></span>
                        <div style="text-align: left;">
                            <div style="font-weight: 600;">Νέα Ομάδα</div>
                            <div style="font-size: 13px; color: #b0bec5;">Δημιουργήστε ομαδική συνομιλία</div>
                        </div>
                    </button>
                ` : ''}
                
                <button onclick="document.getElementById('newMsgOptionsModal').remove()" style="
                    width: 100%;
                    padding: 14px;
                    background: rgba(255,255,255,0.1);
                    border: none;
                    color: #b0bec5;
                    border-radius: 12px;
                    font-size: 15px;
                    cursor: pointer;
                    margin-top: 12px;
                ">Ακύρωση</button>
            </div>
        `;

        modal.onclick = (e) => { if (e.target === modal) modal.remove(); };
        document.body.appendChild(modal);
    },

    // Show new DM modal
    async showNewDM() {
        Utils.showLoading();
        
        try {
            const response = await fetch(`${Config.API_BASE}/api/users/list`);
            const data = await response.json();
            this.users = data.users || [];
            
            // Filter out current user
            const currentUser = Auth.getUser();
            this.users = this.users.filter(u => u.id !== currentUser?.id);
        } catch (error) {
            this.users = [];
        }
        
        Utils.hideLoading();

        const modal = document.createElement('div');
        modal.id = 'newDMModal';
        modal.style.cssText = `
            position: fixed; top: 0; left: 0; width: 100%; height: 100%;
            background: rgba(0,0,0,0.9); z-index: 10000;
            display: flex; flex-direction: column;
        `;

        modal.innerHTML = `
            <div style="
                padding: 20px;
                background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
                display: flex;
                justify-content: space-between;
                align-items: center;
            ">
                <h3 style="color: #fff; margin: 0;">Νέο Μήνυμα</h3>
                <button onclick="document.getElementById('newDMModal').remove()" style="
                    background: rgba(255,255,255,0.2);
                    border: none;
                    color: #fff;
                    font-size: 20px;
                    padding: 5px 10px;
                    border-radius: 6px;
                    cursor: pointer;
                "></button>
            </div>
            
            <div style="padding: 15px;">
                <input type="text" id="userSearchInput" placeholder="Αναζήτηση χρήστη..." oninput="Messages.filterUsers()" style="
                    width: 100%;
                    padding: 12px;
                    background: rgba(255,255,255,0.1);
                    border: 1px solid rgba(255,255,255,0.2);
                    border-radius: 8px;
                    color: #fff;
                    font-size: 14px;
                    box-sizing: border-box;
                ">
            </div>
            
            <div id="usersList" style="flex: 1; overflow-y: auto; padding: 0 15px 15px;">
                ${this.renderUsersList()}
            </div>
        `;

        document.body.appendChild(modal);
    },

    // Render users list
    renderUsersList() {
        if (this.users.length === 0) {
            return '<div style="text-align: center; color: #b0bec5; padding: 20px;">Δεν βρέθηκαν χρήστες</div>';
        }
        
        return this.users.map(user => `
            <div onclick="Messages.startDM(${user.id}, '${Utils.escapeHtml(user.full_name || user.username)}')" style="
                display: flex;
                align-items: center;
                padding: 12px;
                background: rgba(255,255,255,0.05);
                border-radius: 10px;
                margin-bottom: 8px;
                cursor: pointer;
            ">
                <div style="
                    width: 40px;
                    height: 40px;
                    border-radius: 50%;
                    background: #1976d2;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    margin-right: 12px;
                    color: #fff;
                    font-weight: 600;
                ">${(user.full_name || user.username || 'U')[0].toUpperCase()}</div>
                <div>
                    <div style="color: #fff; font-weight: 500;">${Utils.escapeHtml(user.full_name || user.username)}</div>
                    <div style="color: #b0bec5; font-size: 13px;">${Auth.ROLES[user.role] || user.role || ''}</div>
                </div>
            </div>
        `).join('');
    },

    // Filter users in DM modal
    filterUsers() {
        const query = document.getElementById('userSearchInput')?.value.toLowerCase() || '';
        const currentUser = Auth.getUser();
        
        const filtered = this.users.filter(u => 
            u.id !== currentUser?.id && (
                (u.full_name || '').toLowerCase().includes(query) ||
                (u.username || '').toLowerCase().includes(query)
            )
        );
        
        const container = document.getElementById('usersList');
        if (!container) return;
        
        if (filtered.length === 0) {
            container.innerHTML = '<div style="text-align: center; color: #b0bec5; padding: 20px;">Δεν βρέθηκαν</div>';
            return;
        }
        
        container.innerHTML = filtered.map(user => `
            <div onclick="Messages.startDM(${user.id}, '${Utils.escapeHtml(user.full_name || user.username)}')" style="
                display: flex;
                align-items: center;
                padding: 12px;
                background: rgba(255,255,255,0.05);
                border-radius: 10px;
                margin-bottom: 8px;
                cursor: pointer;
            ">
                <div style="
                    width: 40px;
                    height: 40px;
                    border-radius: 50%;
                    background: #1976d2;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    margin-right: 12px;
                    color: #fff;
                    font-weight: 600;
                ">${(user.full_name || user.username || 'U')[0].toUpperCase()}</div>
                <div>
                    <div style="color: #fff; font-weight: 500;">${Utils.escapeHtml(user.full_name || user.username)}</div>
                    <div style="color: #b0bec5; font-size: 13px;">${Auth.ROLES[user.role] || user.role || ''}</div>
                </div>
            </div>
        `).join('');
    },

    // Start DM with user
    async startDM(userId, userName) {
        document.getElementById('newDMModal')?.remove();
        Utils.showLoading();

        try {
            const currentUser = Auth.getUser();
            
            const response = await fetch(`${Config.API_BASE}/api/conversations`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    name: userName,
                    is_group: false,
                    creator_id: currentUser?.id,
                    member_ids: [userId, currentUser?.id]
                })
            });

            const data = await response.json();
            Utils.hideLoading();

            if (data.id) {
                this.currentConversation = { id: data.id, name: userName, is_group: false };
                this.showChatView(this.currentConversation);
                await this.loadMessages(data.id);
            }
        } catch (error) {
            Utils.hideLoading();
            Utils.showToast('Σφάλμα', 'error');
        }
    },

    // Show new group modal (admin/manager only)
    async showNewGroup() {
        if (!this.canCreateGroup()) {
            Utils.showToast('Δεν έχετε δικαίωμα δημιουργίας ομάδας', 'error');
            return;
        }
        
        Utils.showLoading();
        
        try {
            const response = await fetch(`${Config.API_BASE}/api/users/list`);
            const data = await response.json();
            this.users = data.users || [];
        } catch (error) {
            this.users = [];
        }
        
        Utils.hideLoading();

        const modal = document.createElement('div');
        modal.id = 'newGroupModal';
        modal.style.cssText = `
            position: fixed; top: 0; left: 0; width: 100%; height: 100%;
            background: rgba(0,0,0,0.9); z-index: 10000;
            display: flex; flex-direction: column;
        `;

        modal.innerHTML = `
            <div style="
                padding: 20px;
                background: linear-gradient(135deg, #9c27b0 0%, #7b1fa2 100%);
                display: flex;
                justify-content: space-between;
                align-items: center;
            ">
                <h3 style="color: #fff; margin: 0;">Νέα Ομάδα</h3>
                <button onclick="document.getElementById('newGroupModal').remove()" style="
                    background: rgba(255,255,255,0.2);
                    border: none;
                    color: #fff;
                    font-size: 20px;
                    padding: 5px 10px;
                    border-radius: 6px;
                    cursor: pointer;
                "></button>
            </div>
            
            <div style="padding: 15px;">
                <input type="text" id="groupNameInput" placeholder="Όνομα ομάδας..." style="
                    width: 100%;
                    padding: 12px;
                    background: rgba(255,255,255,0.1);
                    border: 1px solid rgba(255,255,255,0.2);
                    border-radius: 8px;
                    color: #fff;
                    font-size: 14px;
                    margin-bottom: 15px;
                    box-sizing: border-box;
                ">
                
                <div style="color: #b0bec5; font-size: 13px; margin-bottom: 10px;">Επιλέξτε μέλη:</div>
            </div>
            
            <div id="groupMembersList" style="flex: 1; overflow-y: auto; padding: 0 15px;">
                ${this.users.map(user => `
                    <label style="
                        display: flex;
                        align-items: center;
                        padding: 12px;
                        background: rgba(255,255,255,0.05);
                        border-radius: 10px;
                        margin-bottom: 8px;
                        cursor: pointer;
                    ">
                        <input type="checkbox" class="group-member-checkbox" value="${user.id}" style="
                            width: 20px;
                            height: 20px;
                            margin-right: 12px;
                        ">
                        <div style="
                            width: 36px;
                            height: 36px;
                            border-radius: 50%;
                            background: #9c27b0;
                            display: flex;
                            align-items: center;
                            justify-content: center;
                            margin-right: 12px;
                            color: #fff;
                            font-weight: 600;
                            font-size: 14px;
                        ">${(user.full_name || user.username || 'U')[0].toUpperCase()}</div>
                        <div style="color: #fff;">${Utils.escapeHtml(user.full_name || user.username)}</div>
                    </label>
                `).join('')}
            </div>
            
            <div style="padding: 15px;">
                <button onclick="Messages.createGroup()" style="
                    width: 100%;
                    padding: 14px;
                    background: linear-gradient(135deg, #9c27b0 0%, #7b1fa2 100%);
                    border: none;
                    color: #fff;
                    border-radius: 8px;
                    font-size: 16px;
                    font-weight: 600;
                    cursor: pointer;
                ">Δημιουργία Ομάδας</button>
            </div>
        `;

        document.body.appendChild(modal);
    },

    // Create group
    async createGroup() {
        if (!this.canCreateGroup()) {
            Utils.showToast('Δεν έχετε δικαίωμα', 'error');
            return;
        }
        
        const name = document.getElementById('groupNameInput')?.value.trim();
        if (!name) {
            Utils.showToast('Εισάγετε όνομα', 'error');
            return;
        }

        const checkboxes = document.querySelectorAll('.group-member-checkbox:checked');
        const memberIds = Array.from(checkboxes).map(cb => parseInt(cb.value));
        
        if (memberIds.length === 0) {
            Utils.showToast('Επιλέξτε μέλη', 'error');
            return;
        }

        const currentUser = Auth.getUser();
        if (currentUser?.id) memberIds.push(currentUser.id);

        document.getElementById('newGroupModal')?.remove();
        Utils.showLoading();

        try {
            const response = await fetch(`${Config.API_BASE}/api/conversations`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    name: name,
                    is_group: true,
                    creator_id: currentUser?.id,
                    member_ids: [...new Set(memberIds)]
                })
            });

            const data = await response.json();
            Utils.hideLoading();

            if (data.id) {
                Utils.showToast('Ομάδα δημιουργήθηκε!', 'success');
                this.currentConversation = { id: data.id, name: name, is_group: true, member_count: memberIds.length };
                this.showChatView(this.currentConversation);
                await this.loadMessages(data.id);
            }
        } catch (error) {
            Utils.hideLoading();
            Utils.showToast('Σφάλμα', 'error');
        }
    },

    // Format time
    formatTime(dateStr) {
        if (!dateStr) return '';
        const date = new Date(dateStr);
        const now = new Date();
        const diff = now - date;
        
        if (diff < 60000) return 'Τώρα';
        if (diff < 3600000) return Math.floor(diff / 60000) + ' λ';
        if (diff < 86400000) return Math.floor(diff / 3600000) + ' ώ';
        if (diff < 604800000) return Math.floor(diff / 86400000) + ' μ';
        
        return date.toLocaleDateString('el-GR');
    },

    // Refresh
    async refresh() {
        if (this.currentConversation) {
            await this.loadMessages(this.currentConversation.id);
        } else {
            await this.loadConversations();
        }
    }
};

if (typeof module !== 'undefined' && module.exports) {
    module.exports = Messages;
}
