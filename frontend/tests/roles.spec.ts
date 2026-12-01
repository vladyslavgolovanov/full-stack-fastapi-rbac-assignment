import { randomUUID } from "node:crypto"
import { type APIRequestContext, expect, test } from "@playwright/test"
import { logInUser, logOutUser } from "./utils/user"

const api = process.env.API_URL ?? "http://127.0.0.1:18080"
const password = "Synthetic-browser-password!"

async function adminHeaders(request: APIRequestContext) {
  const login = await request.post(`${api}/api/v1/login/access-token`, {
    form: {
      username: process.env.FIRST_SUPERUSER ?? "admin@example.com",
      password: process.env.FIRST_SUPERUSER_PASSWORD ?? "Local-demo-2026!",
    },
  })
  expect(login.ok()).toBeTruthy()
  return { Authorization: `Bearer ${(await login.json()).access_token}` }
}

async function createAccount(
  request: APIRequestContext,
  role: "admin" | "manager" | "member",
) {
  const headers = await adminHeaders(request)
  const email = `${randomUUID()}@example.com`
  const response = await request.post(`${api}/api/v1/users/`, {
    headers,
    data: { email, password, role, is_active: true },
  })
  expect(response.ok()).toBeTruthy()
  return { ...(await response.json()), headers, email }
}

for (const role of ["admin", "manager", "member"] as const) {
  test(`${role}: direct navigation and matching controls`, async ({
    page,
    request,
  }, testInfo) => {
    const user = await createAccount(request, role)
    await logInUser(page, user.email, password)
    await page.goto("/admin")
    if (role === "member") {
      await expect(page).toHaveURL(/\/$/)
      await expect(
        page.getByRole("heading", { name: "Users", exact: true }),
      ).not.toBeVisible()
    } else {
      await expect(
        page.getByRole("heading", { name: "Users", exact: true }),
      ).toBeVisible()
      await expect(page.getByRole("button", { name: "Add User" })).toHaveCount(
        role === "admin" ? 1 : 0,
      )
      if (role === "manager")
        await expect(
          page.getByRole("button", { name: "User actions" }),
        ).toHaveCount(0)
      await page.screenshot({
        path: testInfo.outputPath(`${role}.png`),
        fullPage: true,
      })
    }
    await page.goto("/metrics")
    if (role === "member") await expect(page).toHaveURL(/\/$/)
    else await expect(page.getByText("Metrics are coming soon")).toBeVisible()
    await page.goto("/settings")
    await expect(page.getByRole("tab", { name: "My profile" })).toBeVisible()
  })
}

test("same browser session loses management access after demotion and logout clears cached users", async ({
  page,
  request,
}) => {
  const user = await createAccount(request, "admin")
  await logInUser(page, user.email, password)
  await page.goto("/admin")
  await expect(page.getByRole("button", { name: "Add User" })).toBeVisible()
  const demote = await request.patch(`${api}/api/v1/users/${user.id}`, {
    headers: user.headers,
    data: { role: "manager" },
  })
  expect(demote.ok()).toBeTruthy()
  await expect(page.getByRole("button", { name: "Add User" })).toHaveCount(0, {
    timeout: 10000,
  })
  await expect(
    page.getByRole("heading", { name: "Users", exact: true }),
  ).toBeVisible()
  const revoke = await request.patch(`${api}/api/v1/users/${user.id}`, {
    headers: user.headers,
    data: { role: "member" },
  })
  expect(revoke.ok()).toBeTruthy()
  await expect(
    page.getByRole("heading", { name: "Users", exact: true }),
  ).toHaveCount(0, { timeout: 10000 })
  await logOutUser(page)
  await logInUser(page, user.email, password)
  await page.goto("/admin")
  await expect(page).toHaveURL(/\/$/)
})

test("deactivation affects the already logged-in browser", async ({
  page,
  request,
}) => {
  const user = await createAccount(request, "manager")
  await logInUser(page, user.email, password)
  const response = await request.patch(`${api}/api/v1/users/${user.id}`, {
    headers: user.headers,
    data: { is_active: false },
  })
  expect(response.ok()).toBeTruthy()
  await expect(page).toHaveURL(/\/login$/, { timeout: 10000 })
})

test("demotion removes cached items belonging to other users", async ({
  page,
  request,
}) => {
  const user = await createAccount(request, "admin")
  const title = `Other owner ${randomUUID()}`
  const item = await request.post(`${api}/api/v1/items/`, {
    headers: user.headers,
    data: { title },
  })
  expect(item.ok()).toBeTruthy()
  await logInUser(page, user.email, password)
  await page.goto("/items")
  await expect(page.getByText(title, { exact: true })).toBeVisible()
  const response = await request.patch(`${api}/api/v1/users/${user.id}`, {
    headers: user.headers,
    data: { role: "member" },
  })
  expect(response.ok()).toBeTruthy()
  await expect(page.getByText(title, { exact: true })).toHaveCount(0, {
    timeout: 10000,
  })
})

test("a stale profile edit does not restore revoked access", async ({
  page,
  request,
}) => {
  const actor = await createAccount(request, "admin")
  const target = await createAccount(request, "manager")
  await logInUser(page, actor.email, password)
  await page.goto("/admin")
  await page
    .getByRole("row")
    .filter({ hasText: target.email })
    .getByRole("button", { name: "User actions" })
    .click()
  await page.getByRole("menuitem", { name: "Edit User" }).click()
  const revoke = await request.patch(`${api}/api/v1/users/${target.id}`, {
    headers: actor.headers,
    data: { role: "member", is_active: false },
  })
  expect(revoke.ok()).toBeTruthy()
  await page.getByPlaceholder("Full name").fill("Edited name only")
  await page.getByRole("button", { name: "Save", exact: true }).click()
  await expect(page.getByText("User updated successfully")).toBeVisible()
  const result = await request.get(`${api}/api/v1/users/${target.id}`, {
    headers: actor.headers,
  })
  expect(await result.json()).toMatchObject({
    role: "member",
    is_active: false,
    full_name: "Edited name only",
  })
})

test("deleted account loses its open users page", async ({ page, request }) => {
  const user = await createAccount(request, "manager")
  await logInUser(page, user.email, password)
  await page.goto("/admin")
  await expect(
    page.getByRole("heading", { name: "Users", exact: true }),
  ).toBeVisible()
  const response = await request.delete(`${api}/api/v1/users/${user.id}`, {
    headers: user.headers,
  })
  expect(response.ok()).toBeTruthy()
  await expect(page).toHaveURL(/\/login$/, { timeout: 10000 })
})
