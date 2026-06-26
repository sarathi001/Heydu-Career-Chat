export type Role = 'user' | 'assistant';

export interface MetaFrame {
  conversation_id: string;
  conversation_title: string;
  intent: string;
  entities: Record<string, string[]>;
  defaults: {
    location: string;
    location_was_default: boolean;
    location_from_history: boolean;
    timeframe: string;
    timeframe_was_default: boolean;
    timeframe_from_history: boolean;
  };
}

export interface Message {
  id: string;
  role: Role;
  content: string;
  meta?: MetaFrame;
}

export interface StudentOption {
  id: string;
  label: string;
}

export interface Conversation {
  id: string;
  student_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface StoredMessage {
  id: string;
  role: Role;
  content: string;
  created_at: string;
}