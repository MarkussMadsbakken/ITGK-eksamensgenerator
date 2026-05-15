// Checks what themes are present in the exams

import { createModel } from "@/completions/idunClient";
import type { AnalysisFunction } from "@/types";
import { createAgent, HumanMessage } from "langchain";
import { readFileSync } from "node:fs";
import z from "zod";

const ANALYSIS_MODEL = "google/gemma-4-31B-it";

export const themeExamAnalysis: AnalysisFunction = async ({ examFile }) => {
    const examFileContent = readFileSync(examFile, "utf-8");

    const themeSchema = z.object({
        theme: z
            .string()
            .describe(
                "The main real-world theme or context behind the exam, expressed in one word in Norwegian. Do NOT include technical, programming, or task-specific words."
            ),
        themeKeywords: z
            .array(
                z
                    .string()
                    .describe(
                        "A keyword that describes the real-world theme. Must be directly related to the domain, not the tasks. Do NOT include technical or operational words."
                    )
            )
            .max(3)
            .describe(
                "Up to 3 keywords that describe the real-world theme. Quality is key; provide few meaningful words rather than many unimportant ones. Returning a single keyword or an empty list is acceptable."
            ),
    });

    const themeAgent = createAgent({
        model: createModel(ANALYSIS_MODEL),
        systemPrompt:
            "You are an assistant for analyzing the themes of exam questions.\n" +
            "You will be given the full text of an exam, and your task is to identify the main real-world theme or context behind the exam.\n" +
            "\n" +
            "A theme is the real-world scenario or domain that the exam is based on (for example: 'kaffebar', 'sykkelutleie', 'meteoritter').\n" +
            "\n" +
            "IMPORTANT RULES:\n" +
            "- The theme must be one word, written in Norwegian.\n" +
            "- Do NOT include technical, programming, or task-specific words.\n" +
            "- Ignore words related to implementation or data processing such as: CSV, JSON, database, file handling, sorting, aggregation, calculations, year, id, etc.\n" +
            "- Focus ONLY on the real-world domain.\n" +
            "\n" +
            "Keywords:\n" +
            "- Provide up to 3 keywords that describe the real-world theme. Quality is key; provide few meaningful words rather than many unimportant ones. Returning a single keyword or an empty list is acceptable.\n" +
            "- Keywords must be directly related to the domain, not the tasks.\n" +
            "- Do NOT include technical or operational words.\n" +
            "- If unsure, return fewer keywords rather than incorrect ones.\n" +
            "- If no suitable keywords exist, return an empty list.\n" +
            "\n" +
            "Examples:\n" +
            "Theme: meteoritter\n" +
            "Valid keywords: rom, asteroider, nedslag, jord, krater\n" +
            "Invalid keywords: CSV, aggregasjon, år, fil, database\n",
        responseFormat: themeSchema,
    });

    const response = await themeAgent.invoke({
        messages: [
            new HumanMessage(`Here is the exam text:\n\n${examFileContent}`),
        ],
    });

    return [
        {
            type: "themeAnalysis",
            theme: response.structuredResponse.theme,
            themeKeywords: response.structuredResponse.themeKeywords,
        },
    ];
};
