export type User = {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
};

export type Project = {
  id: string;
  name: string;
  description: string;
  owner_user_id: string;
  created_at: string;
  members: User[];
};

export type Chat = {
  id: string;
  title: string;
  scope: "personal" | "project";
  owner_user_id: string | null;
  project_id: string | null;
  created_at: string;
  updated_at: string;
};

export type ToolCall = {
  id: string;
  message_id: string;
  name: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown> | null;
  status: "pending" | "running" | "complete" | "failed";
  error_text: string | null;
  created_at: string;
  completed_at: string | null;
};

export type Message = {
  id: string;
  chat_id: string;
  role: "user" | "assistant" | "system" | "tool";
  author_user_id: string | null;
  selected_model: string | null;
  content: string;
  status: "pending" | "streaming" | "complete" | "failed";
  error_text: string | null;
  created_at: string;
  tool_calls: ToolCall[];
};

export type StreamEvent =
  | { event: "message"; data: { message: Message } }
  | { event: "assistant_start"; data: { message: Message } }
  | { event: "tool_call"; data: { tool_call: ToolCall } }
  | { event: "chunk"; data: { message_id: string; content: string } }
  | { event: "done"; data: { message: Message } }
  | { event: "error"; data: { message?: Message; error?: string } };
