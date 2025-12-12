import { AzureCommunicationTokenCredential } from '@azure/communication-common';
import { CommunicationIdentityClient } from '@azure/communication-identity';
import { CallClient, CallAgent, Call, DeviceManager, Features } from '@azure/communication-calling';
import { ChatClient, ChatThreadClient } from '@azure/communication-chat';

const logEl = document.getElementById('log') as HTMLPreElement;
function log(msg: string) {
  console.log(msg);
  logEl.textContent += `\n${new Date().toISOString()}: ${msg}`;
  logEl.scrollTop = logEl.scrollHeight;
}

type JoinConfig = {
  acsConnectionString?: string;
  meetingLink?: string;
  autoJoin?: boolean;
};

let callAgent: CallAgent | null = null;
let call: Call | null = null;
let deviceManager: DeviceManager | null = null;
let pendingUnmute = false;
let isJoining = false;

// Chat-related variables
let chatClient: ChatClient | null = null;
let chatThreadClient: ChatThreadClient | null = null;

async function initializeDevices() {
  try {
    const callClient = new CallClient();
    deviceManager = await callClient.getDeviceManager();
    
    // Request microphone permissions
    await deviceManager.askDevicePermission({ audio: true, video: false });
    
    // Get microphones and speakers
  const microphones = await deviceManager.getMicrophones();
  const speakers = await deviceManager.getSpeakers();
    
    log(`Found ${microphones.length} microphones and ${speakers.length} speakers`);
    
    // Prefer the virtual mic to avoid echo and carry bot TTS
    const preferredMic = microphones.find(m => /virtual|bot|mic_sink/i.test(m.name)) || microphones[0];
    if (preferredMic) {
      await deviceManager.selectMicrophone(preferredMic);
      log(`Selected microphone: ${preferredMic.name}`);
    }

    // Prefer the speakers sink for output
    const preferredSpk = speakers.find(s => /speakers|bot|sink/i.test(s.name)) || speakers[0];
    if (preferredSpk) {
      await deviceManager.selectSpeaker(preferredSpk);
      log(`Selected speaker: ${preferredSpk.name}`);
    }
    
    return true;
  } catch (error: any) {
    log(`Device initialization failed: ${error.message}`);
    return false;
  }
}

async function initializeChat(token: string, meetingLink: string) {
  try {
    log('Initializing chat client...');
    const tokenCredential = new AzureCommunicationTokenCredential(token);
    
    // Extract endpoint from connection string or use default
    const connStr = (document.getElementById('acsConnectionString') as HTMLInputElement)?.value?.trim?.() || '';
    let endpoint = 'https://acs-teams-interop.communication.azure.com/';
    
    if (connStr) {
      const endpointMatch = connStr.match(/endpoint=([^;]+)/);
      if (endpointMatch) {
        endpoint = endpointMatch[1];
      }
    }
    
    chatClient = new ChatClient(endpoint, tokenCredential);
    log('Chat client created successfully');
    
    // Show the chat interface
    const chatSection = document.getElementById('chatSection');
    if (chatSection) {
      chatSection.style.display = 'block';
    }
    
    // Add welcome message and update status
    addMessageToChat('System', 'Chat initialized. Attempting to connect to Teams meeting chat...', false);
    updateChatStatus('Connecting...', '#3498db');
    
    // Immediately try to connect to chat thread
    await connectToChatThread();
    
    return true;
  } catch (error: any) {
    log(`Chat initialization failed: ${error.message}`);
    return false;
  }
}

