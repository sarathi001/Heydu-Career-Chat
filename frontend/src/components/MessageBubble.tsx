import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { Message } from '../types';
import { MetaInfo } from './MetaInfo';

interface Props {
  message: Message;
  streaming: boolean;
  isLast: boolean;
}

export function MessageBubble({ message, streaming, isLast }: Props) {
  const isUser = message.role === 'user';
  const showTyping = !isUser && streaming && isLast && !message.content;

  return (
    <div className={`message-row ${isUser ? 'user' : 'assistant'}`}>
      <div className="bubble">
        {!isUser && message.meta && <MetaInfo meta={message.meta} />}
        {showTyping ? (
          <span className="typing" aria-label="Assistant is typing">
            <span className="dot" />
            <span className="dot" />
            <span className="dot" />
          </span>
        ) : isUser ? (
          <p className="message-text">{message.content}</p>
        ) : (
          <div className="markdown">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
        )}
      </div>
    </div>
  );
}