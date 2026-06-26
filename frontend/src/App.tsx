import { useEffect, useRef, useState } from 'react';
import { useChat } from './hooks/useChat';
import { Composer } from './components/Composer';
import { MessageBubble } from './components/MessageBubble';
import { Sidebar } from './components/Sidebar';
import { StudentSelector } from './components/StudentSelector';

const STUDENTS = [
  { id: 'stu_001', label: 'Aarav Sharma — B.Tech CSE' },
  { id: 'stu_002', label: 'Priya Iyer — M.Sc Statistics' },
];

const STARTERS = [
  'How many candidates apply for a data engineer role?',
  'What certifications do I need for this role?',
  'What is the typical starting salary for a data engineer?',
  'How should I prepare for data engineering interviews?',
];

export default function App() {
  const [studentId, setStudentId] = useState(STUDENTS[0].id);
  const [sidebarRefresh, setSidebarRefresh] = useState(0);
  const {
    messages,
    streaming,
    error,
    conversationId,
    send,
    loadConversation,
    clearChat,
    clearError,
  } = useChat();

  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: 'smooth',
    });
  }, [messages]);

  // When the student changes, start fresh
  useEffect(() => {
    clearChat();
  }, [studentId, clearChat]);

  async function handleSend(text: string) {
    await send(text, studentId);
    // Refresh the sidebar so a brand-new conversation shows up and
    // existing ones bubble to the top.
    setSidebarRefresh((k) => k + 1);
  }

  async function handleSelect(id: string) {
    await loadConversation(id, studentId);
  }

  function handleNewChat() {
    clearChat();
  }

  return (
    <div className="app-shell">
      <Sidebar
        studentId={studentId}
        currentConversationId={conversationId}
        onSelect={handleSelect}
        onNewChat={handleNewChat}
        refreshKey={sidebarRefresh}
      />

      <div className="app">
        <header className="app-header">
          <div>
            <h1>CareerCompass</h1>
            <p className="tagline">Evidence-based career guidance for students</p>
          </div>
          <StudentSelector
            students={STUDENTS}
            value={studentId}
            onChange={setStudentId}
          />
        </header>

        <main className="chat-area" ref={scrollRef}>
          {messages.length === 0 ? (
            <div className="empty-state">
              <h2>Hi! Ask me anything about your career path.</h2>
              <p>Try one of these to get started:</p>
              <div className="starter-grid">
                {STARTERS.map((s) => (
                  <button
                    key={s}
                    className="starter"
                    onClick={() => handleSend(s)}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m, i) => (
              <MessageBubble
                key={m.id}
                message={m}
                streaming={streaming}
                isLast={i === messages.length - 1}
              />
            ))
          )}
        </main>

        {error && (
          <div className="error-bar">
            <span>{error}</span>
            <button onClick={clearError} aria-label="Dismiss error">×</button>
          </div>
        )}

        <footer className="composer-area">
          <Composer onSend={handleSend} disabled={streaming} />
          <p className="footnote">Enter to send · Shift+Enter for new line</p>
        </footer>
      </div>
    </div>
  );
}