import { test, expect } from "@playwright/test";

test("VastuCAD end-to-end architectural workflow", async ({ page }) => {
  await page.goto("/");

  // Sign in with seeded demo architect
  await expect(page.getByText("Sign in to VastuCAD")).toBeVisible();
  await page.getByRole("button", { name: "Sign In" }).click();

  // Dashboard loads
  await expect(page.getByText("Architectural Projects")).toBeVisible();

  // Switch to Tamil and back to English
  await page.getByRole("button", { name: "தமிழ்" }).click();
  await expect(page.getByText("கட்டிட வடிவமைப்பு திட்டங்கள்")).toBeVisible();
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByText("Architectural Projects")).toBeVisible();
});
