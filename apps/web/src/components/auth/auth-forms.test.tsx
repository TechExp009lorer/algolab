import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { LoginForm, RegisterForm } from "@/components/auth/auth-forms";
import { me } from "@/test/fixtures";
import { navigation } from "@/test/navigation";
import { mockApi, renderWithClient } from "@/test/utils";

describe("RegisterForm", () => {
  beforeEach(() => navigation.replace.mockReset());

  it("validates input on the client before calling the API", async () => {
    const { calls } = mockApi([]);
    renderWithClient(<RegisterForm />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Display name"), "Ada");
    await user.type(screen.getByLabelText("Email"), "not-an-email");
    await user.type(screen.getByLabelText("Password"), "onlyletters");
    await user.type(screen.getByLabelText("Confirm password"), "different1");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Enter a valid email address")).toBeInTheDocument();
    expect(screen.getByText("Include at least one number")).toBeInTheDocument();
    expect(screen.getByText("Passwords do not match")).toBeInTheDocument();
    expect(calls).toHaveLength(0);
  });

  it("registers and redirects to the dashboard", async () => {
    const { calls } = mockApi([{ method: "POST", match: /\/auth\/register$/, status: 201, body: me }]);
    renderWithClient(<RegisterForm />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Display name"), "Ada Lovelace");
    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "Password123");
    await user.type(screen.getByLabelText("Confirm password"), "Password123");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith("/dashboard"));
    expect(calls[0].body).toEqual({ display_name: "Ada Lovelace", email: "ada@example.com", password: "Password123" });
  });

  it("shows the server error for a duplicate email", async () => {
    mockApi([
      {
        method: "POST",
        match: /\/auth\/register$/,
        status: 409,
        body: { error: { code: "conflict", message: "An account with this email address already exists" } },
      },
    ]);
    renderWithClient(<RegisterForm />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Display name"), "Ada");
    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "Password123");
    await user.type(screen.getByLabelText("Confirm password"), "Password123");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("An account with this email address already exists")).toBeInTheDocument();
  });
});

describe("LoginForm", () => {
  beforeEach(() => {
    navigation.replace.mockReset();
    navigation.search = new URLSearchParams();
  });

  it("shows invalid-credential errors from the API", async () => {
    mockApi([{ method: "POST", match: /\/auth\/login$/, status: 401, body: { error: { code: "unauthorized", message: "Invalid email or password" } } }]);
    renderWithClient(<LoginForm />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Invalid email or password")).toBeInTheDocument();
    expect(navigation.replace).not.toHaveBeenCalled();
  });

  it("returns to a safe same-site `next` path after login and ignores external targets", async () => {
    mockApi([{ method: "POST", match: /\/auth\/login$/, body: me }]);
    navigation.search = new URLSearchParams({ next: "/backtests/new" });
    const { unmount } = renderWithClient(<LoginForm />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "Password123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith("/backtests/new"));
    unmount();

    navigation.replace.mockReset();
    navigation.search = new URLSearchParams({ next: "//evil.example.com" });
    renderWithClient(<LoginForm />);
    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "Password123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith("/dashboard"));
  });
});
