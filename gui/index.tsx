import {
    createElement,
    defineGuiPlugin,
    useEffect,
    useState,
} from "@nova/gui-sdk";

type BoardItem = {
    id?: unknown;
    title?: unknown;
    subtitle?: unknown;
    status?: unknown;
};

type BoardPayload = { items?: unknown };

function textValue(value: unknown): string {
    return typeof value === "string" ? value.trim() : "";
}

function parseItems(payload: BoardPayload | null): BoardItem[] {
    if (!payload || typeof payload !== "object" || !Array.isArray(payload.items)) {
        return [];
    }
    return payload.items.filter(
        (item): item is BoardItem =>
            item !== null && typeof item === "object" && !Array.isArray(item),
    );
}

function statusClass(status: string): string {
    if (status === "queued" || status === "running") return "text-sky-500";
    if (status === "succeeded") return "text-emerald-500";
    return "text-danger";
}

function SubagentBoardPanel({
    ctx,
    sessionId,
}: {
    ctx: {
        fetchPluginRoute(route: string): Promise<Response>;
        subscribeFrames(handler: (frame: unknown) => void): { dispose(): void };
    };
    sessionId: string | null;
}) {
    const [state, setState] = useState("loading");
    const [items, setItems] = useState<BoardItem[]>([]);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;
        async function load(): Promise<void> {
            setError("");
            try {
                const query = sessionId
                    ? `?session_id=${encodeURIComponent(sessionId)}`
                    : "";
                const response = await ctx.fetchPluginRoute(
                    `/subagent-board${query}`,
                );
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const payload = (await response.json()) as BoardPayload;
                if (!cancelled) {
                    setItems(parseItems(payload));
                    setState("ready");
                }
            } catch (err) {
                if (!cancelled) {
                    setError(err instanceof Error ? err.message : String(err));
                    setState("error");
                }
            }
        }
        void load();
        // shortcut: poll as a backstop because task completion has no
        // plugin hook; upgrade when the host publishes task-change frames.
        const timer = setInterval(() => void load(), 5000);
        const subscription = ctx.subscribeFrames((frame) => {
            const record = frame as { kind?: unknown } | null;
            if (record && record.kind === "subagent-board-changed") {
                void load();
            }
        });
        return () => {
            cancelled = true;
            clearInterval(timer);
            subscription.dispose();
        };
    }, [ctx, sessionId]);

    if (state === "loading") {
        return createElement(
            "p",
            { className: "text-sm text-muted-foreground" },
            "Loading…",
        );
    }
    if (state === "error") {
        return createElement(
            "p",
            { className: "text-sm text-danger" },
            `Failed to load: ${error}`,
        );
    }
    if (items.length === 0) return null;

    return createElement(
        "ul",
        { className: "space-y-2" },
        items.map((item, index) => {
            const title = textValue(item.title) || textValue(item.id) || "Untitled";
            const subtitle = textValue(item.subtitle);
            const status = textValue(item.status) || "queued";
            const rowId = textValue(item.id) || String(index);
            return createElement(
                "li",
                {
                    key: rowId,
                    "data-task-id": textValue(item.id) || undefined,
                    className: "flex flex-col gap-1 text-sm",
                },
                createElement(
                    "span",
                    { className: "flex min-w-0 items-start gap-2" },
                    createElement("span", {
                        "aria-hidden": "true",
                        className: `mt-0.5 size-2 shrink-0 rounded-full bg-current ${statusClass(status)}`,
                    }),
                    createElement(
                        "span",
                        { className: "min-w-0 break-words font-medium leading-snug" },
                        title,
                    ),
                ),
                createElement(
                    "span",
                    { className: "flex items-center gap-2 pl-4" },
                    createElement(
                        "span",
                        {
                            "data-status": status,
                            className:
                                "shrink-0 rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground",
                        },
                        status,
                    ),
                    subtitle
                        ? createElement(
                              "span",
                              { className: "truncate text-xs text-muted-foreground" },
                              subtitle,
                          )
                        : null,
                ),
            );
        }),
    );
}

export default defineGuiPlugin({
    setup(ctx) {
        return ctx.panels.register({
            id: "subagent-board",
            slot: "gui-right-panel",
            order: 50,
            kind: "code",
            render: ({ sessionId }: { sessionId: string | null }) =>
                createElement(SubagentBoardPanel, { ctx, sessionId }),
        });
    },
});
