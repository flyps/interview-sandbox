import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ToolCallWidget } from "./ToolCallWidget";

const call = {
  id: "tool-1",
  message_id: "message-1",
  name: "history_search",
  arguments: { query: "support ticket triage" },
  result: { matches: [{ title: "Support Ticket Triage Assistant" }] },
  status: "complete" as const,
  error_text: null,
  created_at: new Date().toISOString(),
  completed_at: new Date().toISOString(),
};

describe("ToolCallWidget", () => {
  it("renders structured tool status and expandable raw json", async () => {
    render(<ToolCallWidget call={call} />);
    expect(screen.getByText("history_search")).toBeInTheDocument();
    expect(screen.getByText("complete")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button"));
    expect(screen.getByText(/support ticket triage/)).toBeInTheDocument();
  });
});
