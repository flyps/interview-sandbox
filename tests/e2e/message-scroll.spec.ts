import { expect, type Page, test } from "@playwright/test";

async function login(page: Page) {
  await page.goto("/");
  await page.getByLabel("Email").fill("alice@example.test");
  await page.getByLabel("Password").fill("sandbox");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("button", { name: "New chat" })).toBeVisible();
}

async function sendMessage(page: Page, content: string) {
  await page.getByLabel("Message").fill(content);
  await page.locator('button[title="Send"]').click();
  await expect(page.locator('button[title="Send"]')).toBeEnabled({ timeout: 15_000 });
}

async function distanceFromBottom(page: Page) {
  return page.getByTestId("message-thread").evaluate((thread) => thread.scrollHeight - thread.scrollTop - thread.clientHeight);
}

async function scrollThreadToTop(page: Page) {
  const thread = page.getByTestId("message-thread");
  const box = await thread.boundingBox();
  if (box) {
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  }
  for (let attempt = 0; attempt < 10; attempt += 1) {
    await thread.evaluate((element) => {
      element.scrollTop = 0;
      element.dispatchEvent(new Event("scroll"));
    });
    await page.mouse.wheel(0, -1200);
    if ((await distanceFromBottom(page)) > 100) return;
    await page.waitForTimeout(100);
  }
}

test("message thread follows streamed responses unless the user scrolls away", async ({ page }) => {
  await login(page);
  await page.getByRole("button", { name: "New chat" }).click();
  const thread = page.getByTestId("message-thread");

  for (let index = 0; index < 4; index += 1) {
    await sendMessage(page, `Create an estimate for scroll setup ${index}`);
  }

  await expect
    .poll(async () => thread.evaluate((element) => element.scrollHeight > element.clientHeight + 100))
    .toBe(true);

  await scrollThreadToTop(page);
  await expect.poll(() => distanceFromBottom(page)).toBeGreaterThan(100);

  const followedMessage = `Create an estimate for auto scroll ${Date.now()}`;
  await page.getByLabel("Message").fill(followedMessage);
  await page.locator('button[title="Send"]').click();
  await expect(page.getByText(followedMessage, { exact: true })).toBeVisible();
  await expect.poll(() => distanceFromBottom(page)).toBeLessThan(80);
  await expect(page.locator('button[title="Send"]')).toBeEnabled({ timeout: 15_000 });
  await expect.poll(() => distanceFromBottom(page)).toBeLessThan(80);

  const pausedMessage = `Create an estimate for paused scroll ${Date.now()}`;
  await page.getByLabel("Message").fill(pausedMessage);
  await page.locator('button[title="Send"]').click();
  await expect(page.getByText(pausedMessage, { exact: true })).toBeVisible();
  await scrollThreadToTop(page);
  await expect.poll(() => distanceFromBottom(page)).toBeGreaterThan(100);
  await expect(page.locator('button[title="Send"]')).toBeEnabled({ timeout: 15_000 });
  await expect.poll(() => distanceFromBottom(page)).toBeGreaterThan(100);
});
