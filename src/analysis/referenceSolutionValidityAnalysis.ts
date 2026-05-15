import { createModel } from "@/completions/idunClient";
import type {
    AnalysisFunction,
    ReferenceSolutionValidityDataPoint,
} from "@/types";
import { splitExam } from "@/util";
import chalk from "chalk";
import { createAgent, HumanMessage } from "langchain";
import { readFileSync } from "node:fs";
import logUpdate from "log-update";
import z from "zod";

const VERIFICATION_ATTEMPTS = 3;
const VERIFICATION_MODEL = "google/gemma-4-31B-it"; // better coding capabilites than openai oss, but still faster than kimi-k2.6
//const VERIFICATION_MODEL = "Qwen/Qwen3.5-122B-A10B-FP8"; // better coding capabilites than openai oss, but still faster than kimi-k2.6

const verifySchema = z.discriminatedUnion("isValid", [
    z.object({
        isValid: z.literal(true),
    }),
    z.object({
        isValid: z.literal(false),
        issues: z.array(z.string()).min(1),
    }),
]);

export const referenceSolutionValidityAnalysis: AnalysisFunction = async ({
    examFile,
}) => {
    const examFileContent = readFileSync(examFile, "utf-8");

    const examTasks = splitExam(examFileContent);
    const totalTasks = examTasks.length;
    const totalAttempts = totalTasks * VERIFICATION_ATTEMPTS;
    const taskStates = examTasks.map(() => ({
        status: "queued" as "queued" | "running" | "valid" | "invalid",
        attemptCount: 0,
    }));
    const finishedTasks: number[] = [];
    let validCount = 0;
    let invalidCount = 0;
    let completedAttempts = 0;

    const renderProgress = () => {
        const finishedCount = finishedTasks.length;
        const attemptProgressPercent = Math.round(
            (completedAttempts / totalAttempts) * 100
        );

        // Progress bar based on attempts
        const barLength = 30;
        const filledLength = Math.round(
            (completedAttempts / totalAttempts) * barLength
        );
        const progressBar = `[${"█".repeat(filledLength)}${"░".repeat(barLength - filledLength)}]`;

        const lines = [
            chalk.bold.cyan("Reference solution validity analysis"),
            `${progressBar} ${completedAttempts}/${totalAttempts} attempts (${attemptProgressPercent}%) | ${finishedCount}/${totalTasks} tasks`,
            ...taskStates.map((state, index) => {
                const task = examTasks[index];
                const taskLabel = `Task ${task.taskNumber}`;

                if (state.status === "queued") {
                    return chalk.gray(`  ${taskLabel}: queued`);
                }

                if (state.status === "running") {
                    return chalk.cyan(
                        `  ${taskLabel}: ${state.attemptCount}/${VERIFICATION_ATTEMPTS} attempts`
                    );
                }

                if (state.status === "valid") {
                    return chalk.green(`  ${taskLabel}: valid`);
                }

                return chalk.yellow(`  ${taskLabel}: invalid`);
            }),
        ];

        logUpdate(lines.join("\n"));
    };

    renderProgress();

    const dataPoints = examTasks.map(async (task, taskIndex) => {
        let timesVerified = 0;
        let timesFailed = 0;
        let isValid = false;
        let issues: string[] = [];

        taskStates[taskIndex].status = "running";
        renderProgress();

        // Run all verification attempts in parallel, tracking completion individually
        const attemptResults = await Promise.all(
            Array.from({ length: VERIFICATION_ATTEMPTS }, () =>
                analyseValidity(task.referenceSolution, task.fullText).then(
                    (result) => {
                        completedAttempts++;
                        taskStates[taskIndex].attemptCount++;
                        renderProgress();
                        return result;
                    }
                )
            )
        );

        timesVerified = attemptResults.length;
        timesFailed = attemptResults.filter((r) => !r.isValid).length;

        // Valid only if all attempts agree
        if (timesFailed === 0) {
            isValid = true;
            taskStates[taskIndex].status = "valid";
            validCount++;
        } else {
            // Collect all issues from failed attempts
            attemptResults.forEach((result) => {
                issues.push(...(result.issues ?? []));
            });
            taskStates[taskIndex].status = "invalid";
            invalidCount++;
        }

        finishedTasks.push(task.taskNumber);
        finishedTasks.sort((a, b) => a - b);
        renderProgress();

        return {
            type: "referenceSolutionValidity",
            taskNumber: task.taskNumber,
            isValid,
            timesVerified,
            timesFailed,
            issues: issues.length > 0 ? issues : undefined,
            analysisModel: VERIFICATION_MODEL,
        } as ReferenceSolutionValidityDataPoint;
    });

    const results = await Promise.all(dataPoints);
    logUpdate.done();
    console.log(chalk.green("Reference solution validity analysis complete."));

    return results;
};

type ValidityAnalysisResult = {
    isValid: boolean;
    issues?: string[];
};

async function analyseValidity(
    referenceSolution: string,
    taskDescription: string
): Promise<ValidityAnalysisResult> {
    const solutionAnalysisAgent = createAgent({
        model: createModel(VERIFICATION_MODEL),
        systemPrompt:
            "You are a python expert, and you are assigned to verify the correctness of reference solutions to programming tasks. " +
            "Given a programming task and a reference solution, determine if the reference solution is correct and satisfies the requirements of the task. " +
            "There is however one critical aspect to consider: if the task description requires using a specific previous defined function to be used, you may skip this requirement. ALWAYS follow this rule. \n" +
            "There may however be cases where the provided code calls previously defined functions. Assume these functions are correctly implemented and focus on the logic of the provided solution. \n" +
            "If the solution is not correct, identify specific issues with it. Be Extremely critical in your assessment." +
            "Return you answer as a JSON object with the following format: \n" +
            "If the solution is correct: { isValid: true }\n" +
            "If the solution is not correct: { isValid: false, issues: [array of specific issues with the solution] }\n" +
            "Be as specific as possible in identifying issues. If there are multiple issues, list them all. No more than 30 words are needed per issue.",
        responseFormat: verifySchema,
    });

    const response = await solutionAnalysisAgent.invoke({
        messages: [
            new HumanMessage(
                `Here is the programming task:\n\n${taskDescription}\n\nHere is the reference solution:\n\n${referenceSolution}`
            ),
        ],
    });

    return response.structuredResponse as ValidityAnalysisResult;
}

