import { expect, test } from "@playwright/test";

test("phone OTP login, 3-step setup, separate Staff vs Owner screens, ledger & stock", async ({
  page,
}) => {
  await page.goto("/login");
  await expect(page.getByText("LedgerAI")).toBeVisible();
  await expect(page.getByText("Speak. It's recorded.")).toBeVisible();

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
  await expect(page.getByText("Counter Billing & Voice")).toBeVisible();
  await expect(page.getByText("Tap and speak")).toBeVisible();

  // Switch to Owner screen
  await page.getByRole("button", { name: "Owner", exact: true }).click();
  await expect(page).toHaveURL(/\/owner/);
  await expect(page.getByText("Credit Approvals Inbox")).toBeVisible();

  // Check Ledger and Stock tabs are populated
  await page.getByRole("link", { name: "Ledger" }).click();
  await expect(page.getByText("Ramesh Naidu")).toBeVisible();
  await page.getByRole("link", { name: "Stock" }).click();
  await expect(page.getByText("Sona Masoori Rice")).toBeVisible();
});
