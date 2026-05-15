import { createModel } from "@/completions/idunClient";
import type {
    AnalysisDataPoint,
    AnalysisFunction,
    PotentialFunctionProgressionDataPoint,
} from "@/types";
import { splitExam, withRetry } from "@/util";
import { HumanMessage } from "@langchain/core/messages";
import { createAgent } from "langchain";
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import z from "zod";

const ANALYSIS_MODEL = "google/gemma-4-31B-it";
const VERIFICATION_ATTEMPTS = 3;

export const functionProgressionAnalysis: AnalysisFunction = async ({
    examFile,
    referenceSolutions,
}) => {
    const dataPoints: AnalysisDataPoint[] = [];

    const progressionCalls =
        testReferenceSolutionFunctionProgression(referenceSolutions);

    dataPoints.push({
        type: "functionProgression",
        hasProgression: progressionCalls.hasProgression,
        progression: progressionCalls.progressionCalls.map((call) => ({
            taskNumber: call.taskNumber,
            callsToEarlierFunctions: call.callsToEarlierFunctions,
        })),
    });

    const examTasks = splitExam(readFileSync(examFile, "utf-8"));
    const potentialProgressionDataPoints =
        await testPotentialFunctionProgression(examTasks);

    dataPoints.push(...potentialProgressionDataPoints);

    return dataPoints;
};

async function testPotentialFunctionProgression(
    examTasks: {
        taskNumber: number;
        fullText: string;
        referenceSolution: string;
    }[]
): Promise<PotentialFunctionProgressionDataPoint[]> {
    const potentialFunctionProgressionSchema = z.object({
        hasPotentialProgression: z
            .boolean()
            .describe(
                "True if the current solution could have potentially reused functions from ANY earlier solution, false otherwise."
            ),
        potentialProgression: z
            .array(
                z.object({
                    callsToEarlierFunctions: z
                        .array(z.string())
                        .describe(
                            "Function names from this earlier task that could have been called to replace duplicated logic in the current solution. Empty array if none."
                        ),
                })
            )
            .describe(
                "One entry per previous task in the exact order they were provided. " +
                    "The first entry corresponds to the first previous task, the second entry to the second previous task, and so on. " +
                    "Always return exactly as many entries as there are previous tasks."
            ),
    });

    const progressionAgent = createAgent({
        model: createModel(ANALYSIS_MODEL),
        systemPrompt:
            "You are an expert in Python programming and academic exam analysis. " +
            "You will be given a current task and its reference solution, along with all previous tasks and their reference solutions from the same exam. " +
            "Your job is to find MISSED opportunities: cases where the current solution manually re-implements logic that a function from a previous task already solves, " +
            "but does NOT call that function. " +
            "IMPORTANT: Only report functions that are NOT already called in the current solution. " +
            "If the current solution already calls a previous function, that is not a missed opportunity. Ignore it. " +
            "A missed opportunity exists when: the current solution contains a loop, condition, or calculation that duplicates the logic of a previous function, " +
            "AND the previous function can be called with existing arguments to produce exactly the output needed — without changing its implementation or signature. " +
            "If the previous function is hardcoded to a specific field, key, or value that differs from what the current solution needs, it is NOT reusable. " +
            "Ignore trivial one-liners, print wrappers, or functions whose logic does not meaningfully overlap with anything in the current solution. " +
            "If a previous solution contains an implementation error, assume it is correct for the purpose of this analysis. " +
            "Respond with: " +
            "hasPotentialProgression: true if at least one previous function could have been called as-is to replace duplicated logic in the current solution, false otherwise. " +
            "potentialProgression: an array with exactly one entry per previous task, in the same order they were provided. " +
            "For each entry, list the names of functions from that earlier task that are not called by the current solution, but could be called as-is to replace logic the current solution re-implements manually. " +
            "Use an empty array for earlier tasks with no such functions.",
        responseFormat: potentialFunctionProgressionSchema,
    });

    // All per-task checks are independent — run in parallel.
    return Promise.all(
        examTasks.slice(1).map(async (currentTask, idx) => {
            const currentTaskNumber = idx + 2; // 1-indexed; slice starts at task 2
            const previousTasks = examTasks.slice(0, idx + 1);

            const message = new HumanMessage(
                `Current task number: ${currentTaskNumber}\n` +
                    `Current task description:\n${currentTask.fullText}\n\n` +
                    `Current reference solution:\n${currentTask.referenceSolution}\n\n` +
                    `Previous tasks and their reference solutions:\n${previousTasks
                        .map(
                            (t) =>
                                `Task ${t.taskNumber}:\n` +
                                `Description:\n${t.fullText}\n` +
                                `Reference solution:\n${t.referenceSolution}\n`
                        )
                        .join("\n")}`
            );

            // Run all attempts in parallel and collect structured responses.
            const attemptResults = await Promise.all(
                Array.from({ length: VERIFICATION_ATTEMPTS }, () =>
                    withRetry(() =>
                        progressionAgent.invoke({ messages: [message] })
                    ).then((r) => r.structuredResponse)
                )
            );

            // Majority vote on hasPotentialProgression.
            const timesProgression = attemptResults.filter(
                (r) => r.hasPotentialProgression
            ).length;
            const timesFailed = VERIFICATION_ATTEMPTS - timesProgression;
            const hasPotentialProgression = timesProgression > timesFailed;

            // A function name at a given earlier-task index is included only if
            // it appears in at least half the attempts (conservative).
            const threshold = Math.ceil(VERIFICATION_ATTEMPTS / 2);
            const potentialProgression: {
                taskNumber: number;
                callsToEarlierFunctions: string[];
            }[] = [];

            for (let taskIdx = 0; taskIdx < previousTasks.length; taskIdx++) {
                const counts = new Map<string, number>();
                for (const result of attemptResults) {
                    for (const fn of result.potentialProgression[taskIdx]
                        ?.callsToEarlierFunctions ?? []) {
                        counts.set(fn, (counts.get(fn) ?? 0) + 1);
                    }
                }
                const confirmedFunctions = [...counts.entries()]
                    .filter(([, count]) => count >= threshold)
                    .map(([fn]) => fn);

                if (confirmedFunctions.length > 0) {
                    potentialProgression.push({
                        taskNumber: taskIdx + 1,
                        callsToEarlierFunctions: confirmedFunctions,
                    });
                }
            }

            return {
                type: "potentialFunctionProgression" as const,
                analysisModel: ANALYSIS_MODEL,
                currentTaskNumber,
                hasPotentialProgression,
                timesVerified: VERIFICATION_ATTEMPTS,
                timesFailed,
                potentialProgression,
            };
        })
    );
}

type ProgressionCall = {
    taskNumber: number;
    callsToEarlierFunctions: {
        functionName: string;
        definedInTaskNumber: number;
        callCount: number;
    }[];
};

type FunctionProgressionResult = {
    progressionCalls: ProgressionCall[];
    hasProgression: boolean;
};

function testReferenceSolutionFunctionProgression(
    referenceSolutions: string[]
): FunctionProgressionResult {
    const currentDir = process.cwd();
    const scriptPath = `${currentDir}/src/analysis/ast_function_progression_check.py`;
    const result = spawnSync("python3", [scriptPath], {
        input: JSON.stringify({ tasks: referenceSolutions }),
        encoding: "utf-8",
    });

    if (result.error || result.status !== 0) {
        throw new Error(`AST check failed: ${result.stderr}`);
    }

    return JSON.parse(result.stdout) as FunctionProgressionResult;
}
