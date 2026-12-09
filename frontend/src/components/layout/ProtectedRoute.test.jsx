// Frontend: test for the route guard.
//
// Plan, Seasonal and Statistics are per-user pages from Step 3 on and their
// APIs answer 401 to a stranger. The guard is what turns that into a login
// redirect instead of a screen full of errors.
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import ProtectedRoute from "./ProtectedRoute";

const mockAuth = vi.fn();
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => mockAuth(),
}));

function renderAt(path, auth) {
  mockAuth.mockReturnValue(auth);
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<ProtectedRoute requireAuth />}>
          <Route path="/plan" element={<div>the plan page</div>} />
        </Route>
        <Route path="/login" element={<div>the login page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

// Prints the URL it was reached at, so a redirect's query string is visible.
function LoginProbe() {
  const location = useLocation();
  return <div data-testid="login-url">{location.pathname + location.search}</div>;
}

describe("ProtectedRoute requireAuth", () => {
  it("sends a logged-out visitor to login", () => {
    renderAt("/plan", { username: null, has: () => false, loading: false });
    expect(screen.getByText("the login page")).toBeInTheDocument();
  });

  it("sends a logged-out visitor to a plain /login, with no next", () => {
    // A login always lands on the dashboard, so the page the visitor wanted
    // is not carried along.
    mockAuth.mockReturnValue({ username: null, has: () => false, loading: false });
    render(
      <MemoryRouter initialEntries={["/plan?tab=anime"]}>
        <Routes>
          <Route element={<ProtectedRoute requireAuth />}>
            <Route path="/plan" element={<div>the plan page</div>} />
          </Route>
          <Route path="/login" element={<LoginProbe />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByTestId("login-url").textContent).toBe("/login");
  });

  it("lets a logged-in non-admin through", () => {
    renderAt("/plan", { username: "kana", has: () => false, loading: false });
    expect(screen.getByText("the plan page")).toBeInTheDocument();
  });

  function renderPipelines(has, { username = "kana", path = "/system" } = {}) {
    mockAuth.mockReturnValue({ username, has, loading: false });
    return render(
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route element={<ProtectedRoute permission="manage.pipelines" />}>
            <Route path="/system" element={<div>the pipelines page</div>} />
            <Route path="/data-history" element={<div>the data history page</div>} />
          </Route>
          <Route path="/" element={<div>the home page</div>} />
          <Route path="/login" element={<div>the login page</div>} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("gates on the permission prop when requireAuth is absent, both directions", () => {
    // Denied: a signed-in viewer who does not hold manage.pipelines is sent
    // home, even though they hold some other, unrelated permission.
    const { unmount } = renderPipelines((p) => p === "manage.catalog");
    expect(screen.getByText("the home page")).toBeInTheDocument();
    expect(screen.queryByText("the pipelines page")).not.toBeInTheDocument();
    unmount();

    // Allowed: a viewer who holds manage.pipelines reaches the route.
    renderPipelines((p) => p === "manage.pipelines");
    expect(screen.getByText("the pipelines page")).toBeInTheDocument();
  });

  it("sends a signed-out visitor to login from /system and /data-history", () => {
    for (const path of ["/system", "/data-history"]) {
      const { unmount } = renderPipelines(() => false, { username: null, path });
      expect(screen.getByText("the login page")).toBeInTheDocument();
      unmount();
    }
  });

  it("sends a signed-in viewer without the permission home from /data-history", () => {
    // The viewer holds another permission, so the refusal comes from the
    // missing one and not from a `has` that refuses everything.
    const { unmount } = renderPipelines((p) => p === "self.list", {
      path: "/data-history",
    });
    expect(screen.getByText("the home page")).toBeInTheDocument();
    unmount();
    renderPipelines((p) => p === "manage.pipelines", { path: "/data-history" });
    expect(screen.getByText("the data history page")).toBeInTheDocument();
  });
});

describe("ProtectedRoute anyPermission", () => {
  function renderLabels(has) {
    mockAuth.mockReturnValue({ username: "kana", has, loading: false });
    return render(
      <MemoryRouter initialEntries={["/content-labels"]}>
        <Routes>
          <Route
            element={
              <ProtectedRoute anyPermission={["admin.authz", "manage.catalog"]} />
            }
          >
            <Route path="/content-labels" element={<div>the label reference</div>} />
          </Route>
          <Route path="/" element={<div>the home page</div>} />
          <Route path="/login" element={<div>the login page</div>} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("lets through a viewer holding the first permission only", () => {
    renderLabels((p) => p === "admin.authz");
    expect(screen.getByText("the label reference")).toBeInTheDocument();
  });

  it("lets through a viewer holding the second permission only", () => {
    renderLabels((p) => p === "manage.catalog");
    expect(screen.getByText("the label reference")).toBeInTheDocument();
  });

  it("sends a signed-in viewer holding neither home", () => {
    // The viewer holds an unrelated permission, so the refusal comes from the
    // list and not from a `has` that refuses everything.
    renderLabels((p) => p === "manage.pipelines");
    expect(screen.getByText("the home page")).toBeInTheDocument();
    expect(screen.queryByText("the label reference")).not.toBeInTheDocument();
  });
});

describe("ProtectedRoute gatedType", () => {
  function renderGated(auth) {
    mockAuth.mockReturnValue({ has: () => false, loading: false, ...auth });
    return render(
      <MemoryRouter initialEntries={["/library/h-comic"]}>
        <Routes>
          <Route element={<ProtectedRoute gatedType="h-comic" />}>
            <Route path="/library/h-comic" element={<div>the h-comic library</div>} />
          </Route>
          <Route path="/" element={<div>the home page</div>} />
          <Route path="/login" element={<div>the login page</div>} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("lets through a session the server named the type for", () => {
    renderGated({ username: "cg1618", visibleGatedTypes: ["h-comic"] });
    expect(screen.getByText("the h-comic library")).toBeInTheDocument();
  });

  it("sends a signed-in narrow session home, as for an unknown path", () => {
    renderGated({ username: "cg1618", visibleGatedTypes: [] });
    expect(screen.getByText("the home page")).toBeInTheDocument();
    expect(screen.queryByText("the h-comic library")).not.toBeInTheDocument();
  });

  it("sends a signed-out visitor to login", () => {
    renderGated({ username: null, visibleGatedTypes: [] });
    expect(screen.getByText("the login page")).toBeInTheDocument();
  });

  it("sends a signed-out visitor to a plain /login, with no next", () => {
    mockAuth.mockReturnValue({
      has: () => false,
      loading: false,
      username: null,
      visibleGatedTypes: [],
    });
    render(
      <MemoryRouter initialEntries={["/library/h-comic"]}>
        <Routes>
          <Route element={<ProtectedRoute gatedType="h-comic" />}>
            <Route path="/library/h-comic" element={<div>the h-comic library</div>} />
          </Route>
          <Route path="/login" element={<LoginProbe />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByTestId("login-url").textContent).toBe("/login");
  });
});

describe("ProtectedRoute gatedType h-game", () => {
  function renderHGame(auth) {
    mockAuth.mockReturnValue({ has: () => false, loading: false, ...auth });
    return render(
      <MemoryRouter initialEntries={["/h-game/7/some-title"]}>
        <Routes>
          <Route element={<ProtectedRoute gatedType="h-game" />}>
            <Route path="/h-game/:publicId/:slug?" element={<div>the h-game page</div>} />
          </Route>
          <Route path="/" element={<div>the home page</div>} />
          <Route path="/login" element={<div>the login page</div>} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("lets through a session the server named h-game for", () => {
    renderHGame({ username: "cg1618", visibleGatedTypes: ["h-comic", "h-game"] });
    expect(screen.getByText("the h-game page")).toBeInTheDocument();
  });

  it("sends home a session that sees h-comic but not h-game", () => {
    // The mirror case of the one above, with the gated list non-empty: the
    // guard refuses because h-game is missing, not because the list is.
    renderHGame({ username: "cg1618", visibleGatedTypes: ["h-comic"] });
    expect(screen.getByText("the home page")).toBeInTheDocument();
    expect(screen.queryByText("the h-game page")).not.toBeInTheDocument();
  });

  it("sends a signed-out visitor to login", () => {
    renderHGame({ username: null, visibleGatedTypes: [] });
    expect(screen.getByText("the login page")).toBeInTheDocument();
  });
});

describe("ProtectedRoute gatedType hentai", () => {
  function renderHentai(auth) {
    mockAuth.mockReturnValue({ has: () => false, loading: false, ...auth });
    return render(
      <MemoryRouter initialEntries={["/hentai/7/some-title"]}>
        <Routes>
          <Route element={<ProtectedRoute gatedType="hentai" />}>
            <Route path="/hentai/:publicId/:slug?" element={<div>the hentai page</div>} />
          </Route>
          <Route path="/" element={<div>the home page</div>} />
          <Route path="/login" element={<div>the login page</div>} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("lets through a session the server named hentai for", () => {
    renderHentai({ username: "cg1618", visibleGatedTypes: ["h-comic", "hentai"] });
    expect(screen.getByText("the hentai page")).toBeInTheDocument();
  });

  it("sends home a session that sees the other gated types but not hentai", () => {
    // The mirror of the case above, with the gated list non-empty: the guard
    // refuses because hentai is missing, not because the list is.
    renderHentai({ username: "cg1618", visibleGatedTypes: ["h-comic", "h-game"] });
    expect(screen.getByText("the home page")).toBeInTheDocument();
    expect(screen.queryByText("the hentai page")).not.toBeInTheDocument();
  });

  it("sends a signed-out visitor to login", () => {
    renderHentai({ username: null, visibleGatedTypes: [] });
    expect(screen.getByText("the login page")).toBeInTheDocument();
  });
});