async function connectToChatThread() {
  try {
    if (!chatClient) {
      log('Chat client not available');
      return;
    }
    
    // If already connected, don't try again
    if (chatThreadClient) {
      log('Already connected to chat thread');
      return;
    }

    log('Attempting to connect to Teams meeting chat...');
    
    // For Teams interop, try multiple approaches to find the chat thread
    let threadFound = false;
    
    try {
      // Method 1: Try to list available chat threads
      log('Searching for available chat threads...');
      const threadsResult = chatClient.listChatThreads();
      
      for await (const thread of threadsResult) {
        log(`Found chat thread: ${thread.id} - Topic: "${thread.topic || 'No topic'}"`);
        
        try {
          // Try to connect to each thread and test access
          const testClient = chatClient.getChatThreadClient(thread.id);
          
          // Test if we can access this thread by trying to get properties
          const threadProperties = await testClient.getProperties();
          log(`Successfully connected to thread: ${thread.id} (Topic: ${threadProperties.topic})`);
          
          chatThreadClient = testClient;
          threadFound = true;
          
          // Set up real-time notifications
          await setupChatNotifications();
          
          // Load recent messages
          await loadRecentMessages();
          
          addMessageToChat('System', 'Successfully connected to Teams meeting chat! You can now send messages.', false);
          updateChatStatus('Connected', '#27ae60');
          return;
          
        } catch (accessError: any) {
          log(`Cannot access thread ${thread.id}: ${accessError.message}`);
          continue;
        }
      }
      
      if (!threadFound) {
        log('No accessible chat threads found through listing method');
      }
      
    } catch (listError: any) {
      log(`Thread listing failed: ${listError.message}`);
    }
    
    // Method 2: Try to create or join a meeting-based thread if listing failed
    if (!threadFound) {
      log('Trying alternative chat connection method...');
      try {
        // For Teams interop, sometimes we need to wait for the meeting to establish chat
        // Enable chat client for receiving messages even without explicit thread
        await setupChatNotifications();
        addMessageToChat('System', 'Chat client ready. Waiting for Teams meeting chat to become available...', false);
        updateChatStatus('Waiting for Teams Chat', '#f39c12');
        
        // Set a flag to retry connection (shorter interval)
        setTimeout(async () => {
          if (!chatThreadClient) {
            log('Retrying chat thread connection...');
            await connectToChatThread();
          }
        }, 2000); // Retry after 2 seconds
        
      } catch (fallbackError: any) {
        log(`Fallback chat setup failed: ${fallbackError.message}`);
        addMessageToChat('System', 'Chat setup partially completed. Some features may be limited.', false);
      }
    }
    
  } catch (error: any) {
    log(`Failed to connect to chat thread: ${error.message}`);
    addMessageToChat('System', `Chat connection error: ${error.message}`, false);
  }
}

async function setupChatNotifications() {
  try {
    if (!chatClient) return;
    
    log('Setting up real-time notifications...');
    
    // Start real-time notifications
    await chatClient.startRealtimeNotifications();
    
    // Listen for new messages
    chatClient.on('chatMessageReceived', (e) => {
      const senderName = e.senderDisplayName || 'Unknown';
      const message = e.message || '';
      log(`Received message from ${senderName}: ${message}`);
      addMessageToChat(senderName, message, false);
    });
    
    log('Real-time notifications enabled');
    
  } catch (error: any) {
    log(`Failed to set up notifications: ${error.message}`);
  }
}

async function loadRecentMessages() {
  try {
    if (!chatThreadClient) return;
    
    log('Loading recent chat messages...');
    
    // Get recent messages (last 20)
    const messages = chatThreadClient.listMessages({ maxPageSize: 20 });
    const messageArray = [];
    
    for await (const message of messages) {
      messageArray.push(message);
    }
    
    // Sort by creation time (oldest first) and display
    messageArray
      .filter(msg => msg.type === 'text' && msg.content?.message)
      .sort((a, b) => new Date(a.createdOn!).getTime() - new Date(b.createdOn!).getTime())
      .forEach(message => {
        const senderName = message.senderDisplayName || 'Unknown';
        addMessageToChat(senderName, message.content!.message!, false);
      });
    
    log(`Loaded ${messageArray.length} recent messages`);
    
  } catch (error: any) {
    log(`Failed to load recent messages: ${error.message}`);
  }
}

