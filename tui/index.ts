import {
    createElement,
    defineTuiPlugin,
    useEffect,
    useState,
} from "@nova/tui-sdk";
import type { TuiPluginContext } from "@nova/tui-sdk";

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

function statusWord(status: string): string {
    if (status === "succeeded") return "Done";
    if (status === "queued" || status === "running") return "Running";
    return "Failed";
}

function SubagentBoardPanel({
    ctx,
    sessionId,
}: {
    ctx: TuiPluginContext;
    sessionId: string | null;
}) {
    const [items, setItems] = useState<BoardItem[]>([]);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;
        async function load(): Promise<void> {
            try {
                // The host appends the current session_id automatically.
                const response = await ctx.fetchPluginRoute("/subagent-board");
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status || "error"}`);
                }
                const payload = (await response.json()) as BoardPayload;
                if (!cancelled) {
                    setItems(parseItems(payload));
                    setError("");
                }
            } catch (err) {
                if (!cancelled) {
                    setError(err instanceof Error ? err.message : String(err));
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

    if (error) {
        return createElement(
            "text",
            { flexShrink: 0 },
            `Failed to load: ${error}`,
        );
    }
    if (items.length === 0) return null;

    return createElement(
        "box",
        { flexDirection: "column", flexShrink: 0, width: "100%" },
        items.map((item, index) => {
            const title =
                textValue(item.title) || textValue(item.id) || "Untitled";
            const subtitle = textValue(item.subtitle);
            const status = textValue(item.status) || "queued";
            const rowText = subtitle ? `${subtitle}: ${title}` : title;
            return createElement(
                "box",
                {
                    key: textValue(item.id) || String(index),
                    flexDirection: "row",
                    gap: 1,
                },
                createElement("text", { flexGrow: 1, wrapMode: "none" }, rowText),
                createElement(
                    "text",
                    { flexShrink: 0 },
                    statusWord(status),
                ),
            );
        }),
    );
}

export default defineTuiPlugin({
    setup(ctx: TuiPluginContext) {
        return ctx.slots.register(
            "sidebar-panel",
            ({ sessionId }) =>
                createElement(SubagentBoardPanel, { ctx, sessionId }),
            { id: "subagent-board", order: 50 },
        );
    },
});
