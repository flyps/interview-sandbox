"use client";

import "streamdown/styles.css";
import { Streamdown } from "streamdown";
import {
  Bot,
  LogOut,
  MessageSquarePlus,
  Plus,
  RefreshCcw,
  Send,
  Settings,
  Square,
  Users,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { api, streamMessage } from "@/lib/api";
import type { Chat, Message, Project, StreamEvent, User } from "@/lib/types";
import { cn, relativeTime } from "@/lib/utils";
import { ToolCallWidget } from "./ToolCallWidget";

const MODELS = ["mock-fast", "claude-4-6-sonnet"];
const BOTTOM_STICKINESS_THRESHOLD = 64;

export type MessageThreadScrollMetrics = {
  scrollHeight: number;
  scrollTop: number;
  clientHeight: number;
};

export function isMessageThreadNearBottom(metrics: MessageThreadScrollMetrics): boolean {
  return metrics.scrollHeight - metrics.scrollTop - metrics.clientHeight <= BOTTOM_STICKINESS_THRESHOLD;
}

function upsertMessage(messages: Message[], incoming: Message): Message[] {
  const index = messages.findIndex((message) => message.id === incoming.id);
  if (index === -1) return [...messages, incoming];
  const next = [...messages];
  next[index] = incoming;
  return next;
}

export function mergeMessagesForStreaming(current: Message[], incoming: Message[], chatId: string): Message[] {
  const incomingIds = new Set(incoming.map((message) => message.id));
  const locallyStreamedMessages = current.filter((message) => message.chat_id === chatId && !incomingIds.has(message.id));
  return [...incoming, ...locallyStreamedMessages];
}

function LoginScreen({ onLogin }: { onLogin: (user: User) => void }) {
  const [email, setEmail] = useState("alice@example.test");
  const [password, setPassword] = useState("sandbox");
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const result = await api.login(email, password);
      onLogin(result.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    }
  }

  return (
    <main className="grid min-h-screen place-items-center bg-[#eceff3] px-4 text-zinc-950">
      <form onSubmit={submit} className="w-full max-w-sm border border-zinc-300 bg-white p-6 shadow-[8px_8px_0_#cbd5e1]">
        <div className="mb-6 flex items-center gap-3">
          <div className="grid size-9 place-items-center bg-blue-700 text-white">
            <Bot size={19} />
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-tight">Hivemind Sandbox</h1>
            <p className="font-mono text-[11px] uppercase text-zinc-500">Local recruitment auth only</p>
          </div>
        </div>
        <label className="mb-3 block">
          <span className="mb-1 block font-mono text-[11px] uppercase text-zinc-500">Email</span>
          <input
            className="h-10 w-full border border-zinc-300 px-3 outline-none focus:border-blue-700"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            type="email"
          />
        </label>
        <label className="mb-4 block">
          <span className="mb-1 block font-mono text-[11px] uppercase text-zinc-500">Password</span>
          <input
            className="h-10 w-full border border-zinc-300 px-3 outline-none focus:border-blue-700"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            type="password"
          />
        </label>
        {error ? <p className="mb-3 border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
        <button className="h-10 w-full bg-blue-700 px-4 font-mono text-[12px] font-semibold uppercase text-white hover:bg-blue-800">
          Log in
        </button>
      </form>
    </main>
  );
}

function MessageView({ message }: { message: Message }) {
  const isUser = message.role === "user";
  return (
    <article className={cn("border-b border-zinc-200 px-6 py-4", isUser ? "bg-white" : "bg-[#f8fafc]")}>
      <div className="mx-auto max-w-4xl">
        <div className="mb-2 flex items-center gap-2 font-mono text-[11px] uppercase text-zinc-500">
          <span>{isUser ? "User" : "Assistant"}</span>
          {message.selected_model ? <span>· {message.selected_model}</span> : null}
          <span>· {message.status}</span>
        </div>
        {message.tool_calls.map((call) => (
          <ToolCallWidget call={call} key={call.id} />
        ))}
        {message.error_text ? (
          <div className="border border-red-300 bg-red-50 p-3 text-sm text-red-700">{message.error_text}</div>
        ) : null}
        <div className={cn("message-markdown prose prose-zinc max-w-none text-sm leading-6", isUser && "font-medium")}>
          <Streamdown>{message.content || (message.status === "streaming" ? "..." : "")}</Streamdown>
        </div>
      </div>
    </article>
  );
}

function ProjectSettings({
  project,
  onClose,
  onUpdated,
}: {
  project: Project;
  onClose: () => void;
  onUpdated: (project: Project) => void;
}) {
  const [email, setEmail] = useState("bob@example.test");
  const [error, setError] = useState<string | null>(null);

  async function addMember(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      onUpdated(await api.addMember(project.id, email));
      setEmail("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add member");
    }
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-zinc-950/30 p-4">
      <div className="w-full max-w-lg border border-zinc-300 bg-white shadow-[8px_8px_0_#94a3b8]">
        <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-3">
          <h2 className="font-mono text-[12px] font-semibold uppercase">Project settings</h2>
          <button aria-label="Close settings" onClick={onClose} className="grid size-8 place-items-center border border-zinc-300" type="button">
            <Square size={12} />
          </button>
        </div>
        <div className="p-4">
          <h3 className="text-lg font-semibold">{project.name}</h3>
          <p className="mb-4 text-sm text-zinc-600">{project.description}</p>
          <div className="mb-4 border border-zinc-200">
            {project.members.map((member) => (
              <div className="flex items-center justify-between border-b border-zinc-100 px-3 py-2 text-sm last:border-b-0" key={member.id}>
                <span>{member.email}</span>
                <span className="font-mono text-[11px] uppercase text-zinc-500">
                  {member.id === project.owner_user_id ? "owner" : "member"}
                </span>
              </div>
            ))}
          </div>
          <form onSubmit={addMember} className="flex gap-2">
            <input
              aria-label="Member email"
              className="h-10 min-w-0 flex-1 border border-zinc-300 px-3 text-sm outline-none focus:border-blue-700"
              placeholder="bob@example.test"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <button className="h-10 bg-blue-700 px-4 font-mono text-[12px] font-semibold uppercase text-white" type="submit">
              Add
            </button>
          </form>
          {error ? <p className="mt-3 text-sm text-red-700">{error}</p> : null}
        </div>
      </div>
    </div>
  );
}