async function join(_unused?: string, linkArg?: string) {
  try {
    if (call || isJoining) {
      log('Join already in progress or active; ignoring duplicate request');
      return;
    }
    isJoining = true;
    // Require connection string -> create a new user and token
    const connStr = (document.getElementById('acsConnectionString') as HTMLInputElement)?.value?.trim?.();
    let token: string | undefined;
    const link = (linkArg ?? (document.getElementById('meetingLink') as HTMLInputElement)?.value)?.trim?.();
    if (!connStr) { alert('ACS connection string is required'); return; }
    if (!link) {
      alert('Meeting link is required');
      return;
    }

    try {
      log('Creating ACS user and access token from connection string...');
      const identityClient = new CommunicationIdentityClient(connStr);
      const user = await identityClient.createUser();
      const tokenResponse = await identityClient.getToken(user, ['voip', 'chat']);
      token = tokenResponse.token;
      log('Access token created successfully');
    } catch (e: any) {
      log(`Failed to create token from connection string: ${e?.message || e}`);
      alert('Could not create token from connection string.');
      return;
    }

    log('Initializing devices...');
    const devicesReady = await initializeDevices();
    if (!devicesReady) {
      log('Warning: Device initialization failed, continuing anyway...');
    }

  const callClient = new CallClient();
    const tokenCredential = new AzureCommunicationTokenCredential(token!);
    
    log('Creating call agent...');
    callAgent = await callClient.createCallAgent(tokenCredential, { 
      displayName: 'Interview Bot'
    });

    // Initialize chat client
    await initializeChat(token!, link);

    const locator = { meetingLink: link } as any;
    log('Joining meeting...');
  call = callAgent.join(locator);

    call.on('stateChanged', async () => {
      const state = call?.state;
      log(`Call state: ${state}`);

      if (state === 'InLobby') {
        log('Waiting in lobby to be admitted...');
        pendingUnmute = true; // try unmute after admitted
      }

      if (state === 'Connected') {
        // On connect, attempt to unmute once conditions allow it
        if (call?.isMuted) {
          try {
            await call.unmute();
            log('Microphone unmuted successfully');
            pendingUnmute = false;
          } catch (error: any) {
            log(`Failed to unmute: ${error?.message || error}`);
            // If recording/transcription consent blocks unmute, wait for state changes and retry
            pendingUnmute = true;
          }
        }
        
        // Connect to chat thread when call is connected (only if not already connected)
        if (chatClient && !chatThreadClient) {
          log('Call connected - attempting immediate chat thread connection...');
          await connectToChatThread();
        }
      }
    });
    // React to recording/transcription changes; retry unmute if previously blocked
    try {
      const recording = call.feature(Features.Recording);
      recording.on('isRecordingActiveChanged', async () => {
        log(`Recording active: ${recording.isRecordingActive}`);
        if (pendingUnmute && call?.state === 'Connected' && call.isMuted) {
          try { await call.unmute(); log('Unmuted after recording state change'); pendingUnmute = false; } catch (e:any) { log(`Retry unmute failed: ${e?.message||e}`);} }
      });
    } catch {}

    try {
      const transcription = (call as any).feature?.(Features.Transcription);
      if (transcription) {
        transcription.on('isTranscriptionActiveChanged', async () => {
          log(`Transcription active: ${transcription.isTranscriptionActive}`);
          if (pendingUnmute && call?.state === 'Connected' && call.isMuted) {
            try { await call.unmute(); log('Unmuted after transcription state change'); pendingUnmute = false; } catch (e:any) { log(`Retry unmute failed: ${e?.message||e}`);} }
        });
      }
    } catch {}

    // Keep an eye on mute state changes
    call.on('isMutedChanged', async () => {
      log(`Microphone ${call?.isMuted ? 'muted' : 'unmuted'}`);
      if (pendingUnmute && !call?.isMuted) {
        pendingUnmute = false;
      }
    });

    // Monitor call connection
    callAgent.on('connectionStateChanged', (args) => {
      log(`Agent connection: ${args.oldValue} -> ${args.newValue}${(args as any).reason ? ' (' + (args as any).reason + ')' : ''}`);
    });

    // Monitor call participants
    call.on('remoteParticipantsUpdated', (e) => {
      log(`Participants updated: +${e.added.length}, -${e.removed.length}`);
      e.added.forEach(participant => {
        log(`Participant joined: ${participant.displayName || 'Unknown'}`);
      });
    });

    // Monitor mute state
    call.on('isMutedChanged', () => {
      log(`Microphone ${call?.isMuted ? 'muted' : 'unmuted'}`);
    });

    log('Join request sent successfully');

  } catch (e: any) {
    log(`Error: ${e?.message || e}`);
  isJoining = false;
  }
}

