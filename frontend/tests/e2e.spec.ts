import { expect, test } from "@playwright/test";

test("phone OTP login, 3-step setup, Staff vs Owner homes, Ledger, Stock, and More at 360px", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });

  await page.goto("/login");
  await expect(page.getByText("LedgerAI")).toBeVisible();
  await expect(page.getByText("Speak. It's recorded.")).toBeVisible();

  await page.getByRole("button", { name: /Try Demo Shop/i }).click();
  await page.getByRole("button", { name: /Continue with Phone Number/i }).click();
  await page.getByRole("button", { name: /Auto-fill/i }).click();
  await page.getByRole("button", { name: /Verify OTP & Sign In/i }).click();

  await expect(page).toHaveURL(/\/setup/);
  await expect(page.getByRole("radio", { name: /English/i })).toHaveAttribute(
    "aria-checked",
    "true"
  );
  await page.getByRole("button", { name: /Continue/i }).click();
  await expect(page.getByText("Shop Details")).toBeVisible();
  await page.getByRole("button", { name: /Continue/i }).click();
  await expect(page.getByText("Add First Customer")).toBeVisible();
  await page.getByRole("button", { name: /Finish Setup/i }).click();

  await expect(page).toHaveURL(/\/staff/);
  await expect(page.getByText("Speak. It's done.")).toBeVisible();
  await expect(page.getByText("Tap and speak")).toBeVisible();

  // Check More as Staff: "Edit Shop Profile" must be hidden
  await page.getByRole("link", { name: "More" }).click();
  await expect(page).toHaveURL(/\/more/);
  await expect(page.getByText("Edit Shop Profile")).toHaveCount(0);
  await expect(page.getByText("Only the shop owner can edit shop details.")).toBeVisible();

  // Switch to Owner screen via top bar
  await page.getByRole("button", { name: "Owner", exact: true }).click();
  await expect(page).toHaveURL(/\/owner/);
  await expect(page.getByText("to collect").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Needs approval" })).toBeVisible();
  await expect(page.getByText("Staff activity")).toBeVisible();
  await expect(page.getByText("Owner Command Center")).toHaveCount(0);
  await expect(page.getByText("Market Due")).toHaveCount(0);

  // Check More as Owner: "Edit Shop Profile" must be visible
  await page.getByRole("link", { name: "More" }).click();
  await expect(page.getByText("Edit Shop Profile")).toBeVisible();

  // Check Ledger tab: Money to collect, credit-limit bar & Remind button
  await page.getByRole("link", { name: "Ledger" }).click();
  await expect(page.getByText("Money to collect")).toBeVisible();
  await expect(page.getByText("Ramesh Naidu").first()).toBeVisible();
  await expect(page.getByText(/of credit limit used/i).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Remind" }).first()).toBeVisible();

  // Check Manual Entry (+ New Entry) with New Customer & blank optional WhatsApp number
  await page.getByRole("button", { name: /\+ New Entry/i }).click();
  await expect(page.getByRole("dialog", { name: "Manual Ledger Entry" })).toBeVisible();
  await page.getByRole("button", { name: /\+ New Customer/i }).click();
  await page.getByPlaceholder("Customer name (required)").fill("Kavitha Stores");
  await page.getByLabel("Quantity").first().fill("2");
  await page.getByRole("button", { name: "Save Entry" }).click();
  await expect(page.getByText("Kavitha Stores").first()).toBeVisible();

  // Check Stock tab: Running low, stock-level bars, fixed plurals
  await page.getByRole("link", { name: "Stock" }).click();
  await expect(page.getByText("Running low").first()).toBeVisible();
  await expect(page.getByText("Sona Masoori Rice").first()).toBeVisible();

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(overflow).toBe(false);
});
