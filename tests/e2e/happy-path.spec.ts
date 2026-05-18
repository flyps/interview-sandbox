import { expect, type Page, test } from "@playwright/test";

async function login(page: Page, email: string) {
  await page.goto("/");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("sandbox");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("button", { name: "New chat" })).toBeVisible();
}

test("core recruitment sandbox happy path", async ({ browser }) => {
  const aliceContext = await browser.newContext();
  const alice = await aliceContext.newPage();
  await login(alice, "alice@example.test");

  await alice.getByRole("button", { name: "New chat" }).click();
  await alice.getByLabel("Message").fill("Create an estimate for a support ticket triage assistant");
  await alice.getByTitle("Send").click();
  await expect(alice.getByText("I searched similar seeded estimates")).toBeVisible();
  await expect(alice.getByTestId("tool-call-widget").first()).toBeVisible();

  const projectName = `E2E Shared Project ${Date.now()}`;
  await alice.getByRole("button", { name: "Create project" }).click();
  await alice.getByLabel("Name").fill(projectName);
  await alice.getByLabel("Description").fill("Playwright shared project");
  await alice.getByRole("button", { name: "Create", exact: true }).click();
  await expect(alice.getByText(projectName).first()).toBeVisible();

  await alice.getByTitle("Project settings").first().click();
  await alice.getByLabel("Member email").fill("bob@example.test");
  await alice.getByRole("button", { name: "Add" }).click();
  await expect(alice.getByText("bob@example.test")).toBeVisible();
  await alice.getByRole("button", { name: "Close settings" }).click();

  const bobContext = await browser.newContext();
  const bob = await bobContext.newPage();
  await login(bob, "bob@example.test");
  await expect(bob.getByText(projectName).first()).toBeVisible();
  await bob.getByRole("button", { name: new RegExp(`${projectName} chat`) }).click();
  await bob.getByLabel("Message").fill("Bob can see and update this shared project chat");
  await bob.getByTitle("Send").click();
  await expect(bob.getByText("Bob can see and update this shared project chat")).toBeVisible();

  await alice.bringToFront();
  await alice.getByRole("button", { name: "Refresh" }).click();
  await expect(alice.getByText("Bob can see and update this shared project chat")).toBeVisible({ timeout: 12_000 });

  await bobContext.close();
  await aliceContext.close();
});