// Handle page visibility to maintain call quality
document.addEventListener('visibilitychange', () => {
  if (document.hidden) {
    log('Page hidden - maintaining call in background');
  } else {
    log('Page visible - call active');
  }
});

// Chat functions
async function sendMessage() {
  const chatInput = document.getElementById('chatInput') as HTMLInputElement;
  const message = chatInput.value.trim();
  
  if (!message) {
    return;
  }
  
  if (!chatClient) {
    log('Chat not initialized. Please join a meeting first.');
    addMessageToChat('System', 'Please join a meeting first to enable chat.', false);
    return;
  }
  
  try {
    log(`Attempting to send message: ${message}`);
    
    // Try multiple methods to send the message
    let messageSent = false;
    
    // Method 1: Try with chatThreadClient if available
    if (chatThreadClient) {
      try {
        log('Sending via chat thread client...');
        const sendResult = await chatThreadClient.sendMessage({
          content: message
        });
        
        log(`Message sent successfully with ID: ${sendResult.id}`);
        addMessageToChat('You', message, true);
        messageSent = true;
        
      } catch (threadError: any) {
        log(`Chat thread send failed: ${threadError.message}`);
      }
    }
    
    // Method 2: If thread client failed, try to reconnect and send
    if (!messageSent) {
      log('Trying to reconnect to chat thread...');
      await connectToChatThread();
      
      if (chatThreadClient) {
        try {
          const sendResult = await chatThreadClient.sendMessage({
            content: message
          });
          
          log(`Message sent after reconnect with ID: ${sendResult.id}`);
          addMessageToChat('You', message, true);
          messageSent = true;
          
        } catch (retryError: any) {
          log(`Retry send failed: ${retryError.message}`);
        }
      }
    }
    
    // Method 3: Fallback - show message locally and provide guidance
    if (!messageSent) {
      log('Unable to send to Teams chat, showing locally');
      addMessageToChat('You (Not Sent to Teams)', message, true);
      addMessageToChat('System', 'Message could not be sent to Teams. This may be because:\n• Teams meeting chat is disabled\n• Insufficient permissions\n• Network connectivity issues\nTry rejoining the meeting or check with the meeting organizer.', false);
    }
    
    // Always clear input
    chatInput.value = '';
    
  } catch (error: any) {
    log(`Send message error: ${error.message}`);
    addMessageToChat('System', `Error: ${error.message}`, false);
    addMessageToChat('You (Error)', message, true);
    chatInput.value = '';
  }
}

