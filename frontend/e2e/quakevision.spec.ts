import { expect, test } from "@playwright/test";

const email = `analyst${Date.now()}@example.com`;
const password = "a-long-test-password";

test("a person checks a building and compares two pictures", async ({
  page,
}) => {
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Test Analyst");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(
    page.getByRole("heading", { name: "Hello, Test" }),
  ).toBeVisible();

  await page.getByRole("link", { name: "Open damage map" }).click();
  await expect(page.getByRole("heading", { name: /slahiye/ })).toBeVisible();
  await page
    .getByRole("button", { name: /alarms$/ })
    .first()
    .click();
  const panel = page.getByRole("heading", { name: /^Building \d+/ });
  await expect(panel).toBeVisible();
  const review = page.getByRole("button", { name: "Damaged", exact: true });
  await review.click();
  await expect(review).toHaveAttribute("aria-pressed", "true");
  await page.reload();
  await page.getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByText("Checked by people").locator("..")).toContainText(
    /[1-9]/,
  );

  await page.getByRole("link", { name: "Compare pictures" }).click();
  await page.getByRole("button", { name: "Use an example" }).click();
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Destroyed");

  await page.getByRole("button", { name: "Whole area" }).click();
  await page.getByRole("button", { name: "Use an example" }).click();
  await page.getByRole("button", { name: "Scan the area" }).click();
  await expect(
    page.getByRole("heading", {
      name: /^[1-9]\d* of \d+ places may have a destroyed building/,
    }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(page.getByAltText("The area after the disaster")).toBeVisible();
});

test("an uploaded recording gets a magnitude", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("link", { name: "My estimates" }).click();
  await page
    .getByLabel("Recording (miniSEED or SAC)")
    .setInputFiles("public/example.mseed");
  await page.getByLabel("Name").fill("Uploaded recording");
  await page.getByLabel("Counts per metre per second").fill("314800731");
  await page.getByRole("button", { name: "Estimate the magnitude" }).click();
  await expect(
    page.getByRole("heading", { name: "Uploaded recording" }),
  ).toBeVisible();
  await expect(
    page.getByRole("img", { name: /^Ground movement at/ }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("No estimates yet")).toBeVisible();
});
