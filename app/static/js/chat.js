/* CloudChat Frontend Socket.IO Client
 * Strictly uses textContent for all user-supplied strings to prevent XSS.
 */
(() => {
  "use strict";

  const USERNAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{1,31}$/;
  const ROOM_RE = /^[a-z0-9][a-z0-9_-]{1,39}$/;

  const maxMsgLength = Number(document.body.dataset.maxMessageLength || "1000");

  const state = {
    username: "",
    activeRoom: "",
    joinedRooms: new Set(),
    knownRooms: new Set(),
    seenMessageIds: new Set(),
    connected: false,
    reconnecting: false,
  };

  // DOM references
  const authModal = document.getElementById("auth-modal");
  const identityForm = document.getElementById("identity-form");
  const usernameInput = document.getElementById("username-input");
  const initialRoomInput = document.getElementById("initial-room-input");
  const modalError = document.getElementById("modal-error");

  const currentUserPill = document.getElementById("current-user-pill");
  const currentUsernameLabel = document.getElementById("current-username-label");
  const switchUserBtn = document.getElementById("switch-user-btn");

  const activeRoomBadge = document.getElementById("active-room-badge");
  const chatRoomTitle = document.getElementById("chat-room-title");
  const chatRoomSubtitle = document.getElementById("chat-room-subtitle");
  const leaveRoomBtn = document.getElementById("leave-room-btn");

  const connectionStatus = document.getElementById("connection-status");
  const connectionStatusText = document.getElementById("connection-status-text");

  const roomListEl = document.getElementById("room-list");
  const createRoomForm = document.getElementById("create-room-form");
  const newRoomInput = document.getElementById("new-room-input");
  const refreshRoomsBtn = document.getElementById("refresh-rooms-btn");

  const messagesContainer = document.getElementById("messages-container");
  const emptyState = document.getElementById("empty-state");
  const messageForm = document.getElementById("message-form");
  const messageInput = document.getElementById("message-input");
  const sendBtn = document.getElementById("send-btn");
  const charCounter = document.getElementById("char-counter");

  const onlineUsersList = document.getElementById("online-users-list");
  const onlineCountBadge = document.getElementById("online-count-badge");
  const toastContainer = document.getElementById("toast-container");

  const roomsSidebar = document.getElementById("rooms-sidebar");
  const usersSidebar = document.getElementById("users-sidebar");
  const toggleSidebarBtn = document.getElementById("toggle-sidebar-btn");
  const toggleUsersBtn = document.getElementById("toggle-users-btn");

  // Initialize existing rooms from server-rendered list
  document.querySelectorAll("#room-list .room-item").forEach((btn) => {
    const rid = btn.dataset.roomId;
    if (rid) state.knownRooms.add(rid);
  });

  // Single Socket.IO instance (listeners registered once to avoid duplicates on reconnect)
  const socket = io({
    autoConnect: false,
    reconnection: true,
    reconnectionAttempts: Infinity,
    reconnectionDelay: 1000,
    reconnectionDelayMax: 5000,
    transports: ["polling", "websocket"],
  });

  function generateClientMsgId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return `msg-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
  }

  function formatTime(isoString) {
    if (!isoString) return "";
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return "";
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function setConnectionState(mode, label) {
    connectionStatus.className = `status-badge status-${mode}`;
    connectionStatusText.textContent = label;
    state.connected = mode === "connected";
    updateComposerState();
  }

  function updateComposerState() {
    const enabled = state.connected && Boolean(state.activeRoom);
    messageInput.disabled = !enabled;
    sendBtn.disabled = !enabled;
    messageInput.placeholder = enabled
      ? `Message #${state.activeRoom}...`
      : "Join a room to send a message...";
  }

  function showToast(message, variant = "error") {
    const toast = document.createElement("div");
    toast.className = variant === "info" ? "toast info" : "toast";

    const textSpan = document.createElement("span");
    textSpan.textContent = message;

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "toast-close";
    closeBtn.textContent = "×";
    closeBtn.setAttribute("aria-label", "Dismiss notification");
    closeBtn.addEventListener("click", () => toast.remove());

    toast.appendChild(textSpan);
    toast.appendChild(closeBtn);
    toastContainer.appendChild(toast);

    window.setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, 6000);
  }

  function showModalError(msg) {
    if (!msg) {
      modalError.textContent = "";
      modalError.classList.add("hidden");
      return;
    }
    modalError.textContent = msg;
    modalError.classList.remove("hidden");
  }

  function renderRoomList() {
    const sorted = Array.from(state.knownRooms).sort();
    roomListEl.textContent = "";

    sorted.forEach((roomId) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = roomId === state.activeRoom ? "room-item active" : "room-item";
      btn.dataset.roomId = roomId;

      const hash = document.createElement("span");
      hash.className = "room-hash";
      hash.textContent = "#";

      const name = document.createElement("span");
      name.className = "room-name";
      name.textContent = roomId;

      btn.appendChild(hash);
      btn.appendChild(name);
      btn.addEventListener("click", () => {
        roomsSidebar.classList.remove("open");
        joinRoom(roomId);
      });

      li.appendChild(btn);
      roomListEl.appendChild(li);
    });
  }

  function renderOnlineUsers(users) {
    onlineUsersList.textContent = "";
    const list = Array.isArray(users) ? users : [];
    onlineCountBadge.textContent = String(list.length);

    if (!state.activeRoom) {
      const li = document.createElement("li");
      li.className = "empty-users muted";
      li.textContent = "Join a room to see active members.";
      onlineUsersList.appendChild(li);
      return;
    }

    if (list.length === 0) {
      const li = document.createElement("li");
      li.className = "empty-users muted";
      li.textContent = "No active users.";
      onlineUsersList.appendChild(li);
      return;
    }

    list.forEach((uname) => {
      const li = document.createElement("li");
      li.className = "user-entry";

      const dot = document.createElement("span");
      dot.className = "user-presence-dot";

      const nameSpan = document.createElement("span");
      nameSpan.textContent = uname;

      li.appendChild(dot);
      li.appendChild(nameSpan);

      if (uname === state.username) {
        const selfTag = document.createElement("span");
        selfTag.className = "user-self-tag";
        selfTag.textContent = "(you)";
        li.appendChild(selfTag);
      }

      onlineUsersList.appendChild(li);
    });
  }

  function clearMessagesView(emptyHeading, emptySubtitle) {
    state.seenMessageIds.clear();
    messagesContainer.textContent = "";
    const box = document.createElement("div");
    box.id = "empty-state";
    box.className = "empty-state";

    const icon = document.createElement("div");
    icon.className = "empty-icon";
    icon.textContent = "💬";

    const h3 = document.createElement("h3");
    h3.textContent = emptyHeading;

    const p = document.createElement("p");
    p.textContent = emptySubtitle;

    box.appendChild(icon);
    box.appendChild(h3);
    box.appendChild(p);
    messagesContainer.appendChild(box);
  }

  function removeEmptyStateIfPresent() {
    const currentEmpty = messagesContainer.querySelector("#empty-state");
    if (currentEmpty) currentEmpty.remove();
  }

  function appendMessage(msg) {
    if (!msg || !msg.id || msg.room_id !== state.activeRoom) return;
    if (state.seenMessageIds.has(msg.id)) return;
    state.seenMessageIds.add(msg.id);

    removeEmptyStateIfPresent();

    const card = document.createElement("article");
    card.className = msg.username === state.username ? "message-card own" : "message-card";

    const avatar = document.createElement("div");
    avatar.className = "msg-avatar";
    avatar.textContent = (msg.username || "?").slice(0, 2);

    const body = document.createElement("div");
    body.className = "msg-body";

    const meta = document.createElement("div");
    meta.className = "msg-meta";

    const author = document.createElement("span");
    author.className = "msg-author";
    author.textContent = msg.username || "unknown";

    const timeEl = document.createElement("time");
    timeEl.className = "msg-time";
    timeEl.dateTime = msg.timestamp || "";
    timeEl.textContent = formatTime(msg.timestamp);

    meta.appendChild(author);
    meta.appendChild(timeEl);

    const contentEl = document.createElement("p");
    contentEl.className = "msg-content";
    contentEl.textContent = msg.content || "";

    body.appendChild(meta);
    body.appendChild(contentEl);

    card.appendChild(avatar);
    card.appendChild(body);
    messagesContainer.appendChild(card);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  }

  function appendSystemNotice(text) {
    removeEmptyStateIfPresent();
    const notice = document.createElement("div");
    notice.className = "system-event";
    notice.textContent = text;
    messagesContainer.appendChild(notice);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  }

  function updateActiveRoomHeader(roomId) {
    if (!roomId) {
      activeRoomBadge.textContent = "No room joined";
      chatRoomTitle.textContent = "Welcome to CloudChat";
      chatRoomSubtitle.textContent = "Select or create a room to start messaging in real time.";
      leaveRoomBtn.classList.add("hidden");
    } else {
      activeRoomBadge.textContent = `#${roomId}`;
      chatRoomTitle.textContent = `#${roomId}`;
      chatRoomSubtitle.textContent = "Live room — latest 50 messages persisted in Redis.";
      leaveRoomBtn.classList.remove("hidden");
    }
    renderRoomList();
    updateComposerState();
  }

  function joinRoom(rawRoom) {
    const roomId = String(rawRoom || "").trim().toLowerCase();
    if (!ROOM_RE.test(roomId)) {
      showToast("Room name must be 2–40 chars using letters, numbers, hyphens, or underscores.");
      return;
    }
    if (!state.username) {
      authModal.classList.remove("hidden");
      return;
    }

    const previousRoom = state.activeRoom;
    if (previousRoom && previousRoom !== roomId && state.joinedRooms.has(previousRoom)) {
      socket.emit("leave_room", { room_id: previousRoom });
      state.joinedRooms.delete(previousRoom);
    }

    state.activeRoom = roomId;
    state.knownRooms.add(roomId);
    clearMessagesView(`#${roomId}`, "Loading message history...");
    updateActiveRoomHeader(roomId);

    socket.emit("join_room", { username: state.username, room_id: roomId }, (ack) => {
      if (!ack || !ack.ok) {
        const msg = ack && ack.error ? ack.error : "Could not join room.";
        showToast(msg);
        state.activeRoom = "";
        updateActiveRoomHeader("");
        renderOnlineUsers([]);
        clearMessagesView("Unable to join room", msg);
        return;
      }
      state.joinedRooms.add(roomId);
      renderOnlineUsers(ack.users || []);
    });
  }

  function leaveCurrentRoom() {
    if (!state.activeRoom) return;
    const targetRoom = state.activeRoom;
    socket.emit("leave_room", { room_id: targetRoom }, (ack) => {
      if (ack && !ack.ok) {
        showToast(ack.error || "Failed to leave room.");
        return;
      }
      state.joinedRooms.delete(targetRoom);
      state.activeRoom = "";
      updateActiveRoomHeader("");
      renderOnlineUsers([]);
      clearMessagesView("Left room", `You left #${targetRoom}. Choose another room to continue.`);
    });
  }

  async function refreshRoomsFromServer() {
    try {
      const resp = await fetch("/api/rooms");
      if (!resp.ok) return;
      const data = await resp.json();
      if (Array.isArray(data.rooms)) {
        data.rooms.forEach((r) => state.knownRooms.add(r));
        renderRoomList();
      }
    } catch (_err) {
      showToast("Unable to refresh room list.");
    }
  }

  // Register Socket.IO listeners ONCE
  socket.on("connect", () => {
    setConnectionState("connected", "Connected");
    if (state.reconnecting && state.activeRoom && state.username) {
      state.reconnecting = false;
      showToast("Reconnected to CloudChat.", "info");
      joinRoom(state.activeRoom);
    } else if (state.activeRoom && state.username && !state.joinedRooms.has(state.activeRoom)) {
      joinRoom(state.activeRoom);
    }
  });

  socket.on("disconnect", (reason) => {
    state.joinedRooms.clear();
    if (reason === "io client disconnect") {
      setConnectionState("disconnected", "Disconnected");
    } else {
      state.reconnecting = true;
      setConnectionState("reconnecting", "Reconnecting...");
    }
  });

  socket.on("connect_error", () => {
    state.reconnecting = true;
    setConnectionState("reconnecting", "Connection error — retrying");
  });

  socket.on("message_history", (payload) => {
    if (!payload || payload.room_id !== state.activeRoom) return;
    const msgs = Array.isArray(payload.messages) ? payload.messages : [];
    if (msgs.length === 0) {
      clearMessagesView(`#${state.activeRoom} is quiet`, "Send the first message to start the conversation.");
      return;
    }
    state.seenMessageIds.clear();
    messagesContainer.textContent = "";
    msgs.forEach(appendMessage);
  });

  socket.on("receive_message", (msg) => {
    appendMessage(msg);
  });

  socket.on("user_joined", (payload) => {
    if (!payload || payload.room_id !== state.activeRoom) return;
    appendSystemNotice(`${payload.username} joined #${payload.room_id}`);
  });

  socket.on("user_left", (payload) => {
    if (!payload || payload.room_id !== state.activeRoom) return;
    appendSystemNotice(`${payload.username} left #${payload.room_id}`);
  });

  socket.on("active_users", (payload) => {
    if (!payload || payload.room_id !== state.activeRoom) return;
    renderOnlineUsers(payload.users || []);
  });

  socket.on("error_message", (payload) => {
    const text = payload && payload.message ? payload.message : "An unexpected error occurred.";
    showToast(text);
  });

  // UI Event Listeners
  identityForm.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const uname = usernameInput.value.trim();
    const room = initialRoomInput.value.trim().toLowerCase();

    if (!USERNAME_RE.test(uname)) {
      showModalError("Username must be 2–32 chars (letters, numbers, ., _, -).");
      return;
    }
    if (!ROOM_RE.test(room)) {
      showModalError("Room name must be 2–40 chars (letters, numbers, -, _).");
      return;
    }

    showModalError("");
    const usernameChanged = state.username && state.username !== uname;
    state.username = uname;
    currentUsernameLabel.textContent = uname;
    currentUserPill.classList.remove("hidden");
    authModal.classList.add("hidden");

    if (usernameChanged && socket.connected) {
      socket.disconnect();
    }
    state.activeRoom = room;
    state.knownRooms.add(room);
    if (!socket.connected) {
      setConnectionState("reconnecting", "Connecting...");
      socket.connect();
    } else {
      joinRoom(room);
    }
  });

  switchUserBtn.addEventListener("click", () => {
    usernameInput.value = state.username;
    initialRoomInput.value = state.activeRoom || "general";
    showModalError("");
    authModal.classList.remove("hidden");
  });

  createRoomForm.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const roomId = newRoomInput.value.trim().toLowerCase();
    if (!ROOM_RE.test(roomId)) {
      showToast("Room name must be 2–40 chars (letters, numbers, -, _).");
      return;
    }
    newRoomInput.value = "";
    joinRoom(roomId);
  });

  leaveRoomBtn.addEventListener("click", leaveCurrentRoom);
  refreshRoomsBtn.addEventListener("click", refreshRoomsFromServer);

  messageInput.addEventListener("input", () => {
    charCounter.textContent = `${messageInput.value.length} / ${maxMsgLength}`;
  });

  messageInput.addEventListener("keydown", (evt) => {
    if (evt.key === "Enter" && !evt.shiftKey) {
      evt.preventDefault();
      messageForm.requestSubmit();
    }
  });

  messageForm.addEventListener("submit", (evt) => {
    evt.preventDefault();
    if (!state.connected || !state.activeRoom) return;

    const content = messageInput.value.trim();
    if (!content) {
      showToast("Cannot send an empty message.");
      return;
    }
    if (content.length > maxMsgLength) {
      showToast(`Message exceeds ${maxMsgLength} character limit.`);
      return;
    }

    const clientMsgId = generateClientMsgId();
    const targetRoom = state.activeRoom;
    messageInput.value = "";
    charCounter.textContent = `0 / ${maxMsgLength}`;

    socket.emit(
      "send_message",
      {
        room_id: targetRoom,
        content,
        client_msg_id: clientMsgId,
      },
      (ack) => {
        if (!ack || !ack.ok) {
          showToast((ack && ack.error) || "Failed to deliver message.");
          return;
        }
        if (ack.message) {
          appendMessage(ack.message);
        }
      }
    );
  });

  toggleSidebarBtn.addEventListener("click", () => {
    roomsSidebar.classList.toggle("open");
    usersSidebar.classList.remove("open");
  });

  toggleUsersBtn.addEventListener("click", () => {
    usersSidebar.classList.toggle("open");
    roomsSidebar.classList.remove("open");
  });

  renderRoomList();
})();