function addMessageToChat(sender: string, message: string, isOwnMessage: boolean = false) {
  const chatMessages = document.getElementById('chatMessages');
  if (!chatMessages) return;
  
  const messageDiv = document.createElement('div');
  messageDiv.style.marginBottom = '10px';
  messageDiv.style.padding = '8px';
  messageDiv.style.borderRadius = '4px';
  messageDiv.style.backgroundColor = isOwnMessage ? '#e3f2fd' : '#f5f5f5';
  
  const senderSpan = document.createElement('strong');
  senderSpan.textContent = `${sender}: `;
  
  const messageText = document.createTextNode(message);
  
  messageDiv.appendChild(senderSpan);
  messageDiv.appendChild(messageText);
  
  chatMessages.appendChild(messageDiv);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function updateChatStatus(status: string, color: string = '#666') {
  const statusElement = document.getElementById('chatStatus');
  if (statusElement) {
    statusElement.textContent = `(${status})`;
    statusElement.style.color = color;
  }
}

async function retryChatConnection() {
  log('Manual chat retry requested');
  updateChatStatus('Retrying...', '#f39c12');
  addMessageToChat('System', 'Attempting to reconnect to Teams chat...', false);
  
  // Reset chat clients
  chatThreadClient = null;
  
  if (chatClient) {
    try {
      // Reset chat client
      chatClient = null;
    } catch (e) {
      // Ignore errors
    }
  }
  
  // Reinitialize chat
  const connStr = (document.getElementById('acsConnectionString') as HTMLInputElement)?.value?.trim?.() || '';
  const link = (document.getElementById('meetingLink') as HTMLInputElement)?.value?.trim?.() || '';
  
  if (connStr && link) {
    // Get token again
    try {
      const identityClient = new CommunicationIdentityClient(connStr);
      const user = await identityClient.createUser();
      const tokenResponse = await identityClient.getToken(user, ['voip', 'chat']);
      
      await initializeChat(tokenResponse.token, link);
      await connectToChatThread();
      
    } catch (error: any) {
      log(`Retry failed: ${error.message}`);
      addMessageToChat('System', `Retry failed: ${error.message}`, false);
      updateChatStatus('Failed', '#e74c3c');
    }
  } else {
    addMessageToChat('System', 'Please ensure connection string and meeting link are provided.', false);
    updateChatStatus('Configuration Missing', '#e74c3c');
  }
}

// Event listeners
document.getElementById('joinBtn')!.addEventListener('click', () => join());

// Chat event listeners
document.getElementById('sendBtn')!.addEventListener('click', sendMessage);
document.getElementById('retryChatBtn')!.addEventListener('click', retryChatConnection);
document.getElementById('chatInput')!.addEventListener('keypress', (e) => {
  if (e.key === 'Enter') {
    sendMessage();
  }
});

// Ready to accept input from Teams bot
log('Web application loaded and ready for Teams bot interaction');

// Allow bot to pre-fill fields via query params or injected window.config
try {
  const params = new URLSearchParams(window.location.search);
  const cfg: any = (window as any).botConfig || {};
  const connFromQuery = params.get('acsConnectionString') || cfg.acsConnectionString;
  const linkFromQuery = params.get('meetingLink') || cfg.meetingLink;
  const auto = (params.get('autoJoin') || cfg.autoJoin) === 'true' || cfg.autoJoin === true;
  if (connFromQuery) {
    (document.getElementById('acsConnectionString') as HTMLInputElement).value = connFromQuery;
    log('Prefilled ACS connection string');
  }
  if (linkFromQuery) {
    (document.getElementById('meetingLink') as HTMLInputElement).value = linkFromQuery;
    log('Prefilled meeting link');
  }
  if (auto && connFromQuery && linkFromQuery) {
    log('Auto-joining with provided parameters...');
    join(undefined, linkFromQuery);
  }
} catch {}

// Expose helpers so Selenium can invoke them
(window as any).botLeaveCall = async () => {
  try {
    if (call) {
      await call.hangUp();
      log('Left the call');
  isJoining = false;
    }
  } catch (e:any) { log(`Hang up failed: ${e?.message||e}`); }
};

(window as any).botEndCallForEveryone = async () => {
  // Not supported via Web Calling SDK for Teams interop; requires Call Automation server-side and likely not permitted for Teams meetings
  log('End-for-everyone is not supported in Teams interop via Web SDK.');
};
