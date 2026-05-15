import { createAgent, tool } from "langchain";
import { z } from "zod";
import { searchKnowledge } from "@/services/courseKnowledgeService";
import {
    createCreativeModel,
    createModel,
    createStrictModel,
} from "@/completions/idunClient";
import {
    examQuestionSchema,
    type ExamGenerationEvent,
    type ExamGenerator,
    type GenerationInfo,
} from "@/types";
import fs from "node:fs";
import throttle from "lodash.throttle";
import { execFileSync, execSync } from "node:child_process";
import { withRetry } from "@/util";

const STREAM_TIMEOUT_MS = 3 * 60 * 1000; // 3 minutes of inactivity before timeout

async function streamWithInactivityTimeout(
    streamFn: () => AsyncIterable<any>,
    onEvent: (event: any) => void,
    timeoutMs: number
): Promise<void> {
    await new Promise<void>((resolve, reject) => {
        let timeoutHandle = setTimeout(() => {
            reject(
                new Error(`Stream timed out after ${timeoutMs}ms of inactivity`)
            );
        }, timeoutMs);

        const resetTimeout = () => {
            clearTimeout(timeoutHandle);
            timeoutHandle = setTimeout(() => {
                reject(
                    new Error(
                        `Stream timed out after ${timeoutMs}ms of inactivity`
                    )
                );
            }, timeoutMs);
        };

        (async () => {
            try {
                for await (const event of streamFn()) {
                    resetTimeout();
                    onEvent(event);
                }
                clearTimeout(timeoutHandle);
                resolve();
            } catch (error) {
                clearTimeout(timeoutHandle);
                reject(error);
            }
        })();
    });
}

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
    model,
    onGenerationEvent,
}) => {
    let generationInfo: GenerationInfo = {
        examsGenerated: 0,
        knowledgeRetrieval: [],
        critiques: [],
        tokens: {
            prompt: 0,
            completion: 0,
        },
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

    // ---- Example Bank Schema ----

    const exampleBankSchema = z.object({
        scenario: z
            .string()
            .describe(
                "The real-world scenario the exam is built around, e.g. 'a library management system'"
            ),
        context: z
            .string()
            .describe(
                "A brief description of the domain and what the student is building"
            ),
        source: z
            .enum(["retrieved", "generated"])
            .describe(
                "Whether this came from the knowledge base or was invented"
            ),
        rationale: z
            .string()
            .describe(
                "Why this scenario is a good fit for this course and exam"
            ),
    });

    type ExampleBank = z.infer<typeof exampleBankSchema>;

    const exampleSkill = fs.readFileSync(
        "src/completions/examExampleSkill.md",
        "utf-8"
    );

    const exampleAgent = createAgent({
        model: createCreativeModel(model),
        tools: [retrieverTool],
        responseFormat: exampleBankSchema,
        systemPrompt: `${exampleSkill}`,
    });

    // ---- Generation Agent ----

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

    const genSkill = fs.readFileSync(
        "src/completions/examCreationSkill.md",
        "utf-8"
    );

    const generationAgent = createAgent({
        model: createModel(model),
        tools: [retrieverTool],
        responseFormat: generationSchema,
        systemPrompt: `${genSkill}`,
    });

    // ---- Critique Agent ----

    const critiqueSchema = z.object({
        passes: z.boolean(),
        feedback: z.string(),
    });

    const critiqueSkill = fs.readFileSync(
        "src/completions/examCritiqueSkill.md",
        "utf-8"
    );

    const critiqueAgent = createAgent({
        model: createStrictModel(model),
        tools: [retrieverTool],
        responseFormat: critiqueSchema,
        systemPrompt: `${critiqueSkill}`,
    });

    // ---- Full Chain ----

    onGenerationEvent?.({ type: "textGenerationStart" });

    const startTime = Date.now();

    // Step 1: Find/create one scenario based on retrieved context
    const exampleResult = await withRetry(() =>
        exampleAgent.invoke(
            {
                messages: [
                    {
                        role: "user",
                        content: `Course code: ${courseCode}.

                Based on the above material, find or create one scenario for an exam on this course.`,
                    },
                ],
            },
            {
                callbacks: [
                    {
                        handleLLMEnd(output: any) {
                            const usage = output.llmOutput?.tokenUsage;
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
        )
    );

    const exampleBank: ExampleBank = exampleResult.structuredResponse;

    // Extract retrieval from exampleAgent messages
    generationInfo.knowledgeRetrieval.push(
        ...extractRetrievalFromMessages(exampleResult.messages ?? [])
    );

    onGenerationEvent?.({ type: "textGenerationEnd" });

    // Step 2: Reflection loop — generate + critique
    let exam: z.infer<typeof generationSchema> | null = null;
    let feedback = "";
    const maxRetries = 5;

    generationInfo.examsGenerated++;

    for (let i = 0; i < maxRetries; i++) {
        onGenerationEvent?.({ type: "textGenerationStart" });

        const generationInput = {
            messages: [
                {
                    role: "user",
                    content: `Course code: ${courseCode}

                    Exam scenario: ${exampleBank.scenario}
                    Context: ${exampleBank.context}
                    (Source: ${exampleBank.source} — ${exampleBank.rationale})

                    ${
                        feedback
                            ? `Previous attempt: ${JSON.stringify(exam, null, 2)}

                    Previous attempt feedback: ${feedback}`
                            : ""
                    }
                    `,
                },
            ],
        };

        const generationResult = await withRetry(async () => {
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

            await streamWithInactivityTimeout(
                () =>
                    generationAgent.streamEvents(generationInput, {
                        version: "v2",
                        callbacks: [
                            {
                                handleLLMEnd(output: any) {
                                    const usage = output.llmOutput?.tokenUsage;
                                    if (usage) {
                                        generationInfo.tokens.prompt +=
                                            usage.promptTokens ?? 0;
                                        generationInfo.tokens.completion +=
                                            usage.completionTokens ?? 0;
                                    }
                                },
                            },
                        ],
                    }),
                (event) => {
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
                },
                STREAM_TIMEOUT_MS
            );

            flushBuffer.flush();

            if (!result?.structuredResponse) {
                throw new Error(
                    `Generation agent returned no structured response on attempt ${
                        i + 1
                    }. Result: ${JSON.stringify(result, null, 2)}`
                );
            }

            return result;
        });

        exam = generationResult.structuredResponse;

        // Extract retrieval from generationAgent messages
        generationInfo.knowledgeRetrieval.push(
            ...extractRetrievalFromMessages(generationResult.messages ?? [])
        );

        onGenerationEvent?.({ type: "textGenerationEnd" });
        onGenerationEvent?.({ type: "critiqueStart" });

        const critiqueResult = await withRetry(() =>
            critiqueAgent.invoke(
                {
                    messages: [
                        {
                            role: "user",
                            content: `Course code: ${courseCode}
                    
                    Exam to review: ${JSON.stringify(exam, null, 2)}`,
                        },
                    ],
                },
                {
                    callbacks: [
                        {
                            handleLLMEnd(output: any) {
                                const usage = output.llmOutput?.tokenUsage;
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
            )
        );

        const critique = critiqueResult.structuredResponse;

        onGenerationEvent?.({
            type: "critiqueEnd",
            passes: critique.passes,
        });

        generationInfo.critiques.push({
            examToReview: exam!,
            feedback: critique.feedback,
            passes: critique.passes,
        });

        // Extract retrieval from critiqueAgent messages
        generationInfo.knowledgeRetrieval.push(
            ...extractRetrievalFromMessages(critiqueResult.messages ?? [])
        );

        const solutionIsValid = validateExampleSolution(
            exam!.questions[0].solution ?? ""
        );

        onGenerationEvent?.({
            type: "codeValid",
            isValid: solutionIsValid,
        });

        if (!solutionIsValid) {
            critique.feedback +=
                "\n\nNote: The proposed answer provided for question 1 is NOT valid code.";
        }

        if (critique.passes) {
            break;
        }

        feedback = critique.feedback;
        generationInfo.examsGenerated++;
    }

    if (!exam) {
        throw new Error("Exam generation completed without producing an exam");
    }

    const endTime = Date.now();
    generationInfo.examGenerationTimeMs = endTime - startTime;

    return {
        exam,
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
