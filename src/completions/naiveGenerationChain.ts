import {
    examQuestionSchema,
    type ExamGenerator,
    type GenerationInfo,
} from "@/types";
import { withRetry } from "@/util";
import z from "zod";
import { createModel } from "./idunClient";
import { readFileSync } from "node:fs";
import { getCurrentVersion } from "@/services/courseKnowledgeRepositoryService";
import { readdir } from "node:fs/promises";

export const runExamGenerationChain: ExamGenerator = async function ({
    courseCode,
    model,
    onGenerationEvent,
}) {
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

    const llm = createModel(model);

    const genSkill = readFileSync(
        "src/completions/singleAgentGenerationSkill.md",
        "utf-8"
    );

    onGenerationEvent?.({ type: "textGenerationStart" });

    const startTime = Date.now();

    const structuredllm = llm.withStructuredOutput(generationSchema, {
        includeRaw: true,
    });

    onGenerationEvent?.({
        type: "textGeneration",
        text: "Generating exam... (Naive does not support live token output)",
    });

    const context = await fetchContext();

    const res = await withRetry(
        async () => {
            const result = await structuredllm.invoke([
                { type: "system", content: genSkill },
                { type: "user", content: `Course code: ${courseCode}` },
                { type: "user", content: `Context:\n${context}` },
            ]);

            if (!result?.parsed) {
                throw new Error("Structured output returned null");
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
            maxRetries: 10,
            retryDelayMs: 100,
        }
    );

    if (!res.parsed) {
        throw new Error("Failed to parse generation output");
    }

    onGenerationEvent?.({ type: "textGenerationEnd" });

    const endTime = Date.now();

    generationInfo.examsGenerated += 1;
    generationInfo.tokens.prompt +=
        (res.raw as any).usage_metadata?.input_tokens ?? 0;
    generationInfo.tokens.completion +=
        (res.raw as any).usage_metadata?.output_tokens ?? 0;
    generationInfo.examGenerationTimeMs = endTime - startTime;

    return {
        exam: res.parsed,
        generationInfo,
    };
};

/**
 * Fetches context for the course code.
 */
const fetchContext: () => Promise<string> = async () => {
    const version = (await getCurrentVersion())?.split("_").pop();

    if (!version || version === "no-knowledge") {
        return "";
    }

    const MAX_CONTEXT_CHARS = 150_000;

    const basedir = process.cwd();
    const examsDirectory = `${basedir}/qdrant/seed-data/exams`;
    const curriculumDirectory = `${basedir}/qdrant/seed-data/curriculum`;

    let context = "";
    let contextTruncated = false;

    type ContextFile = {
        label: string;
        file: string;
        content: string;
    };

    const appendToContext = (text: string): void => {
        if (contextTruncated) {
            return;
        }

        const remainingChars = MAX_CONTEXT_CHARS - context.length;
        if (remainingChars <= 0) {
            contextTruncated = true;
            return;
        }

        if (text.length <= remainingChars) {
            context += text;
            return;
        }

        context += text.slice(0, remainingChars);
        contextTruncated = true;
    };

    const readFilesFromDir = async (
        dir: string,
        label: string
    ): Promise<ContextFile[]> => {
        if (contextTruncated) {
            return [];
        }

        const files = await readdir(dir).catch(() => [] as string[]);
        const entries: ContextFile[] = [];

        for (const file of files) {
            const filePath = `${dir}/${file}`;
            const fileContent = readFileSync(filePath, "utf-8");
            entries.push({
                label,
                file,
                content: fileContent,
            });
        }

        return entries;
    };

    const appendFiles = (files: ContextFile[]): void => {
        for (const { label, file, content } of files) {
            appendToContext(`\n\n=== ${label}: ${file} ===\n\n`);
            appendToContext(content);

            if (contextTruncated) {
                break;
            }
        }
    };

    if (version === "exams-knowledge") {
        appendFiles(await readFilesFromDir(examsDirectory, "Exam file"));
        return context;
    }

    // all files
    const [examFiles, curriculumFiles] = await Promise.all([
        readFilesFromDir(examsDirectory, "Exam file"),
        readFilesFromDir(curriculumDirectory, "Curriculum file"),
    ]);

    const maxLength = Math.max(examFiles.length, curriculumFiles.length);
    const balancedFiles: ContextFile[] = [];

    for (let index = 0; index < maxLength; index += 1) {
        const examFile = examFiles[index];
        const curriculumFile = curriculumFiles[index];

        if (examFile) {
            balancedFiles.push(examFile);
        }

        if (curriculumFile) {
            balancedFiles.push(curriculumFile);
        }
    }

    appendFiles(balancedFiles);

    return context;
};