export function HivemindSandboxApp() {
  const [user, setUser] = useState<User | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [chats, setChats] = useState<Chat[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [selectedChatId, setSelectedChatId] = useState<string | null>(null);
  const [selectedModel, setSelectedModel] = useState("mock-fast");
  const [composer, setComposer] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamingChatId, setStreamingChatId] = useState<string | null>(null);
  const [creatingProject, setCreatingProject] = useState(false);
  const [projectForm, setProjectForm] = useState({ name: "New Estimate Chat", description: "Shared sandbox project." });
  const [settingsProject, setSettingsProject] = useState<Project | null>(null);
  const [error, setError] = useState<string | null>(null);
  const streamingChatIdRef = useRef<string | null>(null);
  const messageThreadRef = useRef<HTMLDivElement | null>(null);
  const shouldStickToBottomRef = useRef(true);
  const forceScrollOnNextMessageRef = useRef(false);

  const selectedChat = chats.find((chat) => chat.id === selectedChatId) ?? null;
  const selectedProject = selectedChat?.project_id ? projects.find((project) => project.id === selectedChat.project_id) ?? null : null;

  const groupedProjectChats = useMemo(() => {
    return projects.map((project) => ({
      project,
      chats: chats.filter((chat) => chat.project_id === project.id),
    }));
  }, [projects, chats]);

  const loadShell = useCallback(async () => {
    const [projectList, chatList] = await Promise.all([api.projects(), api.chats()]);
    setProjects(projectList);
    setChats(chatList);
    setSelectedChatId((current) => current ?? chatList[0]?.id ?? null);
  }, []);

  const loadMessages = useCallback(async (chatId: string, options: { preserveStreamingMessages?: boolean } = {}) => {
    const loadedMessages = await api.messages(chatId);
    const preserveStreamingMessages = options.preserveStreamingMessages || streamingChatIdRef.current === chatId;
    if (!preserveStreamingMessages) {
      setMessages(loadedMessages);
      return;
    }
    setMessages((current) => mergeMessagesForStreaming(current, loadedMessages, chatId));
  }, []);

  const scrollMessageThreadToBottom = useCallback(() => {
    const thread = messageThreadRef.current;
    if (!thread) return;
    thread.scrollTop = thread.scrollHeight;
    window.requestAnimationFrame(() => {
      const latestThread = messageThreadRef.current;
      if (latestThread) latestThread.scrollTop = latestThread.scrollHeight;
    });
  }, []);

  const handleMessageThreadScroll = useCallback(() => {
    const thread = messageThreadRef.current;
    if (!thread) return;
    const nearBottom = isMessageThreadNearBottom(thread);
    shouldStickToBottomRef.current = nearBottom;
    if (!nearBottom) forceScrollOnNextMessageRef.current = false;
  }, []);

  useEffect(() => {
    api
      .me()
      .then((result) => setUser(result.user))
      .catch(() => setUser(null));
  }, []);

  useEffect(() => {
    if (!user) return undefined;
    let cancelled = false;
    Promise.resolve()
      .then(loadShell)
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load workspace");
      });
    return () => {
      cancelled = true;
    };
  }, [loadShell, user]);

  useEffect(() => {
    if (!selectedChatId) return undefined;
    const preserveStreamingMessages = selectedChatId === streamingChatId;
    Promise.resolve()
      .then(() => loadMessages(selectedChatId, { preserveStreamingMessages }))
      .catch(() => undefined);
    const interval = window.setInterval(() => {
      loadMessages(selectedChatId, { preserveStreamingMessages }).catch(() => undefined);
      loadShell().catch(() => undefined);
    }, 1500);
    return () => window.clearInterval(interval);
  }, [loadMessages, loadShell, selectedChatId, streamingChatId]);

  useEffect(() => {
    if (!selectedChatId) return;
    shouldStickToBottomRef.current = true;
    forceScrollOnNextMessageRef.current = true;
    scrollMessageThreadToBottom();
  }, [scrollMessageThreadToBottom, selectedChatId]);

  useLayoutEffect(() => {
    if (!forceScrollOnNextMessageRef.current && !shouldStickToBottomRef.current) return;
    forceScrollOnNextMessageRef.current = false;
    scrollMessageThreadToBottom();
  }, [messages, scrollMessageThreadToBottom]);

  async function createPersonalChat() {
    const chat = await api.createChat({ scope: "personal", title: "New estimate chat" });
    await loadShell();
    setSelectedChatId(chat.id);
  }

  async function createProject(event: FormEvent) {
    event.preventDefault();
    const project = await api.createProject(projectForm.name, projectForm.description);
    const chat = await api.createChat({ scope: "project", project_id: project.id, title: `${project.name} chat` });
    setCreatingProject(false);
    await loadShell();
    setSelectedChatId(chat.id);
  }

  function applyStreamEvent(event: StreamEvent) {
    if (event.event === "message" || event.event === "assistant_start" || event.event === "done") {
      setMessages((current) => upsertMessage(current, event.data.message));
    }
    if (event.event === "chunk") {
      setMessages((current) =>
        current.map((message) =>
          message.id === event.data.message_id ? { ...message, content: event.data.content, status: "streaming" } : message,
        ),
      );
    }
    if (event.event === "tool_call") {
      setMessages((current) =>
        current.map((message) =>
          message.id === event.data.tool_call.message_id
            ? { ...message, tool_calls: [...message.tool_calls.filter((call) => call.id !== event.data.tool_call.id), event.data.tool_call] }
            : message,
        ),
      );
    }
    if (event.event === "error") {
      if (event.data.message) setMessages((current) => upsertMessage(current, event.data.message!));
      if (event.data.error) setError(event.data.error);
    }
  }

  async function sendMessage(event: FormEvent) {
    event.preventDefault();
    const content = composer.trim();
    if (!content || streaming) return;
    setError(null);
    setComposer("");
    setStreaming(true);
    shouldStickToBottomRef.current = true;
    forceScrollOnNextMessageRef.current = true;
    scrollMessageThreadToBottom();
    try {
      let chatId = selectedChatId;
      if (!chatId) {
        const chat = await api.createChat({ scope: "personal", title: "New estimate chat" });
        chatId = chat.id;
        setSelectedChatId(chat.id);
        await loadShell();
      }
      streamingChatIdRef.current = chatId;
      setStreamingChatId(chatId);
      await streamMessage(chatId, content, selectedModel, applyStreamEvent);
      await Promise.all([loadShell(), loadMessages(chatId, { preserveStreamingMessages: true })]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Message failed");
    } finally {
      setStreaming(false);
      streamingChatIdRef.current = null;
      setStreamingChatId(null);
    }
  }

  async function logout() {
    await api.logout();
    setUser(null);
    setMessages([]);
    setChats([]);
    setProjects([]);
  }

  if (!user) {
    return <LoginScreen onLogin={setUser} />;
  }

  return (
    <div className="flex h-screen bg-[#eceff3] text-zinc-950">
      <aside className="flex w-[286px] shrink-0 flex-col border-r border-zinc-300 bg-[#f8fafc]">
        <div className="border-b border-zinc-300 px-4 py-3">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <div className="text-lg font-semibold tracking-tight">Hivemind</div>
              <div className="font-mono text-[10px] uppercase text-zinc-500">Recruitment sandbox</div>
            </div>
            <button className="grid size-8 place-items-center border border-zinc-300 bg-white" onClick={logout} title="Log out" type="button">
              <LogOut size={15} />
            </button>
          </div>
          <button
            className="mb-2 flex h-9 w-full items-center justify-center gap-2 bg-blue-700 px-3 font-mono text-[12px] font-semibold uppercase text-white"
            onClick={createPersonalChat}
            type="button"
          >
            <MessageSquarePlus size={15} /> New chat
          </button>
          <button
            className="flex h-9 w-full items-center justify-center gap-2 border border-zinc-300 bg-white px-3 font-mono text-[12px] font-semibold uppercase"
            onClick={() => setCreatingProject(true)}
            type="button"
          >
            <Plus size={15} /> Create project
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-auto px-3 py-3">
          <section className="mb-5">
            <h2 className="mb-2 font-mono text-[11px] font-semibold uppercase text-zinc-500">Personal</h2>
            {chats
              .filter((chat) => chat.scope === "personal")
              .map((chat) => (
                <button
                  className={cn(
                    "mb-1 flex w-full items-center justify-between border px-3 py-2 text-left text-sm",
                    selectedChatId === chat.id ? "border-blue-700 bg-blue-50" : "border-transparent hover:border-zinc-300 hover:bg-white",
                  )}
                  key={chat.id}
                  onClick={() => setSelectedChatId(chat.id)}
                  type="button"
                >
                  <span className="truncate">{chat.title}</span>
                  <span className="ml-2 font-mono text-[10px] uppercase text-zinc-500">{relativeTime(chat.updated_at)}</span>
                </button>
              ))}
          </section>
          <section>
            <h2 className="mb-2 font-mono text-[11px] font-semibold uppercase text-zinc-500">Projects</h2>
            {groupedProjectChats.map(({ project, chats: projectChats }) => (
              <div className="mb-4" key={project.id}>
                <div className="mb-1 flex items-center justify-between">
                  <div className="flex min-w-0 items-center gap-2 text-sm font-semibold">
                    <Users size={14} className="shrink-0 text-blue-700" />
                    <span className="truncate">{project.name}</span>
                  </div>
                  <div className="flex gap-1">
                    <button
                      className="grid size-7 place-items-center border border-zinc-300 bg-white"
                      onClick={async () => {
                        const chat = await api.createChat({ scope: "project", project_id: project.id, title: `${project.name} chat` });
                        await loadShell();
                        setSelectedChatId(chat.id);
                      }}
                      title="New project chat"
                      type="button"
                    >
                      <Plus size={13} />
                    </button>
                    <button
                      className="grid size-7 place-items-center border border-zinc-300 bg-white"
                      onClick={() => setSettingsProject(project)}
                      title="Project settings"
                      type="button"
                    >
                      <Settings size={13} />
                    </button>
                  </div>
                </div>
                {projectChats.map((chat) => (
                  <button
                    className={cn(
                      "mb-1 flex w-full items-center justify-between border px-3 py-2 text-left text-sm",
                      selectedChatId === chat.id ? "border-blue-700 bg-blue-50" : "border-transparent hover:border-zinc-300 hover:bg-white",
                    )}
                    key={chat.id}
                    onClick={() => setSelectedChatId(chat.id)}
                    type="button"
                  >
                    <span className="truncate">{chat.title}</span>
                    <span className="ml-2 font-mono text-[10px] uppercase text-zinc-500">{relativeTime(chat.updated_at)}</span>
                  </button>
                ))}
              </div>
            ))}
          </section>
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-zinc-300 bg-white px-5">
          <div className="min-w-0">
            <h1 className="truncate text-base font-semibold">{selectedChat?.title ?? "Select a chat"}</h1>
            <p className="font-mono text-[11px] uppercase text-zinc-500">
              {selectedProject ? `${selectedProject.name} · ${selectedProject.members.length} members` : "Personal workspace"}
            </p>
          </div>
          <button
            className="flex h-8 items-center gap-2 border border-zinc-300 bg-white px-3 font-mono text-[11px] uppercase"
            onClick={() =>
              selectedChatId && loadMessages(selectedChatId, { preserveStreamingMessages: selectedChatId === streamingChatId })
            }
            type="button"
          >
            <RefreshCcw size={13} /> Refresh
          </button>
        </header>

        <div
          className="min-h-0 flex-1 overflow-auto"
          data-testid="message-thread"
          onScroll={handleMessageThreadScroll}
          ref={messageThreadRef}
        >
          {messages.length ? (
            messages.map((message) => <MessageView key={message.id} message={message} />)
          ) : (
            <div className="grid h-full place-items-center px-6 text-center">
              <div>
                <Bot className="mx-auto mb-4 text-blue-700" size={36} />
                <h2 className="text-2xl font-semibold tracking-tight">New Estimate Chat</h2>
                <p className="mt-2 max-w-md text-sm leading-6 text-zinc-600">
                  Ask for a rough project estimate. The deterministic mock model can search seeded examples and create draft estimates with tool calls.
                </p>
              </div>
            </div>
          )}
        </div>

        <form onSubmit={sendMessage} className="border-t border-zinc-300 bg-white p-4">
          {error ? <div className="mb-3 border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div> : null}
          <div className="mx-auto flex max-w-4xl gap-2">
            <select
              aria-label="Model"
              className="h-11 border border-zinc-300 bg-white px-3 font-mono text-[12px] uppercase outline-none focus:border-blue-700"
              value={selectedModel}
              onChange={(event) => setSelectedModel(event.target.value)}
            >
              {MODELS.map((model) => (
                <option key={model} value={model}>
                  {model}
                </option>
              ))}
            </select>
            <input
              aria-label="Message"
              className="h-11 min-w-0 flex-1 border border-zinc-300 px-3 outline-none focus:border-blue-700"
              placeholder="Ask for a project estimate..."
              value={composer}
              onChange={(event) => setComposer(event.target.value)}
            />
            <button
              className="grid h-11 w-12 place-items-center bg-blue-700 text-white disabled:bg-zinc-400"
              disabled={streaming}
              title={streaming ? "Streaming" : "Send"}
              type="submit"
            >
              <Send size={17} />
            </button>
          </div>
        </form>
      </main>

      {creatingProject ? (
        <div className="fixed inset-0 z-50 grid place-items-center bg-zinc-950/30 p-4">
          <form onSubmit={createProject} className="w-full max-w-md border border-zinc-300 bg-white p-4 shadow-[8px_8px_0_#94a3b8]">
            <h2 className="mb-4 font-mono text-[12px] font-semibold uppercase">Create project</h2>
            <label className="mb-3 block">
              <span className="mb-1 block font-mono text-[11px] uppercase text-zinc-500">Name</span>
              <input
                className="h-10 w-full border border-zinc-300 px-3 outline-none focus:border-blue-700"
                value={projectForm.name}
                onChange={(event) => setProjectForm((current) => ({ ...current, name: event.target.value }))}
              />
            </label>
            <label className="mb-4 block">
              <span className="mb-1 block font-mono text-[11px] uppercase text-zinc-500">Description</span>
              <input
                className="h-10 w-full border border-zinc-300 px-3 outline-none focus:border-blue-700"
                value={projectForm.description}
                onChange={(event) => setProjectForm((current) => ({ ...current, description: event.target.value }))}
              />
            </label>
            <div className="flex justify-end gap-2">
              <button className="h-9 border border-zinc-300 px-3 font-mono text-[12px] uppercase" onClick={() => setCreatingProject(false)} type="button">
                Cancel
              </button>
              <button className="h-9 bg-blue-700 px-3 font-mono text-[12px] font-semibold uppercase text-white" type="submit">
                Create
              </button>
            </div>
          </form>
        </div>
      ) : null}

      {settingsProject ? (
        <ProjectSettings
          project={settingsProject}
          onClose={() => setSettingsProject(null)}
          onUpdated={(project) => {
            setSettingsProject(project);
            setProjects((current) => current.map((item) => (item.id === project.id ? project : item)));
          }}
        />
      ) : null}
    </div>
  );
}
