import { afterEach, describe, expect, it, vi } from "vitest"
import { actions, active, api, disk, editor, summary, unassigned } from "./api"

describe("studio workflow", () => {
  it("keeps chapter order and chapter identity when opening the editor", () => {
    expect(editor("book + 1", "review", 14)).toBe("/?book=book+%2B+1&view=review&chapter=14")
    expect(editor("abc", "master", 2, [2, 7])).toContain("chapter=2&selected=2%2C7")
    expect(editor("abc", "generate", undefined, [])).toContain("selected=")
    expect(editor("abc", "voices")).toBe("/?book=abc&view=voices")
  })

  it("tracks missing takes, review flags and speaker checks separately", () => {
    const chapters = [
      { n: 1, name: "One", total: 6, done: 4, bad: 2, inferred: 0, estimated: 12000 },
      { n: 2, name: "Two", total: 3, done: 3, bad: 0, inferred: 3, estimated: 0 },
    ]
    expect(summary(chapters)).toEqual({ done: 7, total: 9, bad: 2, inferred: 3, estimated: 12000 })
    expect(summary([]).total).toBe(0)
    expect(unassigned(chapters)).toEqual([])
    expect(unassigned([
      { ...chapters[0], unassigned: ["iris", "rowan"] },
      { ...chapters[1], unassigned: ["iris"] },
    ])).toEqual(["iris", "rowan"])
    expect(disk(2 ** 30)).toBe("1.0 GiB")
    expect(disk(1)).toBe("1 MiB")
  })

  it("offers controls compatible with cooperative cancellation", () => {
    expect(actions("running")).toEqual(["pause", "cancel"])
    expect(actions("queued")).toEqual(["pause", "cancel"])
    expect(actions("paused")).toEqual(["resume", "cancel"])
    expect(actions("interrupted")).toEqual(["resume"])
    expect(actions("pausing")).toEqual(["cancel"])
    expect(active("stopping")).toBe(true)
    expect(actions("stopping")).toEqual([])
    expect(active("review")).toBe(false)
    expect(actions("review")).toEqual(["resume"])
    expect(actions("complete")).toEqual([])
  })
})

describe("local API", () => {
  afterEach(() => vi.unstubAllGlobals())
  function intercept(response: Response) {
    const handler = vi.fn(async (_url: string, _init: RequestInit) => response)
    vi.stubGlobal("fetch", handler)
    return handler
  }

  it("adds the local write header and sends only the selected chapters", async () => {
    const fetch = intercept(Response.json({ id: 5 }))
    const opts = { kind: "render" as const, batch: 0, chapters: [1, 12] }
    const result = await api.enqueue("example", opts)
    expect(result.id).toBe(5)
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe("/api/books/example/jobs")
    expect(init.method).toBe("POST")
    expect(new Headers(init.headers).get("x-studio")).toBe("local")
    expect(JSON.parse(String(init.body))).toEqual(opts)
  })

  it("preserves Auto and uses reversible project actions", async () => {
    const fetch = intercept(Response.json({ batch: 0 }))
    await api.savePreferences({ batch: 0 })
    expect(JSON.parse(String(fetch.mock.calls[0][1].body))).toEqual({ batch: 0 })
    fetch.mockResolvedValueOnce(Response.json(true))
    await api.trash("book A")
    fetch.mockResolvedValueOnce(Response.json(true))
    await api.restore("book A")
    expect(fetch.mock.calls.map(([url]) => url)).toEqual([
      "/api/preferences", "/api/books/book%20A/trash", "/api/books/book%20A/restore",
    ])
  })

  it("leaves multipart file boundaries to the webview", async () => {
    const fetch = intercept(Response.json({ id: "new" }))
    const data = new FormData()
    data.set("file", new File(["{}"], "plan.json"))
    await api.import(data)
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe("/api/import")
    expect(init.body).toBe(data)
    expect(new Headers(init.headers).has("Content-Type")).toBe(false)
  })

  it("requires an explicit request before fetching model weights", async () => {
    const fetch = intercept(Response.json({ state: "idle" }))
    await api.setup()
    expect(fetch).toHaveBeenCalledWith("/api/desktop/setup", undefined)
    expect(fetch).toHaveBeenCalledTimes(1)
    fetch.mockResolvedValueOnce(Response.json({ state: "running" }))
    await api.install(false)
    expect(JSON.parse(String(fetch.mock.calls[1][1].body))).toEqual({ models: false })
  })

  it("handles development servers without the installer while surfacing setup errors", async () => {
    intercept(Response.json({ detail: "Unavailable" }, { status: 404 }))
    await expect(api.setup()).resolves.toBeNull()
    intercept(Response.json({ detail: "Setup failed" }, { status: 500 }))
    await expect(api.setup()).rejects.toThrow("Setup failed")
  })

  it("passes validation failures back to the user", async () => {
    intercept(Response.json({ detail: [{ msg: "Unknown chapter" }] }, { status: 422 }))
    await expect(api.control(5, "resume")).rejects.toThrow("Unknown chapter")
  })
})
