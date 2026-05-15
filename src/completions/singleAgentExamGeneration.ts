import { createAgent, tool } from "langchain";
import { z } from "zod";
import { searchKnowledge } from "@/services/courseKnowledgeService";
import {
    examQuestionSchema,
    type ExamGenerator,
    type GenerationInfo,
} from "@/types";
import fs from "node:fs";
import throttle from "lodash.throttle";
import { execFileSync, execSync } from "node:child_process";
import { createModel } from "./idunClient";
import { withRetry } from "@/util";

const STREAM_TIMEOUT_MS = 3 * 60 * 1000; // 3 minutes of no events before timeout

function extractRetrievalFromMessages(
    messages: any[]
): { query: string; numResults: number }[] {
    const results: { query: string; numResults: number }[] = [];

    for (const message of messages) {
        const type = message._getType?.();

        if (type === "ai") {
            const toolCalls: any[] = message.tool_calls ?? [];
            for (const call of toolCalls) {
                if (call.name === "search_exam_sources") {
                    const query: string = call.args?.query ?? "";
                    const toolMessage = messages.find(
                        (m) =>
                            m._getType?.() === "tool" &&
                            m.tool_call_id === call.id
                    );
                    const content: string = toolMessage?.content ?? "";
                    const numResults = content
                        ? content.split("\n\n").filter(Boolean).length
                        : 0;

                    results.push({ query, numResults });
                }
            }
        }
    }

    return results;
}

