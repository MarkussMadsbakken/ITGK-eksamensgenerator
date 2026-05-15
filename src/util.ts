export type ExamTask = {
    taskNumber: number;
    taskName: string;
    fullText: string;
    referenceSolution: string;
};

export function splitExam(examMarkdown: string): ExamTask[] {
    // Split on top-level numbered headings like "# 1 les_katalog"
    const taskHeadingRegex = /(?=^# \d+ .+)/m;
    const parts = examMarkdown.split(taskHeadingRegex);

    // First part is the preamble (before any numbered heading)
    const preamble = parts[0].trim();
    const taskParts = parts.slice(1);

    return taskParts.map((part) => {
        const headingMatch = /^# (\d+) (.+)/m.exec(part);
        const taskNumber = headingMatch
            ? Number.parseInt(headingMatch[1], 10)
            : -1;
        const taskName = headingMatch ? headingMatch[2].trim() : "unknown";

        const fasitSplit = part.split(/^### Fasit/m);
        const taskBody = fasitSplit[0].trim();
        const referenceSolution = fasitSplit[1]?.trim() ?? "";

        return {
            taskNumber,
            taskName,
            fullText: `${preamble}\n\n${taskBody}`,
            referenceSolution,
        };
    });
}

const RETRY_DELAY_MS = 5 * 60 * 1000; // 5 minutes
const MAX_RETRIES = 3;

export function sleep(ms: number) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function withRetry<T>(
    fn: () => Promise<T>,
    options?: {
        onError?: (error: unknown, attempt: number) => void;
        maxRetries?: number;
        retryDelayMs?: number;
    }
): Promise<T> {
    let lastError: unknown;

    for (
        let attempt = 1;
        attempt <= (options?.maxRetries ?? MAX_RETRIES);
        attempt++
    ) {
        try {
            return await fn();
        } catch (error) {
            lastError = error;
            options?.onError?.(error, attempt);
            if (attempt < (options?.maxRetries ?? MAX_RETRIES)) {
                await sleep(options?.retryDelayMs ?? RETRY_DELAY_MS);
            }
        }
    }

    throw lastError;
}
