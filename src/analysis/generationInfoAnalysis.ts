import type { AnalysisFunction, GenerationInfo } from "@/types";
import { readFileSync } from "node:fs";

export const generationInfoAnalysis: AnalysisFunction = async ({
    infoFile,
}) => {
    const info: GenerationInfo = JSON.parse(readFileSync(infoFile, "utf-8"));

    const critiqueRounds = info.critiques?.length ?? 0;
    const critiquePasses =
        info.critiques?.filter((c) => c.passes).length ?? 0;

    return [
        {
            type: "generationInfo",
            promptTokens: info.tokens.prompt,
            completionTokens: info.tokens.completion,
            generationTimeMs: info.examGenerationTimeMs,
            examsGenerated: info.examsGenerated,
            critiqueRounds,
            critiquePasses,
        },
    ];
};
