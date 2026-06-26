import { useCallback, useRef, useState } from 'react';
import type { Message, MetaFrame, StoredMessage } from '../types';

interface UseChatReturn {
  messages: Message[];
  streaming: boolean;
  error: string | null;
  conversationId: string | null;
  send: (text: string, studentId: string) => Promise<void>;
  loadConversation: (conversationId: string, studentId: string) => Promise<void>;
  clearChat: () => void;
  clearError: () => void;
}

export function useChat(): UseChatReturn {
  const [messages, setMessages] = useState<Message[]>([]);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const send = useCallback(
    async (text: string, studentId: string) => {
      if (streaming || !text.trim()) return;

      const userMsg: Message = {
        id: crypto.randomUUID(),
        role: 'user',
        content: text.trim(),
      };
      const assistantId = crypto.randomUUID();
      const assistantMsg: Message = {
        id: assistantId,
        role: 'assistant',
        content: '',
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setStreaming(true);
      setError(null);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            student_id: studentId,
            message: text.trim(),
            conversation_id: conversationId,  // null => create new
          }),
          signal: controller.signal,
        });

        if (!res.ok) {
          const body = await res.text();
          throw new Error(`Request failed (${res.status}): ${body}`);
        }
        if (!res.body) throw new Error('No response body from server');

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const events = buffer.split('\n\n');
          buffer = events.pop() ?? '';

          for (const event of events) {
            const line = event.trim();
            if (!line.startsWith('data:')) continue;
            const payload = JSON.parse(line.slice(5).trim());

            switch (payload.type) {
              case 'meta': {
                const { type: _t, ...meta } = payload;
                // Capture conversation_id for subsequent turns
                if (meta.conversation_id) {
                  setConversationId(meta.conversation_id);
                }
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantId ? { ...m, meta: meta as MetaFrame } : m
                  )
                );
                break;
              }
              case 'text':
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantId
                      ? { ...m, content: m.content + payload.text }
                      : m
                  )
                );
                break;
              case 'error':
                throw new Error(payload.message ?? 'Streaming error');
              case 'done':
                break;
            }
          }
        }
      } catch (err) {
        if ((err as Error).name === 'AbortError') return;
        setError((err as Error).message);
      } finally {
        setStreaming(false);
        abortRef.current = null;
      }
    },
    [streaming, conversationId]
  );

  const loadConversation = useCallback(
    async (id: string, studentId: string) => {
      setError(null);
      try {
        const res = await fetch(
          `/api/conversations/${id}/messages?student_id=${encodeURIComponent(studentId)}`
        );
        if (!res.ok) {
          const body = await res.text();
          throw new Error(`Load failed (${res.status}): ${body}`);
        }
        const stored: StoredMessage[] = await res.json();
        setMessages(
          stored.map((m) => ({
            id: m.id,
            role: m.role,
            content: m.content,
          }))
        );
        setConversationId(id);
      } catch (err) {
        setError((err as Error).message);
      }
    },
    []
  );

  const clearChat = useCallback(() => {
    setMessages([]);
    setConversationId(null);
    setError(null);
  }, []);

  const clearError = useCallback(() => setError(null), []);

  return {
    messages,
    streaming,
    error,
    conversationId,
    send,
    loadConversation,
    clearChat,
    clearError,
  };
}