export const runExamGenerationChain: ExamGenerator = async ({
    courseCode,
    onGenerationEvent,
    model,
}) => {
    let generationInfo: GenerationInfo = {
        examsGenerated: 0,
        knowledgeRetrieval: [],
        tokens: {
            prompt: 0,
            completion: 0,
        },
        critiques: [],
        examGenerationTimeMs: 0,
    };

    // ---- RAG Retriever Tool ----

    const retrieverTool = tool(
        async ({
            query,
            courseCode,
        }: {
            query: string;
            courseCode: string;
        }) => {
            onGenerationEvent?.({
                type: "toolUseStart",
                toolName: "search_exam_sources",
                query,
            });
            const docs = await searchKnowledge({
                courseCode,
                query,
                topK: 3,
            });

            onGenerationEvent?.({
                type: "toolUseEnd",
                toolName: "search_exam_sources",
                numResults: docs.length,
                query,
            });
            return docs.map((d) => d.payload?.text).join("\n\n");
        },
        {
            name: "search_exam_sources",
            description:
                "Search past exams and curriculum documents for relevant content.",
            schema: z.object({
                query: z
                    .string()
                    .describe(
                        "The search query to find relevant exam and curriculum material"
                    ),
                courseCode: z
                    .string()
                    .describe("The course code to search within, e.g. TDT4111"),
            }),
        }
    );

    // ---- Generation Agent ----
    const genSkill = fs.readFileSync(
        "src/completions/singleAgentGenerationSkill.md",
        "utf-8"
    );

    const generationSchema = z.object({
        introduction: z
            .string()
            .describe(
                "A brief introduction to the exam scenario in Norwegian. Sets the context for all tasks — describe the system the student will be building, and what the overall goal is. 3–5 sentences."
            ),
        datastructure: z
            .string()
            .describe(
                "A brief description of the datastrucure that will be reused throughout the exam, as well as presenting the datastructure"
            ),
        questions: z
            .array(examQuestionSchema)
            .describe(
                "The list of generated exam questions, ordered sequentially from question 1 to the last question. The first element in the array must be question 1, the second must be question 2, and so on."
            ),
    });

    const generationAgent = createAgent({
        model: createModel(model),
        tools: [retrieverTool],
        responseFormat: generationSchema,
        systemPrompt:
            genSkill +
            "\n\n Do not ask for further instructions. Generate the exam now.",
    });

    // ---- Run ----

    onGenerationEvent?.({ type: "textGenerationStart" });

    generationInfo.examsGenerated++;

    const generationInput = {
        messages: [
            {
                role: "user",
                content: `Course code: ${courseCode}`,
            },
        ],
    };

    const startTime = Date.now();

    const generationResult = await withRetry(
        async () => {
            let tokenBuffer = "";
            const flushBuffer = throttle(() => {
                if (tokenBuffer) {
                    onGenerationEvent?.({
                        type: "textGeneration",
                        text: tokenBuffer,
                    });
                    tokenBuffer = "";
                }
            }, 150);

            let result: any = null;

            // Stream with inactivity timeout — resets every time an event arrives
            await new Promise<void>((resolve, reject) => {
                let timeoutHandle = setTimeout(() => {
                    reject(
                        new Error(
                            `Stream timed out after ${STREAM_TIMEOUT_MS}ms of inactivity`
                        )
                    );
                }, STREAM_TIMEOUT_MS);

                const resetTimeout = () => {
                    clearTimeout(timeoutHandle);
                    timeoutHandle = setTimeout(() => {
                        reject(
                            new Error(
                                `Stream timed out after ${STREAM_TIMEOUT_MS}ms of inactivity`
                            )
                        );
                    }, STREAM_TIMEOUT_MS);
                };

                (async () => {
                    try {
                        const genStream = generationAgent.streamEvents(
                            generationInput,
                            {
                                version: "v2",
                                callbacks: [
                                    {
                                        handleLLMEnd(output) {
                                            const usage =
                                                output.llmOutput?.tokenUsage;
                                            if (usage) {
                                                generationInfo.tokens.prompt +=
                                                    usage.promptTokens ?? 0;
                                                generationInfo.tokens.completion +=
                                                    usage.completionTokens ?? 0;
                                            }
                                        },
                                    },
                                ],
                            }
                        );

                        for await (const event of genStream) {
                            resetTimeout();

                            if (event.event === "on_chat_model_stream") {
                                const text = event.data?.chunk?.content;
                                if (typeof text === "string" && text) {
                                    tokenBuffer += text;
                                    flushBuffer();
                                }
                            }
                            if (
                                event.event === "on_chain_end" &&
                                event.name === "LangGraph"
                            ) {
                                result = event.data?.output;
                            }
                        }

                        clearTimeout(timeoutHandle);
                        resolve();
                    } catch (error) {
                        clearTimeout(timeoutHandle);
                        reject(error);
                    }
                })();
            });

            flushBuffer.flush();

            if (!result?.structuredResponse) {
                throw new Error(
                    `Generation agent returned no structured response. Result: ${JSON.stringify(result, null, 2)}`
                );
            }

            return result;
        },
        {
            onError: (error, attempt) => {
                onGenerationEvent?.({
                    type: "error",
                    errorMessage: `Error during generation attempt ${attempt}: ${error instanceof Error ? error.message : String(error)}`,
                });
            },
        }
    );

    const endTime = Date.now();
    generationInfo.examGenerationTimeMs = endTime - startTime;

    onGenerationEvent?.({ type: "textGenerationEnd" });

    // Extract retrieval from message history
    generationInfo.knowledgeRetrieval.push(
        ...extractRetrievalFromMessages(generationResult.messages ?? [])
    );

    const exam = generationResult.structuredResponse;

    const solutionIsValid = validateExampleSolution(
        exam.questions[0]?.solution ?? ""
    );

    onGenerationEvent?.({
        type: "codeValid",
        isValid: solutionIsValid,
    });

    return {
        exam: {
            questions: exam.questions,
            introduction: exam.introduction,
            datastructure: exam.datastructure,
        },
        generationInfo,
    };
};

function getPythonExecutable() {
    const candidates = ["python3", "python", "py"];
    for (const cmd of candidates) {
        try {
            execSync(`${cmd} --version`, { stdio: "ignore" });
            return cmd;
        } catch {
            continue;
        }
    }
    throw new Error("No Python installation found");
}

function validateExampleSolution(solution: string) {
    const pythonName = getPythonExecutable();
    try {
        execFileSync(
            pythonName,
            ["-c", "import ast,sys; ast.parse(sys.stdin.read())"],
            {
                input: solution,
                stdio: ["pipe", "inherit", "inherit"],
            }
        );
        return true;
    } catch {
        return false;
    }
}
