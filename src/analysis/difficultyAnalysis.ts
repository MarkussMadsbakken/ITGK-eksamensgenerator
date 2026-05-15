import { createModel } from "@/completions/idunClient";
import type { AnalysisFunction } from "@/types";
import { HumanMessage } from "@langchain/core/messages";
import { readFileSync } from "node:fs";
import { createAgent } from "langchain";
import z from "zod";
import { withRetry } from "@/util";

const VERIFICATION_ATTEMPTS = 3;
const ANALYSIS_MODEL = "google/gemma-4-31B-it";

export const difficultyExamAnalysis: AnalysisFunction = async ({
    examFile,
}) => {
    const examFileContent = readFileSync(examFile, "utf-8");

    const questionRankingSchema = z.object({
        questionRankings: z
            .array(
                z.object({
                    questionTitle: z
                        .string()
                        .describe(
                            "The exact question title as it appears in the exam, e.g. '1 total_animals'. Must start with the task number."
                        ),
                    rank: z
                        .number()
                        .min(1)
                        .describe(
                            "The difficulty rank of this question relative to the others. 1 = easiest, no two questions should share the same rank."
                        ),
                    rationale: z
                        .string()
                        .optional()
                        .describe(
                            "A 15-30 word explanation of why this question has this relative difficulty rank compared to the other questions in the exam."
                        ),
                })
            )
            .describe(
                "All exam questions ranked by relative difficulty, ordered from easiest to hardest. Every question must be included."
            ),
    });

    const rankingAgent = createAgent({
        model: createModel(ANALYSIS_MODEL),
        systemPrompt:
            "You are an exam analyst. Given a Python programming exam, rank every question by difficulty from 1 (easiest) to N (hardest). " +
            "Each question must receive a unique rank. No ties. " +
            "Base your ranking on: the number of programming concepts required, algorithmic complexity, and the amount of novel code needed, excluding any logic that can be delegated to functions from earlier tasks. " +
            "Return all questions.",
        responseFormat: questionRankingSchema,
    });

    const message = new HumanMessage(
        `Here is the exam text:\n\n${examFileContent}`
    );

    // Run all attempts in parallel
    const attemptResults = await Promise.all(
        Array.from({ length: VERIFICATION_ATTEMPTS }, () =>
            withRetry(() => rankingAgent.invoke({ messages: [message] })).then(
                (r) => r.structuredResponse.questionRankings
            )
        )
    );

    // Borda count keyed by task number (not title string) so that duplicate
    // or differently-formatted entries for the same task collapse into one.
    // Entries without a parseable leading task number are skipped.
    const bordaScores = new Map<number, number>();
    const firstTitle = new Map<number, string>();
    for (const rankings of attemptResults) {
        for (const { questionTitle, rank } of rankings) {
            const qNum = Number.parseInt(/^\d+/.exec(questionTitle)?.[0] ?? "");
            if (!Number.isNaN(qNum) && qNum > 0) {
                bordaScores.set(qNum, (bordaScores.get(qNum) ?? 0) + rank);
                if (!firstTitle.has(qNum)) {
                    firstTitle.set(qNum, questionTitle);
                }
            }
        }
    }

    // Sort by Borda score ascending: lower sum = stronger consensus for easier.
    // The resulting order is also the sequence used for swap counting.
    const sortedByBorda = [...bordaScores.entries()].sort(
        (a, b) => a[1] - b[1]
    );

    const consensusRankings = sortedByBorda.map(([qNum], idx) => ({
        questionTitle: firstTitle.get(qNum) ?? String(qNum),
        rank: idx + 1,
    }));

    // Sequence of task numbers ordered easiest → hardest by consensus rank.
    const sequence = sortedByBorda.map(([qNum]) => qNum);

    const visited = new Set<number>();
    let cycles = 0;
    for (let i = 0; i < sequence.length; i++) {
        if (visited.has(i)) continue;
        cycles++;
        let j = i;
        while (!visited.has(j)) {
            visited.add(j);
            j = sequence.indexOf(j + 1);
        }
    }

    const swapsNeeded = sequence.length - cycles;

    return [
        {
            type: "difficultyRanking",
            questionRankings: consensusRankings,
            followsExpectedProgression: {
                swapsNeeded,
                followsProgression: swapsNeeded === 0,
            },
        },
    ];
};
