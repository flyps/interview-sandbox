import { describe, expect, it } from "vitest";
import { isMessageThreadNearBottom, mergeMessagesForStreaming } from "./HivemindSandboxApp";
import type { Message } from "@/lib/types";

function message(overrides: Partial<Message> & Pick<Message, "id" | "content" | "created_at">): Message {
  return {
    chat_id: "chat-1",
    role: "user",
    author_user_id: "user-1",
    selected_model: "mock-fast",
    status: "complete",
    error_text: null,
    tool_calls: [],
    ...overrides,
  };
}

describe("mergeMessagesForStreaming", () => {
  it("preserves locally streamed messages when a polling refresh is stale", () => {
    const persisted = message({
      id: "persisted",
      content: "Earlier persisted message",
      created_at: "2026-05-15T10:00:00.000Z",
    });
    const streamedUser = message({
      id: "streamed-user",
      content: "New user message",
      created_at: "2026-05-15T10:01:00.000Z",
    });
    const streamedAssistant = message({
      id: "streamed-assistant",
      role: "assistant",
      author_user_id: null,
      selected_model: null,
      content: "Streaming reply",
      status: "streaming",
      created_at: "2026-05-15T10:01:01.000Z",
    });

    expect(mergeMessagesForStreaming([persisted, streamedUser, streamedAssistant], [persisted], "chat-1")).toEqual([
      persisted,
      streamedUser,
      streamedAssistant,
    ]);
  });

  it("keeps locally streamed messages after persisted history when timestamp formats differ", () => {
    const persisted = message({
      id: "persisted",
      content: "Earlier persisted message",
      created_at: "2026-05-15T10:00:00.000Z",
    });
    const streamedUser = message({
      id: "streamed-user",
      content: "New user message",
      created_at: "2026-05-15 10:01:00.000000+00:00",
    });

    expect(mergeMessagesForStreaming([persisted, streamedUser], [persisted], "chat-1")).toEqual([persisted, streamedUser]);
  });
});

describe("isMessageThreadNearBottom", () => {
  it("treats the thread as sticky when it is at or near the bottom", () => {
    expect(isMessageThreadNearBottom({ scrollHeight: 1200, scrollTop: 600, clientHeight: 600 })).toBe(true);
    expect(isMessageThreadNearBottom({ scrollHeight: 1200, scrollTop: 545, clientHeight: 600 })).toBe(true);
  });

  it("detects when the user has scrolled away from the bottom", () => {
    expect(isMessageThreadNearBottom({ scrollHeight: 1200, scrollTop: 400, clientHeight: 600 })).toBe(false);
  });
});
