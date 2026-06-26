import { useEffect, useState } from 'react';
import type { Conversation } from '../types';

interface Props {
  studentId: string;
  currentConversationId: string | null;
  onSelect: (id: string) => void;
  onNewChat: () => void;
  refreshKey: number;
}

export function Sidebar({
  studentId,
  currentConversationId,
  onSelect,
  onNewChat,
  refreshKey,
}: Props) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    fetch(`/api/conversations?student_id=${encodeURIComponent(studentId)}`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setConversations)
      .catch((err) => console.error('Sidebar load failed:', err))
      .finally(() => setLoading(false));
  }, [studentId, refreshKey]);

  return (
    <aside className="sidebar">
      <button className="new-chat-btn" onClick={onNewChat}>
        <span>＋</span> New chat
      </button>

      <div className="conv-list">
        {loading && conversations.length === 0 && (
          <p className="conv-empty">Loading...</p>
        )}
        {!loading && conversations.length === 0 && (
          <p className="conv-empty">No previous chats yet</p>
        )}
        {conversations.map((c) => (
          <button
            key={c.id}
            className={`conv-item ${
              c.id === currentConversationId ? 'active' : ''
            }`}
            onClick={() => onSelect(c.id)}
          >
            <div className="conv-title">{c.title}</div>
            <div className="conv-date">{formatRelativeDate(c.updated_at)}</div>
          </button>
        ))}
      </div>
    </aside>
  );
}

function formatRelativeDate(iso: string): string {
  const d = new Date(iso);
  const now = new Date();
  const diffMs = now.getTime() - d.getTime();
  const diffDays = Math.floor(diffMs / 86_400_000);

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}